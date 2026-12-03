"""GitHub Release & Version Update Checker for HidiRay."""
from __future__ import annotations

import json
import re
import ssl
import time
import urllib.error
import urllib.request
from typing import Any

from backend import __github__, __version__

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


def _open_url_with_fallback(url: str, proxy_http_port: int | None = None, timeout: int = 12) -> tuple[int, str]:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    modes = (["local", "direct"] if proxy_http_port else ["system", "direct"])
    last_err: Exception | None = None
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
        opener = urllib.request.build_opener(*handlers)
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
    """Check GitHub Releases (and fallback main branch version) for a newer HidiRay release."""
    result: dict[str, Any] = {
        "checked": True,
        "checked_at": int(time.time()),
        "current_version": current_version,
        "latest_version": current_version,
        "has_update": False,
        "release_url": RELEASES_PAGE_URL,
        "download_url": RELEASES_PAGE_URL,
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
                # Prefer HidiRay-Setup.exe asset, then HidiRay.exe, else release page
                assets = rel.get("assets") or []
                dl = result["release_url"]
                for a in assets:
                    nm = str(a.get("name") or "").lower()
                    if "setup" in nm and nm.endswith(".exe"):
                        dl = str(a.get("browser_download_url") or dl)
                        break
                else:
                    for a in assets:
                        nm = str(a.get("name") or "").lower()
                        if nm.endswith(".exe"):
                            dl = str(a.get("browser_download_url") or dl)
                            break
                result["download_url"] = dl
                return result

        # Fallback: no published Release yet (404) -> check latest __version__ in main branch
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
