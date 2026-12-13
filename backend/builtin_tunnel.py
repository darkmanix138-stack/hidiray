"""Built-in free, zero-config Cloudflare MASQUE (HTTP/3 & HTTP/2) and Gool (WARP-in-WARP) helper manager."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

from backend.paths import CORES_DIR, RUNTIME_DIR, ensure_dirs

USER_AGENT = "HidiRay/2.1 (+https://github.com/darkmanix138-stack/hidiray)"

# Official pinned open-source Windows x64 binaries (pure Go, small & reliable)
USQUE_WIN_URL = "https://github.com/Diniboy1123/usque/releases/download/v4.2.1/usque_4.2.1_windows_amd64.zip"
WARP_PLUS_WIN_URL = "https://github.com/bepass-org/warp-plus/releases/download/v1.2.6/warp-plus_windows-amd64.zip"

BUILTIN_PROFILES: dict[str, dict[str, str]] = {
    "masque1": {
        "id": "masque1",
        "name": "MASQUE 1",
        "engine": "usque",
        "transport": "HTTP/3 QUIC",
        "desc_fa": "ماسک ۱ رایگان بدون کانفیگ",
        "desc_en": "Free configless MASQUE HTTP/3",
    },
    "masque2": {
        "id": "masque2",
        "name": "MASQUE 2",
        "engine": "usque",
        "transport": "HTTP/2 TCP",
        "desc_fa": "ماسک ۲ رایگان پایدار روی TCP",
        "desc_en": "Free configless MASQUE HTTP/2 TCP",
    },
    "gool": {
        "id": "gool",
        "name": "Gool",
        "engine": "warp-plus",
        "transport": "WARP-in-WARP",
        "desc_fa": "گول رایگان با اسکن خودکار سرور",
        "desc_en": "Free configless WARP-in-WARP",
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


def _wait_tcp_port(port: int, proc: subprocess.Popen, timeout_sec: float = 20.0) -> tuple[bool, str]:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            out = ""
            try:
                if proc.stdout:
                    out = proc.stdout.read().decode("utf-8", errors="replace").strip()
            except Exception:
                pass
            return False, out or f"Exited with code {proc.returncode}"
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return True, ""
        except OSError:
            time.sleep(0.2)
    return False, "Timed out waiting for local tunnel port"


def start_builtin_helper(
    mode: str,
    socks_port: int,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None = None,
    log_fn: Callable[[str, str], None] | None = None,
) -> tuple[subprocess.Popen, dict[str, Any]]:
    """Start MASQUE 1 (HTTP/3), MASQUE 2 (HTTP/2 TCP), or Gool (WARP-in-WARP) on 127.0.0.1:<socks_port>."""
    prof = get_builtin_profile(mode)
    if not prof:
        raise ValueError(f"Unknown built-in mode: {mode}")

    ensure_dirs()
    log = log_fn or (lambda lvl, msg: None)
    engine = prof["engine"]
    exe_path = ensure_helper_binary(engine, log_fn=log)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    work_dir = RUNTIME_DIR / "builtin"
    work_dir.mkdir(parents=True, exist_ok=True)

    if engine == "usque":
        cfg_file = work_dir / "usque_config.json"
        if not cfg_file.is_file() or cfg_file.stat().st_size < 80:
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
            if reg_res.returncode != 0 or not cfg_file.is_file():
                err_txt = reg_res.stdout.decode("utf-8", errors="replace").strip()
                tail = " | ".join(err_txt.splitlines()[-3:]) if err_txt else f"rc={reg_res.returncode}"
                raise RuntimeError(f"MASQUE registration failed: {tail}")

        cmd = [
            str(exe_path),
            "-c", str(cfg_file),
            "socks",
            "-b", "127.0.0.1",
            "-p", str(socks_port),
            "-d", "1.1.1.1",
            "-d", "8.8.8.8",
            "--always-reconnect",
        ]
        if prof["id"] == "masque2":
            cmd.append("--http2")
        log("INFO", f"Starting {prof['name']} ({prof['transport']}) on 127.0.0.1:{socks_port}...")
        proc = subprocess.Popen(
            cmd,
            cwd=str(work_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
        if assign_job_fn:
            assign_job_fn(proc)
        ok, err = _wait_tcp_port(socks_port, proc, timeout_sec=16.0)
        if not ok:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            raise RuntimeError(f"{prof['name']} failed to start: {err}")
    else:
        warp_cache = work_dir / "warp_cache"
        warp_cache.mkdir(parents=True, exist_ok=True)
        cmd = [
            str(exe_path),
            "--gool",
            "--scan",
            "-4",
            "-b", f"127.0.0.1:{socks_port}",
            "--cache-dir", str(warp_cache),
            "--dns", "1.1.1.1",
        ]
        log("INFO", f"Starting Gool (WARP-in-WARP + auto-scan) on 127.0.0.1:{socks_port}...")
        proc = subprocess.Popen(
            cmd,
            cwd=str(work_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=flags,
        )
        if assign_job_fn:
            assign_job_fn(proc)
        ok, err = _wait_tcp_port(socks_port, proc, timeout_sec=28.0)
        if not ok:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            raise RuntimeError(f"Gool failed to start: {err}")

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
