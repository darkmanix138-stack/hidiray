"""Subscription fetcher and Hiddify/v2rayN/Marzban/3x-ui metadata parser."""
from __future__ import annotations

import gzip
import re
import ssl
import urllib.request
import zlib
from typing import Any
from urllib.parse import unquote

from backend.parsers import parse_content, safe_b64decode_str


def parse_userinfo_header(header_val: str) -> dict[str, int]:
    """Parse Subscription-Userinfo header: upload=..; download=..; total=..; expire=.."""
    out = {"upload": 0, "download": 0, "total": 0, "expire": 0}
    if not header_val:
        return out
    for part in header_val.split(";"):
        part = part.strip()
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip().lower()
        if k in out:
            try:
                out[k] = int(float(v.strip()))
            except ValueError:
                pass
    return out


def parse_profile_title(headers: dict[str, str], fallback_url: str) -> str:
    """Decode profile-title header (supports 'base64:...' or URL-encoded or plain UTF-8)."""
    raw = headers.get("profile-title") or headers.get("x-profile-title") or ""
    if raw:
        raw = raw.strip()
        if raw.lower().startswith("base64:"):
            try:
                return safe_b64decode_str(raw[7:]).strip()
            except Exception:
                pass
        return unquote(raw).strip()

    cd = headers.get("content-disposition") or ""
    m = re.search(r"filename\*=UTF-8''([^;\s]+)", cd, re.IGNORECASE)
    if m:
        return unquote(m.group(1)).strip()
    m = re.search(r'filename="?([^";]+)"?', cd, re.IGNORECASE)
    if m:
        return unquote(m.group(1)).strip()

    m = re.search(r"https?://([^/]+)", fallback_url)
    return m.group(1) if m else "Subscription"


def _extract_body_comments(body: str) -> dict[str, str]:
    """Extract Hiddify/Marzban/3x-ui inline comment headers (#profile-title: ..., #subscription-userinfo: ...)."""
    meta: dict[str, str] = {}
    for line in body.splitlines()[:25]:
        s = line.strip()
        if not s.startswith("#"):
            continue
        inner = s.lstrip("#").strip()
        if ":" in inner:
            k, v = inner.split(":", 1)
            k_low = k.strip().lower()
            if k_low in (
                "profile-title",
                "subscription-userinfo",
                "profile-update-interval",
                "support-url",
                "profile-web-page-url",
            ):
                meta[k_low] = v.strip()
    return meta


def _decompress_bytes(raw: bytes, encoding: str) -> bytes:
    enc = (encoding or "").lower().strip()
    try:
        if "gzip" in enc or raw[:2] == b"\x1f\x8b":
            return gzip.decompress(raw)
        if "deflate" in enc:
            try:
                return zlib.decompress(raw)
            except zlib.error:
                return zlib.decompress(raw, -zlib.MAX_WBITS)
    except Exception:
        pass
    return raw


def fetch_subscription(
    url: str,
    user_agent: str = "HiddifyNext/2.5.7",
    proxy_http_port: int | None = None,
    timeout: int = 25,
) -> dict[str, Any]:
    """Fetch a subscription URL with gzip support, proxy fallback, and full metadata parsing."""
    clean_url = url.strip()
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    def _do_request(mode: str, ua: str) -> tuple[dict[str, str], str]:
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
        # mode == "system" uses default urllib ProxyHandler (honors active Windows proxy if any!)

        opener = urllib.request.build_opener(*handlers)
        req = urllib.request.Request(
            clean_url,
            headers={
                "User-Agent": ua,
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate",
            },
        )
        with opener.open(req, timeout=timeout) as resp:
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read()
            raw = _decompress_bytes(raw, resp_headers.get("content-encoding", ""))
            body = raw.decode("utf-8", errors="replace")
            return resp_headers, body

    modes: list[str] = []
    if proxy_http_port:
        modes.append("local")
    modes.extend(["system", "direct"])

    ua_list = [user_agent or "HiddifyNext/2.5.7"]
    for fallback_ua in (
        "v2rayN/6.60",
        "HiddifyNext/2.5.7",
        "v2rayNG/1.9.30",
        "clash-verge/v2.0.0",
        "sing-box/1.11.0",
        "Happ/2.0",
        "Mozilla/5.0",
    ):
        if fallback_ua not in ua_list:
            ua_list.append(fallback_ua)

    last_err: Exception | None = None
    resp_headers: dict[str, str] = {}
    body = ""
    configs: list[dict[str, Any]] = []

    for mode in modes:
        try:
            resp_headers, body = _do_request(mode, ua_list[0])
            configs = parse_content(body)
            # Some panels require a specific User-Agent to return URI list instead of HTML panel page
            if not configs and len(ua_list) > 1:
                for alt_ua in ua_list[1:]:
                    try:
                        h2, b2 = _do_request(mode, alt_ua)
                        c2 = parse_content(b2)
                        if c2:
                            resp_headers, body, configs = h2, b2, c2
                            break
                    except Exception:
                        pass
            last_err = None
            break
        except Exception as exc:
            last_err = exc

    if last_err is not None:
        raise RuntimeError(f"Failed to fetch subscription: {last_err}")

    # Merge inline # comment metadata (Hiddify/Marzban panels often put metadata in body comments)
    body_meta = _extract_body_comments(body)
    merged_headers = dict(body_meta)
    merged_headers.update(resp_headers)  # HTTP headers take precedence if present

    userinfo = parse_userinfo_header(merged_headers.get("subscription-userinfo", ""))
    title = parse_profile_title(merged_headers, clean_url)
    update_interval = 0
    if merged_headers.get("profile-update-interval"):
        try:
            update_interval = int(float(merged_headers["profile-update-interval"]))
        except ValueError:
            update_interval = 0

    return {
        "title": title,
        "upload": userinfo["upload"],
        "download": userinfo["download"],
        "total": userinfo["total"],
        "expire": userinfo["expire"],
        "update_interval": update_interval,
        "support_url": merged_headers.get("support-url", ""),
        "web_page_url": merged_headers.get("profile-web-page-url", ""),
        "configs": configs,
        "raw_length": len(body),
    }
