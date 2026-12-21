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


def _pick_free_local_ports(start_port: int, count: int) -> list[int]:
    """Allocate `count` distinct free TCP ports on 127.0.0.1 for parallel route racing."""
    chosen: list[int] = []
    used: set[int] = set()
    for cand in range(start_port, min(65500, start_port + 220)):
        if len(chosen) >= count:
            break
        if cand in used:
            continue
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.settimeout(0.05)
                if probe.connect_ex(("127.0.0.1", cand)) == 0:
                    continue
        except OSError:
            pass
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                s.bind(("127.0.0.1", cand))
                chosen.append(cand)
                used.add(cand)
        except OSError:
            continue
    while len(chosen) < count:
        p = start_port + len(chosen) + 1
        while p in used:
            p += 1
        chosen.append(p)
        used.add(p)
    return chosen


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
        payload = json.dumps({"DNSResolverAlternateServers": ["1.1.1.1", "1.0.0.1", "8.8.8.8", "9.9.9.9"]})
        if not overlay.is_file() or overlay.read_text(encoding="utf-8", errors="ignore").strip() != payload:
            overlay.write_text(payload, encoding="utf-8")
        return overlay
    except Exception:
        return None


def _kill_procs_parallel(procs: list[subprocess.Popen]) -> None:
    """Terminate multiple losing racer process trees in parallel for instant cleanup."""
    if not procs:
        return
    threads = [threading.Thread(target=terminate_proc_tree, args=(p,), daemon=True) for p in procs]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=3.0)


def _seed_shared_identity(work_dir: Path, target_cfg: Path, kind: str) -> None:
    """Reuse an already-provisioned WARP/MASQUE identity so lanes skip slow Cloudflare API registration."""
    try:
        if target_cfg.is_file() and target_cfg.stat().st_size > 200:
            return
        shared = work_dir / (f"aether-{kind}-shared.toml")
        candidates = [shared]
        if kind == "masque":
            candidates.extend(sorted(work_dir.glob("aether-m*.toml")))
        else:
            candidates.extend(sorted(work_dir.glob("aether-gool*.toml")))
        for cand in candidates:
            if cand == target_cfg or cand.name.endswith(("-lastconn.toml", "-gool.toml", "-secondary.toml")):
                continue
            if cand.is_file() and cand.stat().st_size > 200:
                shutil.copy2(cand, target_cfg)
                # Also seed Gool inner wireguard identity if present beside the donor
                if kind == "gool":
                    donor_inner = cand.with_name(cand.stem + "-gool.toml")
                    tgt_inner = target_cfg.with_name(target_cfg.stem + "-gool.toml")
                    if donor_inner.is_file() and donor_inner.stat().st_size > 150 and not tgt_inner.is_file():
                        shutil.copy2(donor_inner, tgt_inner)
                return
    except Exception:
        pass


def _save_shared_identity(work_dir: Path, winner_cfg: Path | None, kind: str) -> None:
    """Persist a verified MASQUE/Gool identity to the shared seed file for instant future connects."""
    try:
        if not winner_cfg or not winner_cfg.is_file() or winner_cfg.stat().st_size <= 200:
            return
        shared = work_dir / f"aether-{kind}-shared.toml"
        shutil.copy2(winner_cfg, shared)
        if kind == "gool":
            win_inner = winner_cfg.with_name(winner_cfg.stem + "-gool.toml")
            if win_inner.is_file() and win_inner.stat().st_size > 150:
                shutil.copy2(win_inner, shared.with_name(shared.stem + "-gool.toml"))
    except Exception:
        pass


def _load_last_winner(work_dir: Path, cache_key: str) -> str:
    try:
        p = work_dir / f"last_winner_{cache_key}.json"
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
            return str(data.get("racer_id") or "")
    except Exception:
        pass
    return ""


def _save_last_winner(work_dir: Path, cache_key: str, racer_id: str) -> None:
    try:
        p = work_dir / f"last_winner_{cache_key}.json"
        p.write_text(json.dumps({"racer_id": racer_id, "ts": int(time.time())}), encoding="utf-8")
    except Exception:
        pass


def _race_aether_wave(
    aether_exe: Path,
    psiphon_exe: Path | None,
    servers_txt: Path | None,
    overlay_json: Path | None,
    work_dir: Path,
    racers: list[dict[str, Any]],
    base_socks_port: int,
    wave_timeout_sec: float,
    assign_job_fn: Callable[[subprocess.Popen], bool] | None,
    log: Callable[[str, str], None],
    cancel_event: threading.Event | None = None,
) -> tuple[subprocess.Popen | None, int, str, str]:
    """Low-congestion 2-lane route racer (NEVER runs >1 Psiphon simultaneously to avoid flooding ADSL modems).

    The FIRST route that completes genuine end-to-end data-plane validation and opens its local SOCKS5
    listener wins immediately; all losing racers are cleanly terminated in parallel.
    Returns (winning_proc, winning_port, winning_racer_id, last_err).
    """
    if not racers:
        return None, base_socks_port, "", "No routes configured"

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    env_map = os.environ.copy()
    env_map.setdefault("AETHER_MASQUE_H2_KEEPALIVE_SECS", "10")
    env_map.setdefault("AETHER_MASQUE_H2_KEEPALIVE_TIMEOUT_SECS", "25")
    env_map.setdefault("AETHER_MASQUE_RECONNECT_SECS", "1")
    ports = _pick_free_local_ports(base_socks_port, len(racers) * 2)
    slots: list[dict[str, Any]] = []
    for idx, r in enumerate(racers):
        main_p = ports[idx * 2]
        aux_p = ports[idx * 2 + 1]
        bind_main = f"127.0.0.1:{main_p}"
        bind_aux = f"127.0.0.1:{aux_p}"
        args = list(r["args_fn"](bind_main, bind_aux))
        needle = str(r["ready_fn"](bind_main)).lower()
        slots.append({
            "id": str(r["id"]),
            "label": str(r["label"]),
            "delay": float(r.get("delay", 0.0)),
            "port": main_p,
            "args": args,
            "needle": needle,
            "cfg_path": r.get("cfg_path"),
            "started": False,
            "proc": None,
            "ready_evt": threading.Event(),
            "live_forward": [False],
            "recent": [],
        })

    def _launch_slot(slot: dict[str, Any]) -> None:
        slot["started"] = True
        args = slot["args"]
        cmd = [str(aether_exe)] + args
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

        log("INFO", f"Trying route: {slot['label']}...")
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(work_dir),
                env=env_map,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
        except Exception as exc:
            slot["recent"].append(str(exc))
            return
        if assign_job_fn:
            assign_job_fn(proc)
        slot["proc"] = proc

        def _drain(p=proc, s=slot) -> None:
            try:
                if not p.stdout:
                    return
                for raw in iter(p.stdout.readline, b""):
                    if not raw:
                        break
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    s["recent"].append(line)
                    if len(s["recent"]) > 30:
                        del s["recent"][:12]
                    low = line.lower()
                    if s["needle"] in low:
                        s["ready_evt"].set()
                    if s["live_forward"][0]:
                        lvl = "ERROR" if ("error" in low or "fatal" in low) else ("WARNING" if "warn" in low else "INFO")
                        log(lvl, line)
            except Exception:
                pass
            finally:
                try:
                    if p.stdout:
                        p.stdout.close()
                except Exception:
                    pass

        threading.Thread(target=_drain, daemon=True).start()

    t0 = time.time()
    deadline = t0 + wave_timeout_sec
    last_err = ""

    while time.time() < deadline:
        if cancel_event is not None and cancel_event.is_set():
            _kill_procs_parallel([s["proc"] for s in slots if s["proc"] is not None])
            return None, base_socks_port, "", "Cancelled by user"

        elapsed = time.time() - t0
        for s in slots:
            if not s["started"] and elapsed >= s["delay"]:
                _launch_slot(s)

        # Check for a validated winner first
        for s in slots:
            p = s["proc"]
            if p is not None and p.poll() is None and s["ready_evt"].is_set() and _tcp_port_open(s["port"]):
                s["live_forward"][0] = True
                losers = [o["proc"] for o in slots if o is not s and o["proc"] is not None]
                if losers:
                    threading.Thread(target=_kill_procs_parallel, args=(losers,), daemon=True).start()
                log("INFO", f"{s['label']} connected and verified in {elapsed:.1f}s.")
                return p, int(s["port"]), s["id"], ""

        # Early wave exit if all racers launched and every one exited
        if all(s["started"] for s in slots) and all(s["proc"] is None or s["proc"].poll() is not None for s in slots):
            tails = [" | ".join(s["recent"][-2:]) for s in slots if s["recent"]]
            last_err = " ; ".join(tails[-2:]) if tails else "All routes exited"
            return None, base_socks_port, "", last_err

        time.sleep(0.15)

    tails = [" | ".join(s["recent"][-2:]) for s in slots if s["recent"]]
    last_err = " ; ".join(tails[-2:]) if tails else "Routes timed out on this network"
    _kill_procs_parallel([s["proc"] for s in slots if s["proc"] is not None])
    return None, base_socks_port, "", last_err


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
    """Start ADSL/Iran-ISP-proof Aether MASQUE 1, MASQUE 2, Gool, or Psiphon without flooding home ADSL modems.

    Critical rule: NEVER run more than ONE psiphon-tunnel-core process at a time! Each wave pairs at most
    one uncontested Psiphon reverse tunnel with one lightweight non-Psiphon direct route (and pre-seeds
    shared WARP identities to eliminate duplicate Cloudflare API registrations and 429 throttling).
    """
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

    region = str(psiphon_region or "").strip().upper()
    if region not in VALID_PSIPHON_CODES:
        region = ""

    cache_key = f"{prof['id']}_{region.lower()}" if (prof["id"] == "psiphon" and region) else prof["id"]
    last_winner = _load_last_winner(work_dir, cache_key)

    def _ready_socks(bind_main: str) -> str:
        return f"socks5 server listening on {bind_main}"

    def _ready_psiphon(_bind_main: str) -> str:
        return "psiphon is ready"

    def _prep_cfg(filename: str, kind: str) -> Path:
        p = work_dir / filename
        _seed_shared_identity(work_dir, p, kind)
        return p

    # List of (wave_racers, wave_timeout_sec) — STRICTLY <= 1 Psiphon process per wave!
    waves: list[tuple[list[dict[str, Any]], float]] = []
    id_kind = "gool" if prof["id"] == "gool" else "masque"

    if prof["id"] == "masque1":
        c_rev_de = _prep_cfg("aether-m1-rev-de.toml", "masque")
        c_rev_any = _prep_cfg("aether-m1-rev-any.toml", "masque")
        c_h2 = _prep_cfg("aether-m1-h2.toml", "masque")
        c_rev_cdn = _prep_cfg("aether-m1-rev-cdn.toml", "masque")
        waves = [
            (
                [
                    {
                        "id": "m1_rev_de",
                        "label": "MASQUE 1 (DE • WARP-over-Psiphon)",
                        "delay": 0.0,
                        "cfg_path": c_rev_de,
                        "args_fn": lambda bm, ba, cf=c_rev_de: [
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "65",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_m1_rev_de"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                68.0,
            ),
            (
                [
                    {
                        "id": "m1_rev_any",
                        "label": "MASQUE 1 (ADSL WARP-over-Psiphon Auto)",
                        "delay": 0.0,
                        "cfg_path": c_rev_any,
                        "args_fn": lambda bm, ba, cf=c_rev_any: [
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "70",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_m1_rev_any"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                    {
                        "id": "m1_h2_direct",
                        "label": "MASQUE 1 (Direct HTTP/2 Anti-DPI)",
                        "delay": 0.0,
                        "cfg_path": c_h2,
                        "args_fn": lambda bm, _ba, cf=c_h2: [
                            "--masque", "--h2", "--fragment", "--noize", "gfw", "--turbo", "-4",
                            "--api-address", "104.18.0.6", "--exit-loc", "!IR",
                            "--startup-secs", "45",
                            "--masque-config", str(cf),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                78.0,
            ),
            (
                [
                    {
                        "id": "m1_rev_cdn",
                        "label": "MASQUE 1 (ADSL CDN Fronting Rescue)",
                        "delay": 0.0,
                        "cfg_path": c_rev_cdn,
                        "args_fn": lambda bm, ba, cf=c_rev_cdn: [
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "75",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_m1_rev_cdn"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                    {
                        "id": "m1_wg_gfw",
                        "label": "MASQUE 1 (Obfuscated WireGuard GFW)",
                        "delay": 0.0,
                        "args_fn": lambda bm, _ba: [
                            "--wg", "--noize", "gfw", "--turbo", "-4",
                            "--wg-config", str(work_dir / "aether-m1-wg.toml"),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                82.0,
            ),
        ]
    elif prof["id"] == "masque2":
        c_rev_de = _prep_cfg("aether-m2-rev-de.toml", "masque")
        c_rev_any = _prep_cfg("aether-m2-rev-any.toml", "masque")
        c_h2 = _prep_cfg("aether-m2-h2.toml", "masque")
        c_rev_cdn = _prep_cfg("aether-m2-rev-cdn.toml", "masque")
        waves = [
            (
                [
                    {
                        "id": "m2_rev_de",
                        "label": "MASQUE 2 (DE • ADSL WARP-over-Psiphon)",
                        "delay": 0.0,
                        "cfg_path": c_rev_de,
                        "args_fn": lambda bm, ba, cf=c_rev_de: [
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "65",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_m2_rev_de"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto", "--psiphon-region", "DE",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                68.0,
            ),
            (
                [
                    {
                        "id": "m2_rev_cdn",
                        "label": "MASQUE 2 (ADSL CDN Fronting Rescue)",
                        "delay": 0.0,
                        "cfg_path": c_rev_cdn,
                        "args_fn": lambda bm, ba, cf=c_rev_cdn: [
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "75",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_m2_rev_cdn"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                    {
                        "id": "m2_h2_direct",
                        "label": "MASQUE 2 (Direct HTTP/2 Anti-DPI)",
                        "delay": 0.0,
                        "cfg_path": c_h2,
                        "args_fn": lambda bm, _ba, cf=c_h2: [
                            "--masque", "--h2", "--fragment", "--noize", "gfw", "--turbo", "--quick-reconnect", "-4",
                            "--api-address", "104.18.0.6", "--exit-loc", "!IR",
                            "--startup-secs", "42",
                            "--masque-config", str(cf),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                82.0,
            ),
            (
                [
                    {
                        "id": "m2_rev_any",
                        "label": "MASQUE 2 (ADSL WARP-over-Psiphon Auto)",
                        "delay": 0.0,
                        "cfg_path": c_rev_any,
                        "args_fn": lambda bm, ba, cf=c_rev_any: [
                            "--masque", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "70",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_m2_rev_any"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                    {
                        "id": "m2_wg_gfw",
                        "label": "MASQUE 2 (Obfuscated WireGuard GFW)",
                        "delay": 0.0,
                        "args_fn": lambda bm, _ba: [
                            "--wg", "--noize", "gfw", "--turbo", "-4",
                            "--wg-config", str(work_dir / "aether-m2-wg.toml"),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                78.0,
            ),
        ]
    elif prof["id"] == "psiphon":
        # Strictly 1 psiphon-tunnel-core at a time so ADSL upload/NAT never saturates!
        reg_args = ["--psiphon-region", region] if region else []
        reg_lbl = region if region else "Auto"
        dir_suffix = region.lower() if region else "auto"
        cdn_reg_args = ["--psiphon-region", region] if region in ("ES", "JP", "SE") else []
        waves = [
            (
                [
                    {
                        "id": "ps_auto",
                        "label": f"Psiphon ({reg_lbl} • Auto)",
                        "delay": 0.0,
                        "args_fn": lambda bm, _ba: [
                            "--psiphon-only", "--psiphon-mode", "auto",
                            *reg_args,
                            "--psiphon-dir", str(work_dir / f"ps_only_{dir_suffix}"),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_psiphon,
                    },
                ],
                42.0,
            ),
            (
                [
                    {
                        "id": "ps_cdn",
                        "label": "Psiphon (CDN Fronting)",
                        "delay": 0.0,
                        "args_fn": lambda bm, _ba: [
                            "--psiphon-only", "--psiphon-mode", "cdn",
                            *cdn_reg_args,
                            "--psiphon-dir", str(work_dir / "ps_only_cdn"),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_psiphon,
                    },
                ],
                48.0,
            ),
        ]
        if region:
            waves.append((
                [
                    {
                        "id": "ps_any_auto",
                        "label": "Psiphon (Fastest of 26 Countries)",
                        "delay": 0.0,
                        "args_fn": lambda bm, _ba: [
                            "--psiphon-only", "--psiphon-mode", "auto",
                            "--psiphon-dir", str(work_dir / "ps_only_auto"),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_psiphon,
                    },
                ],
                42.0,
            ))
        waves.append((
            [
                {
                    "id": "ps_wg",
                    "label": f"Psiphon ({reg_lbl} • Obfuscated WireGuard)",
                    "delay": 0.0,
                    "args_fn": lambda bm, ba: [
                        "--wg", "--noize", "gfw", "--turbo", "-4",
                        "--wg-config", str(work_dir / "aether-ps-wg.toml"),
                        "--psiphon-dir", str(work_dir / f"ps_wg_{dir_suffix}"),
                        "--bind", ba,
                        "--psiphon", "--psiphon-mode", "auto",
                        *reg_args,
                        "--psiphon-bind", bm,
                    ],
                    "ready_fn": _ready_psiphon,
                },
            ],
            55.0,
        ))
    else:  # gool
        c_rev = _prep_cfg("aether-gool-rev.toml", "gool")
        c_h3 = _prep_cfg("aether-gool-h3.toml", "gool")
        c_cdn = _prep_cfg("aether-gool-cdn.toml", "gool")
        c_h2 = _prep_cfg("aether-gool-h2.toml", "gool")
        c_mim = _prep_cfg("aether-gool-mim.toml", "masque")
        waves = [
            (
                [
                    {
                        "id": "g_rev_auto",
                        "label": "Gool (ADSL WARP-in-MASQUE Reverse)",
                        "delay": 0.0,
                        "cfg_path": c_rev,
                        "args_fn": lambda bm, ba, cf=c_rev: [
                            "--gool", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "85",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_gool_rev"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "auto",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                    {
                        "id": "g_h3_direct",
                        "label": "Gool (Direct HTTP/3 QUIC)",
                        "delay": 0.0,
                        "cfg_path": c_h3,
                        "args_fn": lambda bm, _ba, cf=c_h3: [
                            "--gool", "--h3", "--opener", "auto", "--fragment", "--turbo", "--quick-reconnect", "-4",
                            "--api-address", "104.18.0.6",
                            "--startup-secs", "35",
                            "--masque-config", str(cf),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                95.0,
            ),
            (
                [
                    {
                        "id": "g_rev_cdn",
                        "label": "Gool (ADSL CDN Fronting Rescue)",
                        "delay": 0.0,
                        "cfg_path": c_cdn,
                        "args_fn": lambda bm, ba, cf=c_cdn: [
                            "--gool", "--h2", "--peer", "162.159.198.2:443", "--turbo", "-4",
                            "--startup-secs", "85",
                            "--masque-config", str(cf),
                            "--psiphon-dir", str(work_dir / "ps_gool_cdn"),
                            "--bind", bm,
                            "--psiphon-reverse", "--psiphon-mode", "cdn",
                            "--psiphon-bind", ba,
                        ],
                        "ready_fn": _ready_socks,
                    },
                    {
                        "id": "g_h2_direct",
                        "label": "Gool (Direct HTTP/2 Fragment)",
                        "delay": 0.0,
                        "cfg_path": c_h2,
                        "args_fn": lambda bm, _ba, cf=c_h2: [
                            "--gool", "--h2", "--fragment", "--turbo", "--quick-reconnect", "-4",
                            "--api-address", "104.18.0.6",
                            "--startup-secs", "45",
                            "--masque-config", str(cf),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                95.0,
            ),
            (
                [
                    {
                        "id": "g_wg_gfw",
                        "label": "Gool (Obfuscated WireGuard GFW)",
                        "delay": 0.0,
                        "args_fn": lambda bm, _ba: [
                            "--wg", "--noize", "gfw", "--turbo", "-4",
                            "--wg-config", str(work_dir / "aether-gool-wg.toml"),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                    {
                        "id": "g_mim_h2",
                        "label": "Gool (MASQUE-in-MASQUE HTTP/2)",
                        "delay": 0.0,
                        "cfg_path": c_mim,
                        "args_fn": lambda bm, _ba, cf=c_mim: [
                            "--mim", "--h2", "--fragment", "--turbo", "-4",
                            "--api-address", "104.18.0.6",
                            "--startup-secs", "45",
                            "--masque-config", str(cf),
                            "--bind", bm,
                        ],
                        "ready_fn": _ready_socks,
                    },
                ],
                55.0,
            ),
        ]

    # Smart instant-reconnect memory: promote the wave containing last_winner to #1 WITHOUT piling 2 Psiphons together
    # and WITHOUT ever letting a non-DE fallback bypass Wave 1 Germany (DE) on MASQUE 1 / MASQUE 2 (or a user-selected Psiphon region)!
    allow_promote = (
        bool(last_winner)
        and prof["id"] not in ("masque1", "masque2")
        and not (prof["id"] == "psiphon" and region and last_winner in ("ps_any_auto", "ps_cdn"))
    )
    if allow_promote:
        for wi, (w_racers, _wt) in enumerate(waves):
            if any(r["id"] == last_winner for r in w_racers):
                if wi > 0:
                    waves.insert(0, waves.pop(wi))
                break

    proc: subprocess.Popen | None = None
    win_port = socks_port
    win_id = ""
    last_err = ""

    for wave_idx, (wave, tout) in enumerate(waves, start=1):
        if not wave:
            continue
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("Connection cancelled")
        log("INFO", f"Starting {prof['name']} stage {wave_idx}/{len(waves)} ({len(wave)} clean route(s))...")
        proc, win_port, win_id, last_err = _race_aether_wave(
            aether_exe, psiphon_exe, servers_txt, overlay_json, work_dir,
            wave, socks_port, tout, assign_job_fn, log, cancel_event=cancel_event,
        )
        if proc is not None:
            if win_id:
                _save_last_winner(work_dir, cache_key, win_id)
                win_r = next((r for r in wave if r["id"] == win_id), None)
                if win_r and win_r.get("cfg_path") and prof["id"] != "psiphon":
                    _save_shared_identity(work_dir, win_r["cfg_path"], id_kind)
            break
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("Connection cancelled")
        if wave_idx < len(waves):
            log("WARNING", f"{prof['name']} stage {wave_idx} unavailable; switching cleanly to next route...")

    if proc is None:
        raise RuntimeError(f"{prof['name']} failed to connect: {last_err}")

    display_name = f"Psiphon • {region}" if (prof["id"] == "psiphon" and region) else prof["name"]
    synthetic_cfg: dict[str, Any] = {
        "id": -1,
        "name": display_name,
        "protocol": "socks",
        "address": "127.0.0.1",
        "port": int(win_port),
        "uuid": "",
        "password": "",
        "network": "tcp",
        "security": "none",
        "builtin_mode": prof["id"],
        "psiphon_region": region if prof["id"] == "psiphon" else "",
        "extra": {},
    }
    return proc, synthetic_cfg
