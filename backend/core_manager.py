"""Core process lifecycle manager for Xray-core & sing-box, live logs & real traffic stats."""
from __future__ import annotations

import atexit
import collections
import datetime
import json
import os
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

from backend.config_builder import (
    build_singbox_config,
    build_xray_config,
    choose_core,
)
from backend.downloader import CoreDownloader
from backend.paths import ASSETS_DIR, RUNTIME_DIR, ensure_dirs
from backend.sysproxy import clear_system_proxy, is_admin, set_system_proxy


class CoreManager:
    """Manages active proxy core process, Windows System Proxy, live stats, and event broadcasting."""

    def __init__(self, downloader: CoreDownloader):
        ensure_dirs()
        self.downloader = downloader
        self._lock = threading.RLock()
        self._proc: subprocess.Popen | None = None
        self._stop_event = threading.Event()
        self._listeners: list[Callable[[str, dict[str, Any]], None]] = []

        self.status: str = "disconnected"  # disconnected | connecting | connected | error
        self.last_error: str = ""
        self.active_core: str = ""
        self.active_config: dict[str, Any] | None = None
        self.active_auto_sub_id: int | None = None
        self.active_proxy_mode: str = "system"
        self.active_http_port: int = 10809
        self.active_socks_port: int = 10808
        self.active_api_port: int = 10085
        self.active_clash_port: int = 9090
        self.active_config_json: dict[str, Any] = {}
        self.connected_at: float = 0.0
        self.selected_auto_node: str = ""

        # Live traffic telemetry
        self.up_speed: int = 0
        self.down_speed: int = 0
        self.total_up: int = 0
        self.total_down: int = 0
        self._prev_xray_up: int = 0
        self._prev_xray_down: int = 0

        # Ring buffer of logs
        self._logs: collections.deque[dict[str, Any]] = collections.deque(maxlen=600)
        self._log_seq: int = 0

        # Auto-reconnect context (recovers automatically if core drops on network switch / sleep)
        self._last_connect_args: dict[str, Any] | None = None
        self._reconnect_attempts: int = 0

        atexit.register(self.shutdown)

    # ------------------------------------------------------------------
    # Events & Logging
    # ------------------------------------------------------------------

    def add_listener(self, cb: Callable[[str, dict[str, Any]], None]) -> None:
        with self._lock:
            self._listeners.append(cb)

    def remove_listener(self, cb: Callable[[str, dict[str, Any]], None]) -> None:
        with self._lock:
            if cb in self._listeners:
                self._listeners.remove(cb)

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(event_type, payload)
            except Exception:
                pass

    def log(self, level: str, message: str, source: str = "app") -> None:
        now = datetime.datetime.now().strftime("%H:%M:%S")
        with self._lock:
            self._log_seq += 1
            entry = {
                "id": self._log_seq,
                "time": now,
                "level": level.upper(),
                "source": source,
                "message": message.strip(),
            }
            self._logs.append(entry)
        self.emit("log", entry)

    def get_logs(self, limit: int = 300) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._logs)
        return items[-limit:]

    def clear_logs(self) -> None:
        with self._lock:
            self._logs.clear()
        self.emit("logs_cleared", {})

    # ------------------------------------------------------------------
    # State Snapshot
    # ------------------------------------------------------------------

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            uptime = int(time.time() - self.connected_at) if (self.status == "connected" and self.connected_at) else 0
            return {
                "status": self.status,
                "last_error": self.last_error,
                "active_core": self.active_core,
                "active_config_id": self.active_config.get("id") if self.active_config else None,
                "active_config_name": self.active_config.get("name") if self.active_config else "",
                "active_config_protocol": self.active_config.get("protocol") if self.active_config else "",
                "active_config_address": self.active_config.get("address") if self.active_config else "",
                "active_auto_sub_id": self.active_auto_sub_id,
                "selected_auto_node": self.selected_auto_node,
                "proxy_mode": self.active_proxy_mode,
                "http_port": self.active_http_port,
                "socks_port": self.active_socks_port,
                "uptime": uptime,
                "up_speed": self.up_speed,
                "down_speed": self.down_speed,
                "total_up": self.total_up,
                "total_down": self.total_down,
                "is_admin": is_admin(),
            }

    # ------------------------------------------------------------------
    # Connect / Disconnect
    # ------------------------------------------------------------------

    def connect(
        self,
        config: dict[str, Any],
        settings: dict[str, Any],
        routing_rules: list[dict[str, Any]],
        auto_group: list[dict[str, Any]] | None = None,
        auto_sub_id: int | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            self._disconnect_locked(emit_event=False)
            self.status = "connecting"
            self.last_error = ""
            self.active_config = config
            self.active_auto_sub_id = auto_sub_id
            self.selected_auto_node = ""
            self.active_proxy_mode = str(settings.get("proxy_mode", "system")).lower()
            self.active_http_port = int(settings.get("http_port", 10809))
            self.active_socks_port = int(settings.get("socks_port", 10808))
            self.up_speed = 0
            self.down_speed = 0
            self.total_up = 0
            self.total_down = 0
            self._prev_xray_up = 0
            self._prev_xray_down = 0
            self.emit("state", self.get_state())

        try:
            avail = self.downloader.get_status(settings)
            core = choose_core(config, settings, avail, auto_group=auto_group, routing_rules=routing_rules)

            if self.active_proxy_mode == "tun" and not is_admin():
                raise RuntimeError("TUN_NEEDS_ADMIN")

            custom_key = "custom_xray_path" if core == "xray" else "custom_singbox_path"
            exe_path = self.downloader.get_core_path(core, str(settings.get(custom_key) or ""))
            if not exe_path:
                raise RuntimeError(f"CORE_NOT_INSTALLED:{core}")

            def _pick_free_port(preferred: int) -> int:
                for cand in (preferred, 0):
                    try:
                        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                            s.bind(("127.0.0.1", cand))
                            return int(s.getsockname()[1])
                    except OSError:
                        continue
                return preferred

            def _spawn_core(disable_geo: bool = False):
                if core == "xray":
                    self.active_api_port = _pick_free_port(10085)
                    doc = build_xray_config(
                        config,
                        settings,
                        routing_rules=routing_rules,
                        xray_dir=exe_path.parent,
                        socks_port=self.active_socks_port,
                        http_port=self.active_http_port,
                        api_port=self.active_api_port,
                        disable_geo=disable_geo,
                    )
                    cpath = RUNTIME_DIR / "active_xray.json"
                    command = [str(exe_path), "run", "-c", str(cpath)]
                else:
                    self.active_clash_port = _pick_free_port(9090)
                    doc = build_singbox_config(
                        config,
                        settings,
                        routing_rules=routing_rules,
                        auto_group=auto_group,
                        clash_api_port=self.active_clash_port,
                    )
                    cpath = RUNTIME_DIR / "active_singbox.json"
                    command = [str(exe_path), "run", "-c", str(cpath)]

                cpath.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
                env_map = os.environ.copy()
                env_map["XRAY_LOCATION_ASSET"] = str(ASSETS_DIR)
                self.log("INFO", f"Starting {core} ({exe_path.name}) for [{config.get('name')}] in {self.active_proxy_mode} mode...")
                p = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    cwd=str(exe_path.parent),
                    env=env_map,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                dl = time.time() + 3.5
                ready = False
                err_out = ""
                while time.time() < dl:
                    if p.poll() is not None:
                        out_b = p.stdout.read() if p.stdout else b""
                        err_out = out_b.decode("utf-8", errors="replace").strip()
                        break
                    try:
                        with socket.create_connection(("127.0.0.1", self.active_http_port), timeout=0.2):
                            ready = True
                            break
                    except OSError:
                        time.sleep(0.12)
                if not ready and p.poll() is not None and not err_out:
                    out_b = p.stdout.read() if p.stdout else b""
                    err_out = out_b.decode("utf-8", errors="replace").strip()
                return p, doc, ready, err_out

            proc, cfg_doc, port_ready, err_txt = _spawn_core(disable_geo=False)

            # Ultimate self-healing fallback: if Xray failed due to corrupt/incompatible geoip/geosite.dat (e.g. EOF),
            # automatically retry cleanly without geoip:/geosite: tags using built-in Iran regex/CIDR rules!
            if proc.poll() is not None and core == "xray" and any(k in err_txt.lower() for k in ("geodata", "geosite", "geoip")):
                self.log("WARNING", "Detected corrupt or incompatible geoip/geosite.dat — retrying cleanly with built-in routing rules.", source="app")
                proc, cfg_doc, port_ready, err_txt = _spawn_core(disable_geo=True)

            if proc.poll() is not None:
                last_lines = " | ".join(err_txt.splitlines()[-4:]) if err_txt else f"Exit code {proc.returncode}"
                self.log("ERROR", f"{core} exited prematurely: {last_lines}", source=core)
                raise RuntimeError(f"Core failed to start: {last_lines}")

            with self._lock:
                self._proc = proc
                self._stop_event.clear()
                self.active_core = core
                self.active_config_json = cfg_doc
                self.connected_at = time.time()
                self.status = "connected"
                self._last_connect_args = {
                    "config": config,
                    "settings": dict(settings),
                    "routing_rules": list(routing_rules or []),
                    "auto_group": list(auto_group) if auto_group else None,
                    "auto_sub_id": auto_sub_id,
                }

            # Apply Windows System Proxy if mode == system (also include direct domain/IP rules in ProxyOverride)
            if self.active_proxy_mode == "system":
                bypass_str = self._build_system_bypass(str(settings.get("system_proxy_bypass") or ""), routing_rules)
                ok = set_system_proxy(
                    "127.0.0.1",
                    self.active_http_port,
                    bypass=bypass_str,
                )
                if ok:
                    self.log("INFO", f"Windows System Proxy enabled -> 127.0.0.1:{self.active_http_port}")
                else:
                    self.log("WARNING", "Could not update Windows System Proxy registry.")
            elif self.active_proxy_mode == "manual":
                clear_system_proxy()
                self.log("INFO", f"Local proxy ready (Manual mode) -> HTTP:{self.active_http_port} / SOCKS5:{self.active_socks_port}")
            elif self.active_proxy_mode == "tun":
                clear_system_proxy()
                self.log("INFO", "VPN TUN mode active (HidiRayTun interface).")

            # Background reader + telemetry threads
            threading.Thread(target=self._read_output_loop, args=(proc, core), daemon=True).start()
            if core == "sing-box":
                threading.Thread(target=self._singbox_traffic_loop, args=(proc,), daemon=True).start()
            else:
                threading.Thread(target=self._xray_traffic_loop, args=(proc, exe_path), daemon=True).start()

            state = self.get_state()
            self.emit("state", state)
            return state

        except Exception as exc:
            with self._lock:
                self.status = "error"
                self.last_error = str(exc)
                self._proc = None
            clear_system_proxy()
            self.log("ERROR", f"Connection error: {exc}")
            state = self.get_state()
            self.emit("state", state)
            raise

    def _build_system_bypass(self, base_bypass: str, routing_rules: list[dict[str, Any]] | None) -> str:
        """Combine default Windows ProxyOverride with user direct (VPN-bypass) domain/IP rules."""
        from backend.sysproxy import DEFAULT_BYPASS

        raw_parts = [p.strip() for p in (base_bypass.strip() or DEFAULT_BYPASS).split(";") if p.strip()]
        seen = {p.lower() for p in raw_parts}
        for r in (routing_rules or []):
            if not r.get("enabled", True):
                continue
            if str(r.get("action", "")).lower() != "direct":
                continue
            rtype = str(r.get("rule_type", "")).lower()
            if rtype not in ("domain", "ip"):
                continue
            for item in str(r.get("value", "")).split(","):
                it = item.strip()
                if not it or it.startswith(("geosite:", "geoip:", "regexp:", "keyword:")):
                    continue
                if it.startswith("domain:"):
                    dom = it[7:].lstrip(".")
                    for cand in (dom, f"*.{dom}"):
                        if cand and cand.lower() not in seen:
                            seen.add(cand.lower())
                            raw_parts.append(cand)
                elif it.startswith("full:"):
                    dom = it[5:].lstrip(".")
                    if dom and dom.lower() not in seen:
                        seen.add(dom.lower())
                        raw_parts.append(dom)
                elif rtype == "ip" and "/" not in it:
                    if it.lower() not in seen:
                        seen.add(it.lower())
                        raw_parts.append(it)
                elif rtype == "domain" and "." in it:
                    dom = it.lstrip("*.")
                    for cand in (dom, f"*.{dom}"):
                        if cand and cand.lower() not in seen:
                            seen.add(cand.lower())
                            raw_parts.append(cand)
        return ";".join(raw_parts)

    def disconnect(self) -> dict[str, Any]:
        with self._lock:
            self._last_connect_args = None
            self._reconnect_attempts = 0
            self._disconnect_locked(emit_event=True)
            return self.get_state()

    def _disconnect_locked(self, emit_event: bool = True) -> None:
        self._stop_event.set()
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=2.5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            self.log("INFO", f"Stopped {self.active_core or 'core'} process.")

        if self.active_proxy_mode == "system" or self.status == "connected":
            clear_system_proxy()

        self.status = "disconnected"
        self.connected_at = 0.0
        self.up_speed = 0
        self.down_speed = 0
        self.selected_auto_node = ""
        if emit_event:
            self.emit("state", self.get_state())

    def shutdown(self) -> None:
        with self._lock:
            self._disconnect_locked(emit_event=False)
        clear_system_proxy()

    # ------------------------------------------------------------------
    # Background Log & Telemetry Loops
    # ------------------------------------------------------------------

    def _read_output_loop(self, proc: subprocess.Popen, core_name: str) -> None:
        try:
            if not proc.stdout:
                return
            for raw in iter(proc.stdout.readline, b""):
                if not raw:
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                low = line.lower()
                lvl = "ERROR" if ("error" in low or "fatal" in low) else ("WARNING" if "warn" in low else "INFO")
                self.log(lvl, line, source=core_name)
        except Exception:
            pass
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass
            should_reconnect = False
            saved_args: dict[str, Any] | None = None
            attempt_no = 0
            with self._lock:
                if self._proc is proc and not self._stop_event.is_set():
                    uptime = time.time() - self.connected_at if self.connected_at else 0
                    if uptime > 25:
                        self._reconnect_attempts = 0
                    self.log("WARNING", f"{core_name} stopped unexpectedly (code {proc.returncode}).", source=core_name)
                    self._proc = None
                    saved_args = self._last_connect_args
                    auto_reconn = bool((saved_args or {}).get("settings", {}).get("auto_reconnect", True))
                    if auto_reconn and saved_args and self._reconnect_attempts < 3:
                        self._reconnect_attempts += 1
                        attempt_no = self._reconnect_attempts
                        should_reconnect = True
                        self.status = "connecting"
                        self.emit("state", self.get_state())
                    else:
                        self.status = "disconnected"
                        self.connected_at = 0.0
                        self.up_speed = 0
                        self.down_speed = 0
                        clear_system_proxy()
                        self.emit("state", self.get_state())

            if should_reconnect and saved_args:
                delay = 1.5 * attempt_no
                self.log("INFO", f"Auto-reconnecting in {delay:.1f}s (attempt {attempt_no}/3)...", source="app")
                time.sleep(delay)
                if not self._stop_event.is_set() and self._last_connect_args is not None:
                    try:
                        self.connect(
                            saved_args["config"],
                            saved_args["settings"],
                            saved_args["routing_rules"],
                            auto_group=saved_args.get("auto_group"),
                            auto_sub_id=saved_args.get("auto_sub_id"),
                        )
                    except Exception as exc:
                        self.log("ERROR", f"Auto-reconnect attempt {attempt_no} failed: {exc}", source="app")

    def _singbox_traffic_loop(self, proc: subprocess.Popen) -> None:
        """Stream live up/down speeds from sing-box Clash API (/traffic)."""
        url = f"http://127.0.0.1:{self.active_clash_port}/traffic"
        time.sleep(0.7)
        while not self._stop_event.is_set() and proc.poll() is None:
            try:
                req = urllib.request.Request(url)
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(req, timeout=5) as resp:
                    for raw_line in resp:
                        if self._stop_event.is_set() or proc.poll() is not None:
                            break
                        txt = raw_line.decode("utf-8", errors="replace").strip()
                        if not txt:
                            continue
                        try:
                            data = json.loads(txt)
                            up = int(data.get("up") or 0)
                            down = int(data.get("down") or 0)
                            with self._lock:
                                self.up_speed = up
                                self.down_speed = down
                                self.total_up += up
                                self.total_down += down
                            self.emit("traffic", {
                                "up_speed": up,
                                "down_speed": down,
                                "total_up": self.total_up,
                                "total_down": self.total_down,
                                "uptime": int(time.time() - self.connected_at) if self.connected_at else 0,
                            })
                        except Exception:
                            pass
            except Exception:
                time.sleep(1.5)

    def _xray_traffic_loop(self, proc: subprocess.Popen, xray_path: Path) -> None:
        """Poll Xray-core StatsService API every 2.2s for real uplink/downlink bytes (reduced spawn overhead)."""
        last_ts = time.time()
        while not self._stop_event.is_set() and proc.poll() is None:
            time.sleep(2.2)
            if self._stop_event.is_set() or proc.poll() is not None:
                break
            try:
                out = subprocess.check_output(
                    [str(xray_path), "api", "statsquery", f"--server=127.0.0.1:{self.active_api_port}", "-pattern", "outbound"],
                    stderr=subprocess.DEVNULL,
                    timeout=2,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                ).decode("utf-8", errors="replace")
                data = json.loads(out)
                up_cur = 0
                down_cur = 0
                for item in data.get("stat", []):
                    name = str(item.get("name", ""))
                    val = int(item.get("value") or 0)
                    if ">>>traffic>>>uplink" in name:
                        up_cur += val
                    elif ">>>traffic>>>downlink" in name:
                        down_cur += val
                now = time.time()
                dt = max(0.5, now - last_ts)
                last_ts = now
                with self._lock:
                    du = max(0, up_cur - self._prev_xray_up)
                    dd = max(0, down_cur - self._prev_xray_down)
                    self._prev_xray_up = up_cur
                    self._prev_xray_down = down_cur
                    self.up_speed = int(du / dt)
                    self.down_speed = int(dd / dt)
                    self.total_up = up_cur
                    self.total_down = down_cur
                self.emit("traffic", {
                    "up_speed": self.up_speed,
                    "down_speed": self.down_speed,
                    "total_up": self.total_up,
                    "total_down": self.total_down,
                    "uptime": int(now - self.connected_at) if self.connected_at else 0,
                })
            except Exception:
                # Still emit uptime tick even if stats api hasn't received traffic yet
                now = time.time()
                self.emit("traffic", {
                    "up_speed": 0,
                    "down_speed": 0,
                    "total_up": self.total_up,
                    "total_down": self.total_down,
                    "uptime": int(now - self.connected_at) if self.connected_at else 0,
                })
