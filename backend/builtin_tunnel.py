"""Built-in free, zero-config Cloudflare MASQUE (HTTP/3 & HTTP/2) and Gool helper manager."""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

from backend.paths import CORES_DIR, RUNTIME_DIR, ensure_dirs

USER_AGENT = "HidiRay/2.1 (+https://github.com/darkmanix138-stack/hidiray)"

# Official pinned open-source Windows x64 binaries
USQUE_WIN_URL = "https://github.com/Diniboy1123/usque/releases/download/v4.2.1/usque_4.2.1_windows_amd64.zip"
WARP_PLUS_WIN_URL = "https://github.com/bepass-org/warp-plus/releases/download/v1.2.6/warp-plus_windows-amd64.zip"

BUILTIN_PROFILES: dict[str, dict[str, str]] = {
    "masque1": {
        "id": "masque1",
        "name": "MASQUE 1",
        "engine": "usque",
        "transport": "HTTP/3 + HTTP/2",
        "desc_fa": "ماسک ۱ رایگان هوشمند بدون کانفیگ",
        "desc_en": "Free smart configless MASQUE",
    },
    "masque2": {
        "id": "masque2",
        "name": "MASQUE 2",
        "engine": "usque",
        "transport": "HTTP/2 TCP",
        "desc_fa": "ماسک ۲ رایگان پایدار ضد فیلتر",
        "desc_en": "Free anti-DPI MASQUE HTTP/2 TCP",
    },
    "gool": {
        "id": "gool",
        "name": "Gool",
        "engine": "usque",
        "transport": "WARP Tunnel",
        "desc_fa": "گول رایگان با اتصال خودکار پایدار",
        "desc_en": "Free resilient configless Gool",
    },
}


def get_builtin_profile(mode: str) -> dict[str, str] | None:
    return BUILTIN_PROFILES.get(str(mode or "").strip().lower())


def get_helper_exe_path(engine: str) -> Path | None:
    """Locate usque.exe or warp-plus.exe in CORES_DIR or PATH."""
    exe = "usque.exe" if engine == "usque" else "warp-plus.exe"
    local = CORES_DIR / exe
    if local.is_file() and local.stat().st_size > 100_000:
        return local
    found = shutil.which(exe)
    if found:
        return Path(found)
    return None


def ensure_helper_binary(engine: str, log_fn: Callable[[str, str], None] | None = None) -> Path:
    """Return path to usque.exe or warp-plus.exe, auto-downloading from GitHub Releases if missing."""
    ensure_dirs()
    existing = get_helper_exe_path(engine)
    if existing:
        return existing

    log = log_fn or (lambda lvl, msg: None)
    url = USQUE_WIN_URL if engine == "usque" else WARP_PLUS_WIN_URL
    exe_name = "usque.exe" if engine == "usque" else "warp-plus.exe"
    zip_path = RUNTIME_DIR / f"{engine}_download.zip"
    target = CORES_DIR / exe_name

    log("INFO", f"Downloading built-in {engine} engine...")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    tmp = zip_path.with_suffix(".zip.part")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            with open(tmp, "wb") as f:
                shutil.copyfileobj(resp, f, length=65536)
        tmp.replace(zip_path)
        extracted = False
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                bn = Path(member.filename).name.lower()
                if bn.endswith(".exe") and (engine.replace("-", "") in bn.replace("-", "") or bn == exe_name):
                    part_exe = target.with_suffix(".exe.part")
                    with zf.open(member) as src, open(part_exe, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    part_exe.replace(target)
                    extracted = True
                    break
        if not extracted or not target.is_file():
            raise RuntimeError(f"Could not extract {exe_name} from archive")
        log("INFO", f"Built-in {engine} engine ready.")
        return target
    finally:
        zip_path.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)


def _terminate_proc(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    try:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=2.0)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _is_valid_usque_config(cfg_file: Path) -> bool:
    if not cfg_file.is_file() or cfg_file.stat().st_size < 100:
        return False
    try:
        data = json.loads(cfg_file.read_text(encoding="utf-8"))
        return bool(data.get("private_key") and (data.get("endpoint_v4") or data.get("endpoint_h2_v4")))
    except Exception:
        return False


def _ensure_usque_registered(
    exe_path: Path,
    cfg_file: Path,
    work_dir: Path,
    flags: int,
    log: Callable[[str, str], None],
) -> None:
    if _is_valid_usque_config(cfg_file):
        return
    cfg_file.unlink(missing_ok=True)
    log("INFO", "Registering free Cloudflare WARP MASQUE profile...")
    reg_cmd = [str(exe_path), "-c", str(cfg_file), "register", "--accept-tos"]
    reg_res = subprocess.run(
        reg_cmd,
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=30,
        creationflags=flags,
    )
    if reg_res.returncode != 0 or not _is_valid_usque_config(cfg_file):
        err_txt = reg_res.stdout.decode("utf-8", errors="replace").strip()
        tail = " | ".join(err_txt.splitlines()[-3:]) if err_txt else f"rc={reg_res.returncode}"
        raise RuntimeError(f"MASQUE registration failed: {tail}")


def _tcp_port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


def _try_usque_attempt(
    exe_path: Path,
    cfg_file: Path,
    work_dir: Path,
    socks_port: int,
    use_http2: bool,
    connect_port: int,
    timeout_sec: float,
    flags: int,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None,
    log: Callable[[str, str], None],
    label: str,
) -> tuple[subprocess.Popen | None, str]:
    """Start usque socks with IPv4-only tunnel (-S) and WAIT for actual 'Connected to MASQUE server'."""
    cmd = [
        str(exe_path),
        "-c", str(cfg_file),
        "socks",
        "-b", "127.0.0.1",
        "-p", str(socks_port),
        "-S",  # CRITICAL: Disable IPv6 inside tunnel to prevent IPv6 blackhole/timeouts
        "-d", "1.1.1.1",
        "-d", "8.8.8.8",
        "-P", str(connect_port),
        "-k", "20s",
        "--always-reconnect",
    ]
    if use_http2:
        cmd.append("--http2")

    proto_label = f"HTTP/2 TCP :{connect_port}" if use_http2 else f"HTTP/3 QUIC :{connect_port}"
    log("INFO", f"Connecting {label} via {proto_label}...")

    proc = subprocess.Popen(
        cmd,
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=flags,
    )
    if assign_job_fn:
        assign_job_fn(proc)

    connected_evt = threading.Event()
    recent_lines: list[str] = []
    live_forward = [False]

    def _drain() -> None:
        try:
            if not proc.stdout:
                return
            for raw in iter(proc.stdout.readline, b""):
                if not raw:
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                recent_lines.append(line)
                if len(recent_lines) > 25:
                    del recent_lines[:10]
                low = line.lower()
                if "connected to masque server" in low:
                    connected_evt.set()
                if live_forward[0]:
                    lvl = "ERROR" if ("error" in low or "fatal" in low) else ("WARNING" if "warn" in low else "INFO")
                    log(lvl, line)
        except Exception:
            pass
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass

    threading.Thread(target=_drain, daemon=True).start()

    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            tail = " | ".join(recent_lines[-3:]) if recent_lines else f"Exited ({proc.returncode})"
            return None, tail
        if connected_evt.is_set() and _tcp_port_open(socks_port):
            live_forward[0] = True
            log("INFO", f"{label} connected via {proto_label}.")
            return proc, ""
        time.sleep(0.12)

    tail = " | ".join(recent_lines[-2:]) if recent_lines else f"{proto_label} timed out"
    _terminate_proc(proc)
    return None, tail


def _try_warp_plus_gool(
    exe_path: Path,
    work_dir: Path,
    socks_port: int,
    timeout_sec: float,
    flags: int,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None,
    log: Callable[[str, str], None],
) -> tuple[subprocess.Popen | None, str]:
    """Attempt native WireGuard WARP-in-WARP (warp-plus --gool). Fast-aborts if ISP DPI poisons WireGuard UDP."""
    warp_cache = work_dir / "warp_cache"
    warp_cache.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(exe_path),
        "--gool",
        "--scan",
        "--rtt", "2s",
        "-4",
        "-b", f"127.0.0.1:{socks_port}",
        "--cache-dir", str(warp_cache),
        "--dns", "1.1.1.1",
    ]
    log("INFO", f"Probing Gool WARP-in-WARP on 127.0.0.1:{socks_port}...")
    proc = subprocess.Popen(
        cmd,
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=flags,
    )
    if assign_job_fn:
        assign_job_fn(proc)

    serving_evt = threading.Event()
    fail_count = [0]
    recent_lines: list[str] = []
    live_forward = [False]

    def _drain() -> None:
        try:
            if not proc.stdout:
                return
            for raw in iter(proc.stdout.readline, b""):
                if not raw:
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                recent_lines.append(line)
                if len(recent_lines) > 25:
                    del recent_lines[:10]
                low = line.lower()
                if "serving proxy" in low or "socks5 proxy listening" in low:
                    serving_evt.set()
                if "connection test failed" in low or "invalid handshake" in low:
                    fail_count[0] += 1
                if live_forward[0]:
                    lvl = "ERROR" if ("error" in low or "fatal" in low) else ("WARNING" if "warn" in low else "INFO")
                    log(lvl, line)
        except Exception:
            pass
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass

    threading.Thread(target=_drain, daemon=True).start()

    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            tail = " | ".join(recent_lines[-3:]) if recent_lines else f"Exited ({proc.returncode})"
            return None, tail
        if serving_evt.is_set() and _tcp_port_open(socks_port):
            live_forward[0] = True
            log("INFO", "Gool connected via WARP-in-WARP WireGuard.")
            return proc, ""
        # Fast-abort if ISP DPI is poisoning WireGuard UDP handshakes
        if fail_count[0] >= 2:
            _terminate_proc(proc)
            return None, "WireGuard UDP blocked by ISP DPI"
        time.sleep(0.15)

    tail = " | ".join(recent_lines[-2:]) if recent_lines else "WireGuard Gool timed out"
    _terminate_proc(proc)
    return None, tail


def start_builtin_helper(
    mode: str,
    socks_port: int,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None = None,
    log_fn: Callable[[str, str], None] | None = None,
) -> tuple[subprocess.Popen, dict[str, Any]]:
    """Start verified working MASQUE 1, MASQUE 2, or Gool tunnel on 127.0.0.1:<socks_port>."""
    prof = get_builtin_profile(mode)
    if not prof:
        raise ValueError(f"Unknown built-in mode: {mode}")

    ensure_dirs()
    log = log_fn or (lambda lvl, msg: None)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    work_dir = RUNTIME_DIR / "builtin"
    work_dir.mkdir(parents=True, exist_ok=True)

    usque_exe = ensure_helper_binary("usque", log_fn=log)
    proc: subprocess.Popen | None = None
    last_err = ""

    if prof["id"] == "masque1":
        cfg_file = work_dir / "usque_config.json"
        _ensure_usque_registered(usque_exe, cfg_file, work_dir, flags, log)
        # 1. Try HTTP/3 QUIC first (fast on open/mobile ISPs), 2. Auto-fallback to HTTP/2 TCP :4443 then :443
        attempts = [
            (False, 443, 2.8),
            (True, 4443, 10.0),
            (True, 443, 14.0),
            (True, 8443, 10.0),
        ]
        for use_h2, cport, tout in attempts:
            proc, last_err = _try_usque_attempt(
                usque_exe, cfg_file, work_dir, socks_port, use_h2, cport, tout, flags, assign_job_fn, log, "MASQUE 1"
            )
            if proc is not None:
                break
            if not use_h2:
                log("INFO", "MASQUE 1: UDP/QUIC blocked on this network — switching seamlessly to HTTP/2 TCP...")

    elif prof["id"] == "masque2":
        cfg_file = work_dir / "usque_config.json"
        _ensure_usque_registered(usque_exe, cfg_file, work_dir, flags, log)
        # Go straight to anti-DPI HTTP/2 TCP ports (8443 -> 443 -> 4443)
        attempts = [
            (True, 8443, 10.0),
            (True, 443, 14.0),
            (True, 4443, 10.0),
        ]
        for use_h2, cport, tout in attempts:
            proc, last_err = _try_usque_attempt(
                usque_exe, cfg_file, work_dir, socks_port, use_h2, cport, tout, flags, assign_job_fn, log, "MASQUE 2"
            )
            if proc is not None:
                break

    else:  # gool
        # Stage 1: Try native WireGuard WARP-in-WARP if warp-plus binary is available (fast-aborts on UDP DPI)
        wp_exe = get_helper_exe_path("warp-plus")
        if wp_exe is not None:
            proc, last_err = _try_warp_plus_gool(
                wp_exe, work_dir, socks_port, 5.5, flags, assign_job_fn, log
            )
        # Stage 2: Resilient anti-DPI Gool tunnel using a dedicated independent WARP MASQUE profile over HTTP/2 TCP
        if proc is None:
            if wp_exe is not None:
                log("INFO", "Gool: WireGuard UDP blocked on this ISP — switching to encrypted HTTP/2 WARP tunnel...")
            gool_cfg = work_dir / "usque_gool_config.json"
            _ensure_usque_registered(usque_exe, gool_cfg, work_dir, flags, log)
            for use_h2, cport, tout in [(True, 4443, 10.0), (True, 8443, 10.0), (True, 443, 14.0)]:
                proc, last_err = _try_usque_attempt(
                    usque_exe, gool_cfg, work_dir, socks_port, use_h2, cport, tout, flags, assign_job_fn, log, "Gool"
                )
                if proc is not None:
                    break

    if proc is None:
        raise RuntimeError(f"{prof['name']} failed to connect: {last_err}")

    synthetic_cfg: dict[str, Any] = {
        "id": -1,
        "name": prof["name"],
        "protocol": "socks",
        "address": "127.0.0.1",
        "port": int(socks_port),
        "uuid": "",
        "password": "",
        "network": "tcp",
        "security": "none",
        "builtin_mode": prof["id"],
        "extra": {},
    }
    return proc, synthetic_cfg
