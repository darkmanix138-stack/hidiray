"""Core & Geo-asset manager and GitHub release downloader for Xray-core & sing-box."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable

from backend.config_builder import scan_geodat_codes
from backend.paths import ASSETS_DIR, CORES_DIR, ensure_dirs

USER_AGENT = "HidiRay/1.0 (+https://github.com/hidiray)"

GITHUB_RELEASES = {
    "xray": "https://api.github.com/repos/XTLS/Xray-core/releases/latest",
    "sing-box": "https://api.github.com/repos/SagerNet/sing-box/releases/latest",
}

GEO_ASSETS_URLS = {
    "geoip.dat": [
        "https://github.com/chocolate4u/Iran-v2ray-rules/releases/latest/download/geoip.dat",
        "https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geoip.dat",
    ],
    "geosite.dat": [
        "https://github.com/chocolate4u/Iran-v2ray-rules/releases/latest/download/geosite.dat",
        "https://github.com/Loyalsoldier/v2ray-rules-dat/releases/latest/download/geosite.dat",
    ],
}


class CoreDownloader:
    """Manages locating, inspecting, and downloading Xray-core, sing-box, and geo assets."""

    def __init__(self, log_fn: Callable[[str, str], None] | None = None):
        ensure_dirs()
        self._log = log_fn or (lambda lvl, msg: None)
        self._lock = threading.Lock()
        self.download_state: dict[str, dict[str, Any]] = {
            "xray": {"downloading": False, "progress": 0, "message": "", "error": ""},
            "sing-box": {"downloading": False, "progress": 0, "message": "", "error": ""},
            "geo": {"downloading": False, "progress": 0, "message": "", "error": ""},
        }

    def get_core_path(self, core_name: str, custom_path: str = "") -> Path | None:
        """Resolve executable path for 'xray' or 'sing-box'."""
        if custom_path:
            p = Path(custom_path)
            if p.is_file():
                return p
        exe = "xray.exe" if core_name == "xray" else "sing-box.exe"
        local = CORES_DIR / exe
        if local.is_file():
            return local
        # Check PATH
        found = shutil.which(exe)
        if found:
            return Path(found)
        return None

    def probe_version(self, core_name: str, exe_path: Path | None) -> str:
        if not exe_path or not exe_path.is_file():
            return ""
        try:
            cmd = [str(exe_path), "version"]
            out = subprocess.check_output(
                cmd,
                stderr=subprocess.STDOUT,
                timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).decode("utf-8", errors="replace")
            first_line = next((ln.strip() for ln in out.splitlines() if ln.strip()), "")
            m = re.search(r"(\d+\.\d+\.\d+(?:[-.\w]+)?)", first_line)
            return m.group(1) if m else first_line[:40]
        except Exception:
            return "installed"

    def get_status(self, settings: dict[str, Any]) -> dict[str, Any]:
        xray_path = self.get_core_path("xray", str(settings.get("custom_xray_path") or ""))
        sb_path = self.get_core_path("sing-box", str(settings.get("custom_singbox_path") or ""))
        geoip_path = ASSETS_DIR / "geoip.dat"
        geosite_path = ASSETS_DIR / "geosite.dat"
        geoip_valid = scan_geodat_codes(geoip_path) is not None
        geosite_valid = scan_geodat_codes(geosite_path) is not None
        return {
            "xray": {
                "installed": bool(xray_path),
                "path": str(xray_path) if xray_path else "",
                "version": self.probe_version("xray", xray_path) if xray_path else "",
                "download": self.download_state["xray"],
            },
            "sing-box": {
                "installed": bool(sb_path),
                "path": str(sb_path) if sb_path else "",
                "version": self.probe_version("sing-box", sb_path) if sb_path else "",
                "download": self.download_state["sing-box"],
            },
            "geo": {
                "geoip": geoip_valid,
                "geosite": geosite_valid,
                "geoip_size": geoip_path.stat().st_size if geoip_valid else 0,
                "geosite_size": geosite_path.stat().st_size if geosite_valid else 0,
                "download": self.download_state["geo"],
            },
        }

    def _download_file(self, url: str, dest: Path, state_key: str, label: str = "") -> None:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                with open(tmp, "wb") as f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            pct = min(99, int(downloaded * 100 / total))
                            self.download_state[state_key]["progress"] = pct
                            self.download_state[state_key]["message"] = f"{label} ({pct}%)"
            if downloaded < 1024 or (total > 0 and downloaded < total):
                raise RuntimeError(f"Incomplete download ({downloaded}/{total} bytes)")
            tmp.replace(dest)
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
            raise

    def start_download_core(self, core_name: str, on_done: Callable[[], None] | None = None) -> bool:
        if core_name not in ("xray", "sing-box"):
            return False
        with self._lock:
            if self.download_state[core_name]["downloading"]:
                return False
            self.download_state[core_name] = {
                "downloading": True,
                "progress": 2,
                "message": "Fetching latest release info...",
                "error": "",
            }

        def _worker() -> None:
            try:
                self._log("INFO", f"Checking latest release for {core_name}...")
                req = urllib.request.Request(
                    GITHUB_RELEASES[core_name],
                    headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
                )
                with urllib.request.urlopen(req, timeout=25) as resp:
                    rel = json.loads(resp.read().decode("utf-8", errors="replace"))
                tag = rel.get("tag_name", "latest")
                assets = rel.get("assets", [])
                target_asset = None
                for a in assets:
                    name = str(a.get("name", "")).lower()
                    if core_name == "xray" and name == "xray-windows-64.zip":
                        target_asset = a
                        break
                    if core_name == "sing-box" and "windows-amd64.zip" in name and "legacy" not in name:
                        target_asset = a
                        break
                if not target_asset:
                    raise RuntimeError(f"Could not find Windows x64 archive in {core_name} release {tag}")

                zip_url = target_asset["browser_download_url"]
                zip_path = CORES_DIR / f"{core_name}-latest.zip"
                self._log("INFO", f"Downloading {core_name} {tag}: {zip_url}")
                self._download_file(zip_url, zip_path, core_name, f"{core_name} {tag}")

                self.download_state[core_name]["message"] = "Extracting..."
                with zipfile.ZipFile(zip_path, "r") as zf:
                    for member in zf.infolist():
                        fname = os.path.basename(member.filename).lower()
                        if core_name == "xray":
                            if fname == "xray.exe":
                                tmp_exe = CORES_DIR / "xray.exe.part"
                                with zf.open(member) as src, open(tmp_exe, "wb") as dst:
                                    shutil.copyfileobj(src, dst)
                                tmp_exe.replace(CORES_DIR / "xray.exe")
                            elif fname in ("geoip.dat", "geosite.dat"):
                                # Never overwrite an already-valid Iran geo file with upstream v2fly one
                                target_geo = ASSETS_DIR / fname
                                existing_codes = scan_geodat_codes(target_geo)
                                if existing_codes and "IR" in existing_codes:
                                    continue
                                tmp_geo = target_geo.with_suffix(".dat.part")
                                with zf.open(member) as src, open(tmp_geo, "wb") as dst:
                                    shutil.copyfileobj(src, dst)
                                if scan_geodat_codes(tmp_geo) is not None:
                                    tmp_geo.replace(target_geo)
                                else:
                                    tmp_geo.unlink(missing_ok=True)
                        elif core_name == "sing-box":
                            if fname == "sing-box.exe":
                                tmp_exe = CORES_DIR / "sing-box.exe.part"
                                with zf.open(member) as src, open(tmp_exe, "wb") as dst:
                                    shutil.copyfileobj(src, dst)
                                tmp_exe.replace(CORES_DIR / "sing-box.exe")
                try:
                    zip_path.unlink(missing_ok=True)
                except Exception:
                    pass

                self.download_state[core_name] = {
                    "downloading": False,
                    "progress": 100,
                    "message": f"Installed {tag}",
                    "error": "",
                }
                self._log("INFO", f"Successfully installed {core_name} {tag}")
            except Exception as exc:
                self.download_state[core_name] = {
                    "downloading": False,
                    "progress": 0,
                    "message": "",
                    "error": str(exc),
                }
                self._log("ERROR", f"Failed to download {core_name}: {exc}")
            finally:
                if on_done:
                    try:
                        on_done()
                    except Exception:
                        pass

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def start_download_geo(self, on_done: Callable[[], None] | None = None) -> bool:
        with self._lock:
            if self.download_state["geo"]["downloading"]:
                return False
            self.download_state["geo"] = {
                "downloading": True,
                "progress": 5,
                "message": "Downloading Iran & Global GeoIP/GeoSite...",
                "error": "",
            }

        def _worker() -> None:
            try:
                for fname, urls in GEO_ASSETS_URLS.items():
                    last_err = None
                    for url in urls:
                        try:
                            self._log("INFO", f"Downloading {fname} from {url}")
                            self._download_file(url, ASSETS_DIR / fname, "geo", fname)
                            last_err = None
                            break
                        except Exception as e:
                            last_err = e
                    if last_err:
                        raise last_err
                # Also mirror into CORES_DIR so xray finds them effortlessly
                for fname in ("geoip.dat", "geosite.dat"):
                    src = ASSETS_DIR / fname
                    if src.is_file():
                        shutil.copy2(src, CORES_DIR / fname)
                self.download_state["geo"] = {
                    "downloading": False,
                    "progress": 100,
                    "message": "Geo assets updated",
                    "error": "",
                }
                self._log("INFO", "GeoIP & GeoSite rules updated successfully.")
            except Exception as exc:
                self.download_state["geo"] = {
                    "downloading": False,
                    "progress": 0,
                    "message": "",
                    "error": str(exc),
                }
                self._log("ERROR", f"Failed to download geo assets: {exc}")
            finally:
                if on_done:
                    try:
                        on_done()
                    except Exception:
                        pass

        threading.Thread(target=_worker, daemon=True).start()
        return True
