"""Built-in free, zero-config Aether (Cloudflare MASQUE Germany DE + Gool WireGuard-over-MASQUE) manager."""
from __future__ import annotations

import os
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

USER_AGENT = "HidiRay/2.2 (+https://github.com/darkmanix138-stack/hidiray)"

# Official pinned Rust Aether v2.5.0 Windows x64 archive (includes aether.exe + pt/psiphon-tunnel-core.exe)
AETHER_WIN_URL = "https://github.com/CluvexStudio/Aether/releases/download/v2.5.0/aether-windows-x86_64.zip"

BUILTIN_PROFILES: dict[str, dict[str, str]] = {
    "masque1": {
        "id": "masque1",
        "name": "MASQUE 1",
        "engine": "aether",
        "transport": "DE • HTTP/3 + HTTP/2",
        "desc_fa": "ماسک ۱ آلمان بدون کانفیگ",
        "desc_en": "Free Germany MASQUE HTTP/3 + HTTP/2",
    },
    "masque2": {
        "id": "masque2",
        "name": "MASQUE 2",
        "engine": "aether",
        "transport": "DE • HTTP/2 Anti-DPI",
        "desc_fa": "ماسک ۲ آلمان ضد فیلتر",
        "desc_en": "Free Germany MASQUE HTTP/2 Anti-DPI",
    },
    "gool": {
        "id": "gool",
        "name": "Gool",
        "engine": "aether",
        "transport": "WARP-in-MASQUE",
        "desc_fa": "گول واقعی ضد فیلتر بدون کانفیگ",
        "desc_en": "Free configless WireGuard-in-MASQUE Gool",
    },
    "psiphon": {
        "id": "psiphon",
        "name": "Psiphon",
        "engine": "aether",
        "transport": "DE • Psiphon Anti-DPI",
        "desc_fa": "سایفون رایگان آلمان بدون کانفیگ",
        "desc_en": "Free Germany Psiphon anti-DPI",
    },
}


def get_builtin_profile(mode: str) -> dict[str, str] | None:
    return BUILTIN_PROFILES.get(str(mode or "").strip().lower())


def get_aether_paths() -> tuple[Path | None, Path | None]:
    """Locate aether.exe and pt/psiphon-tunnel-core.exe in CORES_DIR."""
    aether = CORES_DIR / "aether.exe"
    psiphon = CORES_DIR / "pt" / "psiphon-tunnel-core.exe"
    a_ok = aether if (aether.is_file() and aether.stat().st_size > 1_000_000) else None
    p_ok = psiphon if (psiphon.is_file() and psiphon.stat().st_size > 1_000_000) else None
    return a_ok, p_ok


def get_helper_exe_path(engine: str = "aether") -> Path | None:
    """Locate built-in helper binary in CORES_DIR."""
    a_ok, _ = get_aether_paths()
    return a_ok


def ensure_helper_binary(engine: str = "aether", log_fn: Callable[[str, str], None] | None = None) -> Path:
    """Return path to aether.exe (and ensure pt/psiphon-tunnel-core.exe is installed), auto-downloading if missing."""
    ensure_dirs()
    a_ok, p_ok = get_aether_paths()
    if a_ok and p_ok:
        return a_ok

    log = log_fn or (lambda lvl, msg: None)
    zip_path = RUNTIME_DIR / "aether_download.zip"
    target_aether = CORES_DIR / "aether.exe"
    pt_dir = CORES_DIR / "pt"
    pt_dir.mkdir(parents=True, exist_ok=True)
    target_psiphon = pt_dir / "psiphon-tunnel-core.exe"

    log("INFO", "Downloading built-in Aether v2.5.0 anti-DPI engine...")
    req = urllib.request.Request(AETHER_WIN_URL, headers={"User-Agent": USER_AGENT})
    tmp = zip_path.with_suffix(".zip.part")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            with open(tmp, "wb") as f:
                shutil.copyfileobj(resp, f, length=65536)
        tmp.replace(zip_path)
        got_aether = False
        got_psiphon = False
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                bn = Path(member.filename).name.lower()
                if bn == "aether.exe":
                    part = target_aether.with_suffix(".exe.part")
                    with zf.open(member) as src, open(part, "wb") as dst:
                        shutil.copyfileobj(src, dst, length=65536)
                    part.replace(target_aether)
                    got_aether = True
                elif bn == "psiphon-tunnel-core.exe":
                    part = target_psiphon.with_suffix(".exe.part")
                    with zf.open(member) as src, open(part, "wb") as dst:
                        shutil.copyfileobj(src, dst, length=65536)
                    part.replace(target_psiphon)
                    got_psiphon = True
        if not got_aether or not target_aether.is_file():
            raise RuntimeError("Could not extract aether.exe from archive")
        if not got_psiphon or not target_psiphon.is_file():
            log("WARNING", "psiphon-tunnel-core.exe not found in archive; continuing with core Aether.")
        log("INFO", "Built-in Aether engine ready.")
        return target_aether
    finally:
        zip_path.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)


def terminate_proc_tree(proc: subprocess.Popen | None) -> None:
    """Force-terminate a helper process AND all child processes (e.g. psiphon-tunnel-core.exe) cleanly."""
    if proc is None:
        return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        if proc.poll() is None:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=4,
                    creationflags=flags,
                )
            else:
                proc.terminate()
            try:
                proc.wait(timeout=2.0)
            except Exception:
                proc.kill()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _pick_aux_port(exclude_port: int) -> int:
    for cand in range(exclude_port + 1, exclude_port + 40):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                s.bind(("127.0.0.1", cand))
                return cand
        except OSError:
            continue
    return exclude_port + 1


def _tcp_port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


def _run_aether_stage(
    aether_exe: Path,
    psiphon_exe: Path | None,
    work_dir: Path,
    args: list[str],
    ready_substr: str,
    listen_port: int,
    timeout_sec: float,
    stage_label: str,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None,
    log: Callable[[str, str], None],
) -> tuple[subprocess.Popen | None, str]:
    """Launch an Aether stage, wait for genuine data-plane + listener readiness, and keep draining stdout."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cmd = [str(aether_exe)] + list(args)
    if psiphon_exe and psiphon_exe.is_file() and any(
        f in args for f in ("--psiphon", "--psiphon-reverse", "--psiphon-only", "--handshake-via")
    ):
        cmd.extend(["--psiphon-bin", str(psiphon_exe)])

    log("INFO", f"Starting {stage_label}...")
    proc = subprocess.Popen(
        cmd,
        cwd=str(work_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=flags,
    )
    if assign_job_fn:
        assign_job_fn(proc)

    ready_evt = threading.Event()
    recent_lines: list[str] = []
    live_forward = [False]
    needle = ready_substr.lower()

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
                if len(recent_lines) > 30:
                    del recent_lines[:10]
                low = line.lower()
                if needle in low:
                    ready_evt.set()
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
        if ready_evt.is_set() and _tcp_port_open(listen_port):
            live_forward[0] = True
            log("INFO", f"{stage_label} connected and verified.")
            return proc, ""
        time.sleep(0.15)

    tail = " | ".join(recent_lines[-2:]) if recent_lines else f"{stage_label} timed out"
    terminate_proc_tree(proc)
    return None, tail


def start_builtin_helper(
    mode: str,
    socks_port: int,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None = None,
    log_fn: Callable[[str, str], None] | None = None,
) -> tuple[subprocess.Popen, dict[str, Any]]:
    """Start Iran-ISP-proof Aether MASQUE 1 (DE), MASQUE 2 (DE), or Gool (WireGuard-in-MASQUE) on 127.0.0.1:<socks_port>."""
    prof = get_builtin_profile(mode)
    if not prof:
        raise ValueError(f"Unknown built-in mode: {mode}")

    ensure_dirs()
    log = log_fn or (lambda lvl, msg: None)
    aether_exe = ensure_helper_binary("aether", log_fn=log)
    _, psiphon_exe = get_aether_paths()

    work_dir = RUNTIME_DIR / "builtin" / "aether"
    work_dir.mkdir(parents=True, exist_ok=True)
    aux_port = _pick_aux_port(socks_port)
    bind_main = f"127.0.0.1:{socks_port}"
    bind_aux = f"127.0.0.1:{aux_port}"

    proc: subprocess.Popen | None = None
    last_err = ""

    if prof["id"] == "masque1":
        cfg_path = str(work_dir / "aether-masque1.toml")
        # 1. Full-speed Germany DE via QUIC handshake migration + STUN/QUIC-v2 opener for Iran ISPs
        # 2. Fallback if UDP/QUIC blocked: Anti-DPI Fragmented HTTP/2 + Psiphon-Reverse DE (WARP DE!)
        # 3. Fallback if direct Psiphon blocked: Fragmented MASQUE H2 carrying Psiphon DE inside
        stages = [
            (
                "MASQUE 1 (DE • HTTP/3 QUIC)",
                [
                    "--masque", "--h3", "--handshake-via", "DE", "--exit-loc", "DE",
                    "--opener", "auto", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "12",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m1_h3"),
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                20.0,
            ),
            (
                "MASQUE 1 (DE • HTTP/2 WARP)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "20",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m1_rev"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_aux,
                    "--exit-loc", "DE",
                ],
                f"socks5 server listening on {bind_main}",
                48.0,
            ),
            (
                "MASQUE 1 (DE • Anti-DPI Tunnel)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "20",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m1_in"),
                    "--bind", bind_aux,
                    "--psiphon", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_main,
                ],
                "psiphon is ready",
                50.0,
            ),
        ]
    elif prof["id"] == "masque2":
        cfg_path = str(work_dir / "aether-masque2.toml")
        # Straight to Anti-DPI Fragmented HTTP/2 TCP -> Always Germany DE (zero UDP wait!)
        # 1. Psiphon CDN-Fronted DE -> Fragmented MASQUE H2 (Cloudflare WARP DE, warp=on, ~20s!)
        # 2. Fallback if direct Psiphon blocked: Fragmented MASQUE H2 -> Psiphon DE (ISP only sees Cloudflare HTTPS!)
        stages = [
            (
                "MASQUE 2 (DE • HTTP/2 WARP)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "20",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m2_rev"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_aux,
                    "--exit-loc", "DE",
                ],
                f"socks5 server listening on {bind_main}",
                45.0,
            ),
            (
                "MASQUE 2 (DE • HTTP/2 Anti-DPI)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "20",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m2_in"),
                    "--bind", bind_aux,
                    "--psiphon", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_main,
                ],
                "psiphon is ready",
                50.0,
            ),
        ]
    elif prof["id"] == "psiphon":
        # Standalone Psiphon via Aether (Germany DE first, then CDN-Fronted DE, then fastest region)
        stages = [
            (
                "Psiphon (DE • Auto)",
                [
                    "--psiphon-only", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                    "--psiphon-dir", str(work_dir / "ps_only_de"),
                    "--bind", bind_main,
                ],
                "psiphon is ready",
                42.0,
            ),
            (
                "Psiphon (DE • CDN Fronting)",
                [
                    "--psiphon-only", "--psiphon-mode", "cdn", "--psiphon-region", "DE",
                    "--psiphon-dir", str(work_dir / "ps_only_cdn"),
                    "--bind", bind_main,
                ],
                "psiphon is ready",
                45.0,
            ),
            (
                "Psiphon (Fastest Region)",
                [
                    "--psiphon-only", "--psiphon-mode", "auto",
                    "--psiphon-dir", str(work_dir / "ps_only_any"),
                    "--bind", bind_main,
                ],
                "psiphon is ready",
                42.0,
            ),
        ]
    else:  # gool
        cfg_path = str(work_dir / "aether-gool.toml")
        # 1. Real WireGuard-over-MASQUE HTTP/3 + STUN/QUIC-v2 opener + Foreign NAT64
        # 2. Real WireGuard-over-MASQUE HTTP/2 + Fragment + Foreign NAT64 (3s cached reconnect!)
        # 3. Safety fallback: Fragmented MASQUE H2 -> Psiphon DE
        stages = [
            (
                "Gool (WARP-in-MASQUE HTTP/3)",
                [
                    "--gool", "--h3", "--opener", "auto", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "9",
                    "--masque-config", cfg_path,
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                12.0,
            ),
            (
                "Gool (WARP-in-MASQUE HTTP/2)",
                [
                    "--gool", "--h2", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "22",
                    "--masque-config", cfg_path,
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                40.0,
            ),
            (
                "Gool (DE Anti-DPI Backup)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--quick-reconnect", "-4",
                    "--startup-secs", "22",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_gool_in"),
                    "--bind", bind_aux,
                    "--psiphon", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_main,
                ],
                "psiphon is ready",
                48.0,
            ),
        ]

    for stage_label, args, ready_sub, tout in stages:
        proc, last_err = _run_aether_stage(
            aether_exe, psiphon_exe, work_dir, args, ready_sub, socks_port, tout, stage_label, assign_job_fn, log
        )
        if proc is not None:
            break
        log("WARNING", f"{stage_label} unavailable on this network; switching automatically to next route...")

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
