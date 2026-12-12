"""HidiRay — Desktop Entry Point (Native Edge WebView2 + Single-Instance + Persistent Window Size + System Tray)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _configure_frozen_python_dll() -> None:
    """Ensure pythonnet / clr_loader ALWAYS resolves the bundled python3XX.dll in frozen builds."""
    if not getattr(sys, "frozen", False):
        return
    dll_name = f"python{sys.version_info.major}{sys.version_info.minor}.dll"
    candidates = []
    if hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS))
    exe_dir = Path(sys.executable).resolve().parent
    candidates.append(exe_dir)
    candidates.append(exe_dir / "_internal")

    for folder in candidates:
        dll_path = folder / dll_name
        if dll_path.is_file():
            os.environ["PYTHONNET_PYDLL"] = str(dll_path)
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")
            try:
                os.add_dll_directory(str(folder))
            except Exception:
                pass
            break


_configure_frozen_python_dll()

import argparse
import json
import shutil
import signal
import subprocess
import threading
import time
import traceback
import urllib.request
import webbrowser

from backend.core_manager import cleanup_orphan_cores
from backend.database import Database
from backend.paths import CORES_DIR, LOGS_DIR, RUNTIME_DIR, ensure_dirs
from backend.server import HidiRayApp, start_server
from backend.sysproxy import is_admin, trim_process_memory
from backend.taskbar import TaskbarController, set_app_user_model_id

INSTANCE_FILE = RUNTIME_DIR / "instance.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HidiRay Proxy Client")
    parser.add_argument("--web-only", action="store_true", help="Run backend server without native WebView window")
    parser.add_argument("--port", type=int, default=0, help="Local HTTP server port (0 = auto)")
    parser.add_argument("--minimized", action="store_true", help="Start minimized to system tray")
    parser.add_argument("--replace", action="store_true", help="Close any existing HidiRay instance before starting")
    parser.add_argument("--db", type=str, default="", help="Optional custom SQLite database path")
    return parser.parse_args()


def _write_startup_log(msg: str) -> None:
    try:
        ensure_dirs()
        with open(LOGS_DIR / "startup.log", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def _post_local(port: int, path: str, timeout: float = 1.5) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def _handle_existing_instance(replace: bool) -> bool:
    """Coordinate with an already-running HidiRay GUI instance.

    Returns True if THIS process should continue starting, False if it handed off to the existing instance.
    """
    if not INSTANCE_FILE.is_file():
        return True
    try:
        info = json.loads(INSTANCE_FILE.read_text(encoding="utf-8"))
        old_port = int(info.get("port") or 0)
        old_pid = int(info.get("pid") or 0)
        old_admin = bool(info.get("admin", False))
        if not old_port or old_pid == os.getpid():
            return True

        # Check if old instance is alive
        should_replace = replace or (is_admin() and not old_admin)
        if should_replace:
            if _post_local(old_port, "/api/system/quit", timeout=1.5):
                _write_startup_log(f"Requested previous instance (pid={old_pid}, port={old_port}) to quit")
                # Wait briefly for old instance to release tray & proxy cleanly
                for _ in range(18):
                    time.sleep(0.15)
                    if not _post_local(old_port, "/api/system/quit", timeout=0.4):
                        break
            return True
        else:
            # Normal relaunch while already running: bring existing window to front!
            if _post_local(old_port, "/api/system/show", timeout=1.5):
                _write_startup_log(f"Activated existing HidiRay window on port {old_port}")
                return False
    except Exception:
        pass
    return True


def _register_instance(port: int) -> None:
    try:
        INSTANCE_FILE.write_text(
            json.dumps({"pid": os.getpid(), "port": port, "admin": is_admin()}),
            encoding="utf-8",
        )
    except Exception:
        pass


def _unregister_instance() -> None:
    try:
        if INSTANCE_FILE.is_file():
            info = json.loads(INSTANCE_FILE.read_text(encoding="utf-8"))
            if int(info.get("pid") or 0) == os.getpid():
                INSTANCE_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def launch_edge_app_fallback(url: str, width: int = 960, height: int = 640) -> None:
    """Fallback launcher if pywebview/WebView2 cannot initialize."""
    edge_candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("msedge") or "",
    ]
    for exe in edge_candidates:
        if exe and os.path.isfile(exe):
            subprocess.Popen([exe, f"--app={url}", f"--window-size={width},{height}"])
            return
    webbrowser.open(url)


def main() -> None:
    set_app_user_model_id()
    args = parse_args()
    ensure_dirs()
    _write_startup_log(
        f"Starting HidiRay (frozen={getattr(sys, 'frozen', False)}, admin={is_admin()}, "
        f"replace={args.replace}, pydll={os.environ.get('PYTHONNET_PYDLL', '')})"
    )

    # Single-instance guard for GUI mode (not custom --db / --web-only tests)
    use_instance_lock = (not args.web_only) and (not args.db)
    if use_instance_lock:
        if not _handle_existing_instance(replace=args.replace):
            return
        # Clean up any orphaned xray.exe / sing-box.exe left behind by a previous crashed or force-killed HidiRay
        cleaned = cleanup_orphan_cores(CORES_DIR)
        if cleaned:
            _write_startup_log(f"Cleaned up {cleaned} orphaned background core process(es) on startup")

    db = Database(Path(args.db)) if args.db else Database()
    app = HidiRayApp(db=db)
    server, port = start_server(app, port=args.port or None)
    url = f"http://127.0.0.1:{port}"
    app.core.log("INFO", f"HidiRay backend ready on {url}")

    if use_instance_lock:
        _register_instance(port)

    # Optional auto-connect on startup
    settings = app.db.get_settings()
    if settings.get("auto_connect") and not args.web_only:
        def _auto_conn():
            time.sleep(1.0)
            try:
                app.connect_action()
            except Exception as exc:
                app.core.log("WARNING", f"Auto-connect skipped: {exc}")
        threading.Thread(target=_auto_conn, daemon=True).start()

    if args.web_only:
        print(f"HidiRay running in web-only mode at {url}", flush=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            app.shutdown()
            server.shutdown()
            server.server_close()
        return

    quitting = threading.Event()
    window_holder: dict = {"window": None}
    tray_holder: dict = {"tray": None}
    geo_timer: dict = {"timer": None}
    taskbar = TaskbarController()

    def _on_core_state_for_taskbar(event_type: str, payload: dict) -> None:
        if event_type == "state":
            taskbar.set_status(str(payload.get("status") or "disconnected"))

    app.core.add_listener(_on_core_state_for_taskbar)

    def _save_window_geometry(w: int | None = None, h: int | None = None, x: int | None = None, y: int | None = None) -> None:
        win = window_holder.get("window")
        try:
            if w is None and win is not None:
                w = int(win.width)
            if h is None and win is not None:
                h = int(win.height)
            if x is None and win is not None:
                x = int(win.x)
            if y is None and win is not None:
                y = int(win.y)
        except Exception:
            return
        patch: dict = {}
        if w is not None and 340 <= w <= 3000:
            patch["window_width"] = int(w)
        if h is not None and 520 <= h <= 2000:
            patch["window_height"] = int(h)
        if x is not None and -200 <= x <= 3200:
            patch["window_x"] = int(x)
        if y is not None and -50 <= y <= 1800:
            patch["window_y"] = int(y)
        if patch:
            try:
                app.db.update_settings(patch)
            except Exception:
                pass

    def _schedule_geo_save(w: int | None = None, h: int | None = None, x: int | None = None, y: int | None = None) -> None:
        old = geo_timer.get("timer")
        if old:
            old.cancel()
        t = threading.Timer(0.45, _save_window_geometry, args=(w, h, x, y))
        t.daemon = True
        geo_timer["timer"] = t
        t.start()

    def show_window() -> None:
        win = window_holder.get("window")
        if win:
            try:
                win.show()
                win.restore()
                threading.Timer(0.25, lambda: taskbar.set_status(app.core.status)).start()
            except Exception:
                pass

    def quit_app() -> None:
        if quitting.is_set():
            return
        quitting.set()
        _save_window_geometry()
        if use_instance_lock:
            _unregister_instance()
        app.shutdown()
        tray = tray_holder.get("tray")
        if tray:
            tray.stop()
        win = window_holder.get("window")
        if win:
            try:
                win.destroy()
            except Exception:
                pass
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
        os._exit(0)

    app.set_window_callbacks(on_show=show_window, on_quit=quit_app)

    # Start native System Tray asynchronously so the main window appears immediately
    def _start_tray_async() -> None:
        try:
            from backend.tray import TrayController
            tray = TrayController(app, on_show=show_window, on_quit=quit_app)
            tray.start()
            tray_holder["tray"] = tray
            app.set_tray_refresh_callback(tray.refresh)
        except Exception as exc:
            app.core.log("WARNING", f"System tray unavailable: {exc}")
            _write_startup_log(f"Tray error: {exc}")

    threading.Thread(target=_start_tray_async, daemon=True).start()

    # Load user's saved window dimensions (supports ultra-narrow horizontal mode down to 340px!)
    win_w = int(settings.get("window_width") or 960)
    win_h = int(settings.get("window_height") or 640)
    win_w = max(340, min(2600, win_w))
    win_h = max(520, min(1800, win_h))
    win_x = settings.get("window_x")
    win_y = settings.get("window_y")
    if isinstance(win_x, (int, float)) and isinstance(win_y, (int, float)):
        win_x = int(win_x) if -100 <= int(win_x) <= 3000 else None
        win_y = int(win_y) if -20 <= int(win_y) <= 1600 else None
    else:
        win_x, win_y = None, None

    # Launch native Edge WebView2 desktop window via pywebview
    try:
        import webview

        win_kwargs: dict = dict(
            title="HidiRay",
            url=url,
            width=win_w,
            height=win_h,
            min_size=(340, 520),
            resizable=True,
            background_color="#090d16",
            hidden=args.minimized,
        )
        if win_x is not None and win_y is not None:
            win_kwargs["x"] = win_x
            win_kwargs["y"] = win_y

        win = webview.create_window(**win_kwargs)
        window_holder["window"] = win

        def on_resized(w, h):
            _schedule_geo_save(w=w, h=h)

        def on_moved(x, y):
            _schedule_geo_save(x=x, y=y)

        def on_closing():
            _save_window_geometry()
            if quitting.is_set():
                return True
            if app.db.get_settings().get("close_to_tray", True) and tray_holder.get("tray"):
                win.hide()
                threading.Timer(0.4, trim_process_memory).start()
                return False
            return True

        def on_shown():
            taskbar.attach(win)
            taskbar.set_status(app.core.status)
            # Re-apply once after Explorer registers the taskbar button so overlay/icon always sticks
            def _reapply():
                time.sleep(0.8)
                taskbar.attach(win)
                taskbar.set_status(app.core.status)
            threading.Thread(target=_reapply, daemon=True).start()

        win.events.shown += on_shown
        win.events.resized += on_resized
        win.events.moved += on_moved
        win.events.closing += on_closing
        _write_startup_log(f"Launching pywebview edgechromium window ({win_w}x{win_h})")
        webview.start(gui="edgechromium", debug=False)
    except Exception as exc:
        tb = traceback.format_exc()
        _write_startup_log(f"WebView2 fallback triggered:\n{tb}")
        app.core.log("WARNING", f"WebView2 fallback triggered ({exc}); opening Edge App Window...")
        launch_edge_app_fallback(url, width=win_w, height=win_h)
        try:
            while not quitting.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    finally:
        _save_window_geometry()
        if use_instance_lock:
            _unregister_instance()
        app.shutdown()
        tray = tray_holder.get("tray")
        if tray:
            tray.stop()
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass


if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    main()
