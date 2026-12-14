"""GitHub Release Version Checker & True In-App Self-Updater for HidiRay (Windows)."""
from __future__ import annotations

import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from backend import __github__, __version__
from backend.paths import RUNTIME_DIR, ensure_dirs

GITHUB_REPO = "darkmanix138-stack/hidiray"
RELEASES_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RAW_VERSION_URL = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/backend/__init__.py"
RELEASES_PAGE_URL = f"{__github__}/releases/latest"


def parse_version(ver: str) -> tuple[int, ...]:
    """Convert 'v1.2.3' or '1.2.0' into a comparable integer tuple (1, 2, 3)."""
    nums = re.findall(r"\d+", str(ver or ""))
    return tuple(int(n) for n in nums[:4]) if nums else (0,)


def is_newer_version(latest: str, current: str = __version__) -> bool:
    """Return True if `latest` is strictly newer than `current`."""
    l_tup = parse_version(latest)
    c_tup = parse_version(current)
    max_len = max(len(l_tup), len(c_tup))
    l_pad = l_tup + (0,) * (max_len - len(l_tup))
    c_pad = c_tup + (0,) * (max_len - len(c_tup))
    return l_pad > c_pad


def is_portable_install() -> bool:
    """Return True if running as a standalone portable single-file HidiRay.exe (not Setup-installed)."""
    if not getattr(sys, "frozen", False):
        return False
    exe_dir = Path(sys.executable).resolve().parent
    if (exe_dir / "Uninstall.exe").is_file() or (exe_dir / "_internal").is_dir():
        return False
    return True


def _build_openers(proxy_http_port: int | None = None) -> list[urllib.request.OpenerDirector]:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    modes = ["local", "direct"] if proxy_http_port else ["system", "direct"]
    openers: list[urllib.request.OpenerDirector] = []
    for mode in modes:
        handlers: list[Any] = [urllib.request.HTTPSHandler(context=ctx)]
        if mode == "local" and proxy_http_port:
            handlers.append(
                urllib.request.ProxyHandler({
                    "http": f"http://127.0.0.1:{proxy_http_port}",
                    "https": f"http://127.0.0.1:{proxy_http_port}",
                })
            )
        elif mode == "direct":
            handlers.append(urllib.request.ProxyHandler({}))
        openers.append(urllib.request.build_opener(*handlers))
    return openers


def _open_url_with_fallback(url: str, proxy_http_port: int | None = None, timeout: int = 12) -> tuple[int, str]:
    last_err: Exception | None = None
    for opener in _build_openers(proxy_http_port):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": f"HidiRay/{__version__}",
                "Accept": "application/vnd.github+json, text/plain, */*",
            },
        )
        try:
            with opener.open(req, timeout=timeout) as resp:
                return resp.status, resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as he:
            if he.code == 404:
                return 404, ""
            last_err = he
        except Exception as exc:
            last_err = exc
    if last_err:
        raise last_err
    return 0, ""


def check_for_updates(proxy_http_port: int | None = None, current_version: str = __version__) -> dict[str, Any]:
    """Check GitHub Releases for a newer HidiRay release and pick the exact in-app binary asset."""
    portable = is_portable_install()
    result: dict[str, Any] = {
        "checked": True,
        "checked_at": int(time.time()),
        "current_version": current_version,
        "latest_version": current_version,
        "has_update": False,
        "is_portable": portable,
        "can_self_update": False,
        "release_url": RELEASES_PAGE_URL,
        "download_url": RELEASES_PAGE_URL,
        "setup_url": "",
        "portable_url": "",
        "asset_name": "",
        "asset_size": 0,
        "notes": "",
        "error": "",
    }
    try:
        status, body = _open_url_with_fallback(RELEASES_API_URL, proxy_http_port=proxy_http_port)
        if status == 200 and body:
            rel = json.loads(body)
            tag = str(rel.get("tag_name") or "").strip().lstrip("vV")
            if tag:
                result["latest_version"] = tag
                result["has_update"] = is_newer_version(tag, current_version)
                result["release_url"] = str(rel.get("html_url") or RELEASES_PAGE_URL)
                result["notes"] = str(rel.get("body") or "")[:400]
                assets = rel.get("assets") or []
                setup_asset: dict[str, Any] | None = None
                portable_asset: dict[str, Any] | None = None
                for a in assets:
                    nm = str(a.get("name") or "").lower()
                    if "setup" in nm and nm.endswith(".exe"):
                        setup_asset = a
                    elif nm.endswith(".exe") and "setup" not in nm:
                        portable_asset = a

                if setup_asset:
                    result["setup_url"] = str(setup_asset.get("browser_download_url") or "")
                if portable_asset:
                    result["portable_url"] = str(portable_asset.get("browser_download_url") or "")

                chosen = (portable_asset or setup_asset) if portable else (setup_asset or portable_asset)
                if chosen and chosen.get("browser_download_url"):
                    result["download_url"] = str(chosen["browser_download_url"])
                    result["asset_name"] = str(chosen.get("name") or "")
                    result["asset_size"] = int(chosen.get("size") or 0)
                    result["can_self_update"] = result["download_url"].lower().endswith(".exe")
                return result

        # Fallback: check latest __version__ in main branch
        st2, body2 = _open_url_with_fallback(RAW_VERSION_URL, proxy_http_port=proxy_http_port)
        if st2 == 200 and body2:
            m = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', body2)
            if m:
                latest = m.group(1).strip().lstrip("vV")
                result["latest_version"] = latest
                result["has_update"] = is_newer_version(latest, current_version)
                result["release_url"] = __github__
                result["download_url"] = RELEASES_PAGE_URL
                return result
    except Exception as exc:
        result["error"] = str(exc)
    return result


def download_update_in_app(
    download_url: str,
    version: str,
    is_portable: bool = False,
    expected_size: int = 0,
    proxy_http_port: int | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> Path:
    """Stream-download the Windows update binary directly inside HidiRay with live progress."""
    ensure_dirs()
    upd_dir = RUNTIME_DIR / "updates"
    upd_dir.mkdir(parents=True, exist_ok=True)
    safe_ver = re.sub(r"[^0-9A-Za-z._-]", "", str(version or "latest")) or "latest"
    fname = f"HidiRay-Portable-v{safe_ver}.exe" if is_portable else f"HidiRay-Setup-v{safe_ver}.exe"
    target = upd_dir / fname
    part = target.with_suffix(".exe.part")

    emit = on_progress or (lambda _: None)
    emit({
        "status": "downloading",
        "percent": 1,
        "downloaded_bytes": 0,
        "total_bytes": expected_size,
        "version": safe_ver,
        "file_path": "",
        "error": "",
    })

    last_err: Exception | None = None
    for opener in _build_openers(proxy_http_port):
        req = urllib.request.Request(
            download_url,
            headers={"User-Agent": f"HidiRay/{__version__}"},
        )
        try:
            with opener.open(req, timeout=45) as resp:
                total = int(resp.headers.get("Content-Length") or expected_size or 0)
                done = 0
                t_start = time.perf_counter()
                last_emit = 0.0
                with open(part, "wb") as f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        now = time.perf_counter()
                        if now - last_emit >= 0.18:
                            pct = min(99, int((done * 100) / total)) if total > 0 else 50
                            spd = int(done / max(0.1, now - t_start))
                            emit({
                                "status": "downloading",
                                "percent": pct,
                                "downloaded_bytes": done,
                                "total_bytes": total,
                                "speed_bps": spd,
                                "version": safe_ver,
                                "file_path": "",
                                "error": "",
                            })
                            last_emit = now

            if not part.is_file() or part.stat().st_size < 2_000_000:
                part.unlink(missing_ok=True)
                raise RuntimeError("Downloaded update file is incomplete or too small")
            with open(part, "rb") as vf:
                magic = vf.read(2)
            if magic != b"MZ":
                part.unlink(missing_ok=True)
                raise RuntimeError("Downloaded file is not a valid Windows executable")

            part.replace(target)
            final_sz = target.stat().st_size
            emit({
                "status": "ready",
                "percent": 100,
                "downloaded_bytes": final_sz,
                "total_bytes": final_sz,
                "speed_bps": 0,
                "version": safe_ver,
                "file_path": str(target),
                "error": "",
            })
            return target
        except Exception as exc:
            last_err = exc
            part.unlink(missing_ok=True)
            continue

    raise RuntimeError(f"Update download failed: {last_err}")


def launch_downloaded_update(file_path: Path, is_portable: bool = False) -> bool:
    """Spawn a detached Windows updater helper that applies the update silently and relaunches HidiRay."""
    if os.name != "nt" or not file_path.is_file():
        return False

    upd_dir = file_path.parent
    script_path = upd_dir / "apply_update.ps1"
    cur_pid = os.getpid()
    src_str = str(file_path.resolve()).replace("'", "''")

    if is_portable and getattr(sys, "frozen", False):
        dst_str = str(Path(sys.executable).resolve()).replace("'", "''")
        ps_code = (
            f"$pidToWait = {cur_pid}\n"
            f"for ($i=0; $i -lt 40; $i++) {{\n"
            f"  if (-not (Get-Process -Id $pidToWait -ErrorAction SilentlyContinue)) {{ break }}\n"
            f"  Start-Sleep -Milliseconds 200\n"
            f"}}\n"
            f"for ($j=0; $j -lt 15; $j++) {{\n"
            f"  try {{ Copy-Item -Force '{src_str}' '{dst_str}'; break }} catch {{ Start-Sleep -Milliseconds 350 }}\n"
            f"}}\n"
            f"Start-Process -FilePath '{dst_str}'\n"
        )
    else:
        fallback_exe = str((Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "HidiRay" / "HidiRay.exe")).replace("'", "''")
        ps_code = (
            f"$pidToWait = {cur_pid}\n"
            f"for ($i=0; $i -lt 30; $i++) {{\n"
            f"  if (-not (Get-Process -Id $pidToWait -ErrorAction SilentlyContinue)) {{ break }}\n"
            f"  Start-Sleep -Milliseconds 200\n"
            f"}}\n"
            f"Start-Process -FilePath '{src_str}' -ArgumentList '/S' -Wait\n"
            f"$dir = (Get-ItemProperty -Path 'HKCU:\\Software\\HidiRay' -Name InstallDir -ErrorAction SilentlyContinue).InstallDir\n"
            f"$exe = if ($dir) {{ Join-Path $dir 'HidiRay.exe' }} else {{ '{fallback_exe}' }}\n"
            f"if (Test-Path $exe) {{ Start-Process -FilePath $exe }}\n"
        )

    script_path.write_text(ps_code, encoding="utf-8")
    flags = (
        getattr(subprocess, "CREATE_NO_WINDOW", 0)
        | getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    )
    subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(script_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=flags,
    )
    return True
