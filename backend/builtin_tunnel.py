"""Built-in free, zero-config Aether (Cloudflare MASQUE Germany DE, Gool WireGuard-over-MASQUE & Psiphon DE) manager."""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
import zipfile
import zlib
from pathlib import Path
from typing import Any, Callable

from backend.paths import ASSETS_DIR, CORES_DIR, RESOURCE_DIR, RUNTIME_DIR, ensure_dirs

USER_AGENT = "HidiRay/2.4 (+https://github.com/darkmanix138-stack/hidiray)"

# Official pinned Rust Aether v2.5.0 Windows x64 archive (includes aether.exe + pt/psiphon-tunnel-core.exe)
AETHER_WIN_URL = "https://github.com/CluvexStudio/Aether/releases/download/v2.5.0/aether-windows-x86_64.zip"
PSIPHON_SERVERS_URL = "https://s3.amazonaws.com/psiphon/web/mjr4-p23r-puwl/server_list_compressed"

# All 26 real egress regions present in the signed Psiphon server list (+ "" Auto/Fastest)
PSIPHON_REGIONS: list[dict[str, str]] = [
    {"code": "", "flag": "⚡", "name_fa": "خودکار • سریع‌ترین", "name_en": "Auto • Fastest"},
    {"code": "DE", "flag": "🇩🇪", "name_fa": "آلمان", "name_en": "Germany"},
    {"code": "NL", "flag": "🇳🇱", "name_fa": "هلند", "name_en": "Netherlands"},
    {"code": "US", "flag": "🇺🇸", "name_fa": "آمریکا", "name_en": "United States"},
    {"code": "GB", "flag": "🇬🇧", "name_fa": "انگلیس", "name_en": "United Kingdom"},
    {"code": "CA", "flag": "🇨🇦", "name_fa": "کانادا", "name_en": "Canada"},
    {"code": "FR", "flag": "🇫🇷", "name_fa": "فرانسه", "name_en": "France"},
    {"code": "SE", "flag": "🇸🇪", "name_fa": "سوئد", "name_en": "Sweden"},
    {"code": "CH", "flag": "🇨🇭", "name_fa": "سوئیس", "name_en": "Switzerland"},
    {"code": "ES", "flag": "🇪🇸", "name_fa": "اسپانیا", "name_en": "Spain"},
    {"code": "SG", "flag": "🇸🇬", "name_fa": "سنگاپور", "name_en": "Singapore"},
    {"code": "JP", "flag": "🇯🇵", "name_fa": "ژاپن", "name_en": "Japan"},
    {"code": "PL", "flag": "🇵🇱", "name_fa": "لهستان", "name_en": "Poland"},
    {"code": "IT", "flag": "🇮🇹", "name_fa": "ایتالیا", "name_en": "Italy"},
    {"code": "AT", "flag": "🇦🇹", "name_fa": "اتریش", "name_en": "Austria"},
    {"code": "FI", "flag": "🇫🇮", "name_fa": "فنلاند", "name_en": "Finland"},
    {"code": "NO", "flag": "🇳🇴", "name_fa": "نروژ", "name_en": "Norway"},
    {"code": "BE", "flag": "🇧🇪", "name_fa": "بلژیک", "name_en": "Belgium"},
    {"code": "DK", "flag": "🇩🇰", "name_fa": "دانمارک", "name_en": "Denmark"},
    {"code": "IE", "flag": "🇮🇪", "name_fa": "ایرلند", "name_en": "Ireland"},
    {"code": "CZ", "flag": "🇨🇿", "name_fa": "چک", "name_en": "Czechia"},
    {"code": "RO", "flag": "🇷🇴", "name_fa": "رومانی", "name_en": "Romania"},
    {"code": "RS", "flag": "🇷🇸", "name_fa": "صربستان", "name_en": "Serbia"},
    {"code": "LT", "flag": "🇱🇹", "name_fa": "لیتوانی", "name_en": "Lithuania"},
    {"code": "IN", "flag": "🇮🇳", "name_fa": "هند", "name_en": "India"},
    {"code": "AU", "flag": "🇦🇺", "name_fa": "استرالیا", "name_en": "Australia"},
    {"code": "BR", "flag": "🇧🇷", "name_fa": "برزیل", "name_en": "Brazil"},
]
VALID_PSIPHON_CODES = {r["code"] for r in PSIPHON_REGIONS if r["code"]}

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
        "transport": "26 Countries • Anti-DPI",
        "desc_fa": "سایفون رایگان ۲۶ کشور بدون کانفیگ",
        "desc_en": "Free 26-country Psiphon anti-DPI",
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


def ensure_psiphon_servers(log_fn: Callable[[str, str], None] | None = None) -> Path | None:
    """Return path to unpacked offline psiphon-servers.txt (400+ signed Psiphon servers incl. DE).

    Avoids any dependency on s3.amazonaws.com (which is blocked on Iranian ISPs) by unpacking the
    bundled servers.dat embedded in HidiRay-Setup.exe / portable HidiRay.exe first.
    """
    ensure_dirs()
    pt_dir = CORES_DIR / "pt"
    pt_dir.mkdir(parents=True, exist_ok=True)
    target = pt_dir / "psiphon-servers.txt"
    if target.is_file() and target.stat().st_size > 50_000:
        return target

    # 1. Unpack offline bundled servers.dat (no internet needed!)
    packed_candidates = [
        pt_dir / "servers.dat",
        ASSETS_DIR / "psiphon" / "servers.dat",
        RESOURCE_DIR / "psiphon" / "servers.dat",
        RESOURCE_DIR / "data" / "assets" / "psiphon" / "servers.dat",
    ]
    for cand in packed_candidates:
        if cand.is_file() and cand.stat().st_size > 20_000:
            try:
                pkg = json.loads(zlib.decompress(cand.read_bytes()))
                data = str(pkg.get("data") or "")
                if len(data) > 50_000:
                    tmp = target.with_suffix(".txt.part")
                    tmp.write_text(data, encoding="utf-8")
                    tmp.replace(target)
                    return target
            except Exception:
                continue

    # 2. Best-effort online download fallback (only if bundled file wasn't present)
    try:
        req = urllib.request.Request(PSIPHON_SERVERS_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
        pkg = json.loads(zlib.decompress(raw))
        data = str(pkg.get("data") or "")
        if len(data) > 50_000:
            (pt_dir / "servers.dat").write_bytes(raw)
            tmp = target.with_suffix(".txt.part")
            tmp.write_text(data, encoding="utf-8")
            tmp.replace(target)
            return target
    except Exception:
        pass
    return None


def get_helper_exe_path(engine: str = "aether") -> Path | None:
    """Locate built-in helper binary in CORES_DIR."""
    a_ok, _ = get_aether_paths()
    return a_ok


def ensure_helper_binary(engine: str = "aether", log_fn: Callable[[str, str], None] | None = None) -> Path:
    """Return path to aether.exe (and ensure pt/psiphon-tunnel-core.exe + offline servers.txt are installed)."""
    ensure_dirs()
    ensure_psiphon_servers(log_fn=log_fn)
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


def ensure_psiphon_overlay(work_dir: Path) -> Path | None:
    """Write Oblivion-style Psiphon config overlay with alternate DNS resolvers to bypass Iran ISP DNS poisoning."""
    try:
        work_dir.mkdir(parents=True, exist_ok=True)
        overlay = work_dir / "psiphon-overlay.json"
        payload = json.dumps({"DNSResolverAlternateServers": ["1.1.1.1", "1.0.0.1", "8.8.8.8"]})
        if not overlay.is_file() or overlay.read_text(encoding="utf-8", errors="ignore").strip() != payload:
            overlay.write_text(payload, encoding="utf-8")
        return overlay
    except Exception:
        return None


def _run_aether_stage(
    aether_exe: Path,
    psiphon_exe: Path | None,
    servers_txt: Path | None,
    overlay_json: Path | None,
    work_dir: Path,
    args: list[str],
    ready_substr: str,
    listen_port: int,
    timeout_sec: float,
    stage_label: str,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None,
    log: Callable[[str, str], None],
    cancel_event: threading.Event | None = None,
) -> tuple[subprocess.Popen | None, str]:
    """Launch an Aether stage, wait for genuine data-plane + listener readiness, and keep draining stdout."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cmd = [str(aether_exe)] + list(args)
    uses_psiphon = any(
        f in args for f in ("--psiphon", "--psiphon-reverse", "--psiphon-only", "--handshake-via")
    )
    if uses_psiphon:
        if psiphon_exe and psiphon_exe.is_file():
            cmd.extend(["--psiphon-bin", str(psiphon_exe)])
        if servers_txt and servers_txt.is_file():
            cmd.extend(["--psiphon-server-entries", str(servers_txt)])
        if overlay_json and overlay_json.is_file():
            cmd.extend(["--psiphon-config", str(overlay_json)])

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
                if len(recent_lines) > 35:
                    del recent_lines[:15]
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
        if cancel_event is not None and cancel_event.is_set():
            terminate_proc_tree(proc)
            return None, "Cancelled by user"
        if proc.poll() is not None:
            tail = " | ".join(recent_lines[-3:]) if recent_lines else f"Exited ({proc.returncode})"
            return None, tail
        if ready_evt.is_set() and _tcp_port_open(listen_port):
            live_forward[0] = True
            log("INFO", f"{stage_label} connected and verified.")
            return proc, ""
        time.sleep(0.18)

    tail = " | ".join(recent_lines[-2:]) if recent_lines else f"{stage_label} timed out"
    terminate_proc_tree(proc)
    return None, tail


def _get_safe_aether_workdir() -> Path:
    """Return a guaranteed readable/writable Aether workdir isolated between Admin (TUN) and standard User runs.

    On Windows, Aether's `write_private_file()` strips inherited ACLs on `*.toml` and `aether-psiphon.json`,
    locking files created during an elevated Admin/TUN session to `BUILTIN\\Administrators` and causing
    `os error 5 (Access is denied)` on subsequent non-elevated runs. Isolating `admin/` vs `user/` eliminates
    cross-elevation ACL lockouts permanently.
    """
    from backend.sysproxy import is_admin

    base = RUNTIME_DIR / "builtin" / "aether"
    sub = "admin" if is_admin() else "user"
    cand = base / sub
    cand.mkdir(parents=True, exist_ok=True)
    try:
        for f in cand.glob("*.toml"):
            with open(f, "r+b"):
                pass
        return cand
    except PermissionError:
        alt = base / f"{sub}_fresh"
        alt.mkdir(parents=True, exist_ok=True)
        return alt


def start_builtin_helper(
    mode: str,
    socks_port: int,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None = None,
    log_fn: Callable[[str, str], None] | None = None,
    cancel_event: threading.Event | None = None,
    psiphon_region: str = "",
) -> tuple[subprocess.Popen, dict[str, Any]]:
    """Start Iran-ISP-proof Aether MASQUE 1 (DE), MASQUE 2 (DE), Gool, or Psiphon (26 regions) on 127.0.0.1:<socks_port>."""
    prof = get_builtin_profile(mode)
    if not prof:
        raise ValueError(f"Unknown built-in mode: {mode}")

    ensure_dirs()
    log = log_fn or (lambda lvl, msg: None)
    aether_exe = ensure_helper_binary("aether", log_fn=log)
    _, psiphon_exe = get_aether_paths()
    servers_txt = ensure_psiphon_servers(log_fn=log)

    work_dir = _get_safe_aether_workdir()
    overlay_json = ensure_psiphon_overlay(work_dir)
    aux_port = _pick_aux_port(socks_port)
    bind_main = f"127.0.0.1:{socks_port}"
    bind_aux = f"127.0.0.1:{aux_port}"

    region = str(psiphon_region or "").strip().upper()
    if region not in VALID_PSIPHON_CODES:
        region = ""

    proc: subprocess.Popen | None = None
    last_err = ""

    if prof["id"] == "masque1":
        cfg_path = str(work_dir / "aether-masque1.toml")
        # 1. Full-speed Germany DE via QUIC handshake migration + STUN/QUIC-v2 opener (Irancell/mobile)
        # 2. Direct Fragmented MASQUE H2 carrying Psiphon DE inside
        # 3. Mokhaberat/Asiatech bypass: MASQUE H2 WARP dialed THROUGH Psiphon DE (--peer skips scan!)
        # 4. Ultra-strict TCI/Asiatech rescue: MASQUE H2 WARP through Psiphon CDN-Fronting
        stages = [
            (
                "MASQUE 1 (DE • HTTP/3 QUIC)",
                [
                    "--masque", "--h3", "--handshake-via", "DE", "--exit-loc", "DE",
                    "--opener", "auto", "--fragment", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "18",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m1_h3"),
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                24.0,
            ),
            (
                "MASQUE 1 (DE • HTTP/2 Anti-DPI)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "24",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m1_in"),
                    "--bind", bind_aux,
                    "--psiphon", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_main,
                ],
                "psiphon is ready",
                34.0,
            ),
            (
                "MASQUE 1 (DE • HTTP/2 WARP Reverse)",
                [
                    "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "45",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m1_rev"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_aux,
                ],
                f"socks5 server listening on {bind_main}",
                68.0,
            ),
            (
                "MASQUE 1 (HTTP/2 WARP CDN Rescue)",
                [
                    "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "45",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m1_rev_cdn"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-mode", "cdn",
                    "--psiphon-bind", bind_aux,
                ],
                f"socks5 server listening on {bind_main}",
                68.0,
            ),
        ]
    elif prof["id"] == "masque2":
        cfg_path = str(work_dir / "aether-masque2.toml")
        # Fixed-line / Mokhaberat / Asiatech / Hamrah-e-Aval optimized HTTP/2 TCP (zero UDP wait!)
        # 1. Fragmented MASQUE H2 -> Psiphon DE inside
        # 2. Mokhaberat/Asiatech bypass: MASQUE H2 WARP dialed THROUGH Psiphon DE (--peer skips scan!)
        # 3. Ultra-strict TCI/Asiatech rescue: MASQUE H2 WARP through Psiphon CDN-Fronting
        # 4. Zero-Psiphon Direct Fragmented MASQUE H2
        stages = [
            (
                "MASQUE 2 (DE • HTTP/2 Anti-DPI)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "22",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m2_in"),
                    "--bind", bind_aux,
                    "--psiphon", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_main,
                ],
                "psiphon is ready",
                32.0,
            ),
            (
                "MASQUE 2 (DE • HTTP/2 WARP Reverse)",
                [
                    "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "45",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m2_rev"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                    "--psiphon-bind", bind_aux,
                ],
                f"socks5 server listening on {bind_main}",
                68.0,
            ),
            (
                "MASQUE 2 (HTTP/2 WARP CDN Rescue)",
                [
                    "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "45",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_m2_rev_cdn"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-mode", "cdn",
                    "--psiphon-bind", bind_aux,
                ],
                f"socks5 server listening on {bind_main}",
                68.0,
            ),
            (
                "MASQUE 2 (Direct HTTP/2 Anti-DPI)",
                [
                    "--masque", "--h2", "--fragment", "--noize", "gfw", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "35",
                    "--masque-config", cfg_path,
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                45.0,
            ),
        ]
    elif prof["id"] == "psiphon":
        cfg_path = str(work_dir / "aether-psiphon.toml")
        reg_args = ["--psiphon-region", region] if region else []
        reg_lbl = region if region else "Auto"
        dir_suffix = region.lower() if region else "auto"
        # Standalone Psiphon with pre-loaded offline 422 servers across 26 countries + DNS poisoning bypass
        # 1. Auto (user's chosen country OR fastest among all 26 countries!)
        # 2. Pure CDN Fronting (Fastly/CloudFront/Cloudflare/GitHub/Vercel/Bunny)
        # 3. Anti-DPI Shield: Fragmented MASQUE H2 carrying Psiphon inside (works for ANY of the 26 countries!)
        cdn_reg_args = ["--psiphon-region", region] if region in ("ES", "JP", "SE") else []
        stages = [
            (
                f"Psiphon ({reg_lbl} • Auto)",
                [
                    "--psiphon-only", "--psiphon-mode", "auto",
                    *reg_args,
                    "--psiphon-dir", str(work_dir / f"ps_only_{dir_suffix}"),
                    "--bind", bind_main,
                ],
                "psiphon is ready",
                45.0,
            ),
            (
                "Psiphon (CDN Fronting)",
                [
                    "--psiphon-only", "--psiphon-mode", "cdn",
                    *cdn_reg_args,
                    "--psiphon-dir", str(work_dir / "ps_only_cdn"),
                    "--bind", bind_main,
                ],
                "psiphon is ready",
                45.0,
            ),
            (
                f"Psiphon ({reg_lbl} • HTTP/2 Anti-DPI)",
                [
                    "--masque", "--h2", "--fragment", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "35",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / f"ps_h2_{dir_suffix}"),
                    "--bind", bind_aux,
                    "--psiphon", "--psiphon-mode", "auto",
                    *reg_args,
                    "--psiphon-bind", bind_main,
                ],
                "psiphon is ready",
                60.0,
            ),
        ]
    else:  # gool
        cfg_path = str(work_dir / "aether-gool.toml")
        # 1. Direct WireGuard-over-MASQUE HTTP/3 + STUN/QUIC-v2 opener (Irancell/mobile)
        # 2. Direct WireGuard-over-MASQUE HTTP/2 + Fragment
        # 3. Mokhaberat/Asiatech bypass: REAL Gool dialed THROUGH Psiphon (--peer skips scan!)
        # 4. Ultra-strict TCI/Asiatech rescue: REAL Gool dialed THROUGH Psiphon CDN-Fronting!
        # 5. MASQUE-in-MASQUE HTTP/2 zero-Psiphon backup
        stages = [
            (
                "Gool (WARP-in-MASQUE HTTP/3)",
                [
                    "--gool", "--h3", "--opener", "auto", "--fragment", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "16",
                    "--masque-config", cfg_path,
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                22.0,
            ),
            (
                "Gool (WARP-in-MASQUE HTTP/2)",
                [
                    "--gool", "--h2", "--fragment", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "24",
                    "--masque-config", cfg_path,
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                32.0,
            ),
            (
                "Gool (WARP-in-MASQUE Reverse)",
                [
                    "--gool", "--h2", "--peer", "162.159.198.2:443", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "48",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_gool_rev"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-mode", "auto",
                    "--psiphon-bind", bind_aux,
                ],
                f"socks5 server listening on {bind_main}",
                75.0,
            ),
            (
                "Gool (WARP-in-MASQUE CDN Rescue)",
                [
                    "--gool", "--h2", "--peer", "162.159.198.2:443", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "48",
                    "--masque-config", cfg_path,
                    "--psiphon-dir", str(work_dir / "ps_gool_rev_cdn"),
                    "--bind", bind_main,
                    "--psiphon-reverse", "--psiphon-mode", "cdn",
                    "--psiphon-bind", bind_aux,
                ],
                f"socks5 server listening on {bind_main}",
                75.0,
            ),
            (
                "Gool (MASQUE-in-MASQUE HTTP/2)",
                [
                    "--mim", "--h2", "--fragment", "--turbo", "--no-quick-reconnect", "-4",
                    "--startup-secs", "30",
                    "--masque-config", cfg_path,
                    "--bind", bind_main,
                ],
                f"socks5 server listening on {bind_main}",
                40.0,
            ),
        ]

    for stage_label, args, ready_sub, tout in stages:
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("Connection cancelled")
        proc, last_err = _run_aether_stage(
            aether_exe, psiphon_exe, servers_txt, overlay_json, work_dir, args, ready_sub, socks_port, tout,
            stage_label, assign_job_fn, log, cancel_event=cancel_event,
        )
        if proc is not None:
            break
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("Connection cancelled")
        log("WARNING", f"{stage_label} unavailable on this network; switching automatically to next route...")

    if proc is None:
        raise RuntimeError(f"{prof['name']} failed to connect: {last_err}")

    display_name = f"Psiphon • {region}" if (prof["id"] == "psiphon" and region) else prof["name"]
    synthetic_cfg: dict[str, Any] = {
        "id": -1,
        "name": display_name,
        "protocol": "socks",
        "address": "127.0.0.1",
        "port": int(socks_port),
        "uuid": "",
        "password": "",
        "network": "tcp",
        "security": "none",
        "builtin_mode": prof["id"],
        "psiphon_region": region if prof["id"] == "psiphon" else "",
        "extra": {},
    }
    return proc, synthetic_cfg
