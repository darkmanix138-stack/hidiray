"""Universal proxy config parser & share-URI serializer.

Supports:
- URIs: vless://, vmess://, trojan://, ss://, hy2://, hysteria2://, tuic://,
        wireguard://, wg://, socks://, socks5://
- Bulk formats: Base64 subscription text, plain multi-line URIs,
                Clash/Mihomo YAML, Xray JSON, sing-box JSON.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlparse

def _load_yaml_safe(text: str) -> Any:
    """Lazy-import PyYAML only when Clash/Mihomo YAML is encountered (faster startup, lower RAM)."""
    try:
        import yaml as _yaml
        return _yaml.safe_load(text)
    except Exception:
        return None

SUPPORTED_SCHEMES = (
    "vless://",
    "vmess://",
    "v2ray://",
    "trojan://",
    "ss://",
    "hy2://",
    "hysteria2://",
    "hysteria://",
    "tuic://",
    "anytls://",
    "wireguard://",
    "wg://",
    "warp://",
    "socks://",
    "socks5://",
    "socks4://",
)

FLAG_PATTERN = re.compile(r"([\U0001F1E6-\U0001F1FF]{2})")


def safe_b64decode(data: str) -> bytes:
    """Decode standard or URL-safe base64 tolerating missing padding and whitespace."""
    cleaned = re.sub(r"\s+", "", data.strip())
    # Handle URL-safe characters
    cleaned = cleaned.replace("-", "+").replace("_", "/")
    padding = (-len(cleaned)) % 4
    if padding:
        cleaned += "=" * padding
    return base64.b64decode(cleaned)


def safe_b64decode_str(data: str) -> str:
    return safe_b64decode(data).decode("utf-8", errors="replace")


def _first(qs: dict[str, list[str]], *keys: str, default: str = "") -> str:
    for k in keys:
        if k in qs and qs[k]:
            val = qs[k][0]
            if val != "":
                return val
    return default


def _to_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "yes", "on")
    return False


def _to_int(val: Any, default: int = 0) -> int:
    try:
        return int(str(val).strip())
    except Exception:
        return default


def extract_flag(remark: str) -> str:
    m = FLAG_PATTERN.search(remark or "")
    return m.group(1) if m else ""


COUNTRY_KEYWORD_MAP: list[tuple[str, tuple[str, ...]]] = [
    ("DE", ("germany", "frankfurt", "berlin", "munich", "nuremberg", "falkenstein", "آلمان", "المان", "فرانکفورت")),
    ("NL", ("netherlands", "amsterdam", "holland", "هلند", "آمستردام")),
    ("US", ("united states", "usa", "america", "new york", "dallas", "miami", "los angeles", "chicago", "seattle", "silicon", "آمریکا", "امریکا")),
    ("GB", ("united kingdom", "london", "britain", "england", "انگلیس", "لندن")),
    ("FR", ("france", "paris", "marseille", "فرانسه", "پاریس")),
    ("FI", ("finland", "helsinki", "فنلاند", "هلسینکی")),
    ("SE", ("sweden", "stockholm", "سوئد")),
    ("CH", ("switzerland", "zurich", "geneva", "سوئیس", "سوییس")),
    ("TR", ("turkey", "turkiye", "istanbul", "ankara", "ترکیه", "استانبول")),
    ("AE", ("uae", "dubai", "emirates", "امارات", "دبی")),
    ("SG", ("singapore", "سنگاپور")),
    ("JP", ("japan", "tokyo", "osaka", "ژاپن", "توکیو")),
    ("CA", ("canada", "toronto", "montreal", "کانادا")),
    ("AU", ("australia", "sydney", "استرالیا")),
    ("PL", ("poland", "warsaw", "لهستان")),
    ("IT", ("italy", "milan", "rome", "ایتالیا")),
    ("ES", ("spain", "madrid", "اسپانیا")),
    ("AT", ("austria", "vienna", "اتریش")),
    ("BE", ("belgium", "brussels", "بلژیک")),
    ("CZ", ("czech", "prague", "چک")),
    ("RO", ("romania", "bucharest", "رومانی")),
    ("BG", ("bulgaria", "sofia", "بلغارستان")),
    ("UA", ("ukraine", "kyiv", "اوکراین")),
    ("RU", ("russia", "moscow", "روسیه")),
    ("IN", ("india", "mumbai", "هند")),
    ("KR", ("korea", "seoul", "کره")),
    ("HK", ("hong kong", "هنگ کنگ")),
    ("TW", ("taiwan", "تایوان")),
    ("BR", ("brazil", "برزیل")),
    ("IR", ("iran", "tehran", "ایران", "تهران")),
    ("IE", ("ireland", "dublin", "ایرلند")),
    ("NO", ("norway", "oslo", "نروژ")),
    ("DK", ("denmark", "copenhagen", "دانمارک")),
    ("LU", ("luxembourg", "لوکزامبورگ")),
    ("HU", ("hungary", "budapest", "مجارستان")),
    ("GR", ("greece", "athens", "یونان")),
    ("PT", ("portugal", "lisbon", "پرتغال")),
    ("MD", ("moldova", "مولداوی")),
    ("EE", ("estonia", "استونی")),
    ("LV", ("latvia", "لتونی")),
    ("LT", ("lithuania", "لیتوانی")),
    ("KZ", ("kazakhstan", "قزاقستان")),
    ("AM", ("armenia", "ارمنستان")),
    ("AZ", ("azerbaijan", "آذربایجان")),
    ("GE", ("georgia", "گرجستان")),
]


def guess_country_code(remark: str) -> str:
    """Extract ISO-2 country code from regional-indicator emoji flag or server remark keywords."""
    flag = extract_flag(remark)
    if flag and len(flag) == 2:
        c1 = ord(flag[0]) - 0x1F1E6 + ord("A")
        c2 = ord(flag[1]) - 0x1F1E6 + ord("A")
        if 65 <= c1 <= 90 and 65 <= c2 <= 90:
            return chr(c1) + chr(c2)
    low = (remark or "").lower()
    for code, kws in COUNTRY_KEYWORD_MAP:
        if any(kw in low for kw in kws):
            return code
    # Check standalone 2-letter code like "[DE]" or "DE-" or "-NL"
    m = re.search(r"(?:^|[\s\[\(\-_|:])([A-Z]{2})(?:$|[\s\]\)\-_|:0-9])", remark or "")
    if m:
        cand = m.group(1)
        valid_codes = {c for c, _ in COUNTRY_KEYWORD_MAP}
        if cand in valid_codes:
            return cand
    return ""


def compute_fingerprint(cfg: dict[str, Any]) -> str:
    """Compute a normalized dedup fingerprint for a parsed config."""
    key_parts = [
        str(cfg.get("protocol", "")).lower(),
        str(cfg.get("address", "")).lower().strip(),
        str(cfg.get("port", "")),
        str(cfg.get("uuid", "") or cfg.get("password", "")),
        str(cfg.get("method", "")).lower(),
        str(cfg.get("network", "tcp")).lower(),
        str(cfg.get("security", "none")).lower(),
        str(cfg.get("sni", "")).lower(),
        str(cfg.get("host", "")).lower(),
        str(cfg.get("path", "")),
        str(cfg.get("pbk", "")),
        str(cfg.get("service_name", "")),
    ]
    return hashlib.sha1("|".join(key_parts).encode("utf-8")).hexdigest()[:16]


def _normalize_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Ensure every parsed config dict has a complete, consistent schema."""
    extra = cfg.get("extra") if isinstance(cfg.get("extra"), dict) else {}
    normalized: dict[str, Any] = {
        "name": (cfg.get("name") or f"{cfg.get('protocol', 'node').upper()} {cfg.get('address', '')}").strip(),
        "protocol": str(cfg.get("protocol", "")).lower().strip(),
        "address": str(cfg.get("address", "")).strip(),
        "port": _to_int(cfg.get("port"), 443),
        "uuid": str(cfg.get("uuid", "") or "").strip(),
        "password": str(cfg.get("password", "") or "").strip(),
        "method": str(cfg.get("method", "") or "").strip(),
        "encryption": str(cfg.get("encryption", "") or "").strip(),
        "flow": str(cfg.get("flow", "") or "").strip(),
        "alter_id": _to_int(cfg.get("alter_id"), 0),
        "network": str(cfg.get("network", "tcp") or "tcp").lower().strip(),
        "header_type": str(cfg.get("header_type", "") or "").strip(),
        "host": str(cfg.get("host", "") or "").strip(),
        "path": str(cfg.get("path", "") or "").strip(),
        "service_name": str(cfg.get("service_name", "") or "").strip(),
        "grpc_mode": str(cfg.get("grpc_mode", "gun") or "gun").strip(),
        "security": str(cfg.get("security", "none") or "none").lower().strip(),
        "sni": str(cfg.get("sni", "") or "").strip(),
        "fingerprint": str(cfg.get("fingerprint", "") or "").strip(),
        "alpn": str(cfg.get("alpn", "") or "").strip(),
        "allow_insecure": _to_bool(cfg.get("allow_insecure", False)),
        "pbk": str(cfg.get("pbk", "") or "").strip(),
        "sid": str(cfg.get("sid", "") or "").strip(),
        "spx": str(cfg.get("spx", "") or "").strip(),
        "extra": extra,
        "raw_uri": str(cfg.get("raw_uri", "") or "").strip(),
        "raw_outbound": cfg.get("raw_outbound"),
    }
    if not normalized["raw_uri"] and normalized["protocol"]:
        try:
            normalized["raw_uri"] = config_to_uri(normalized)
        except Exception:
            pass
    normalized["flag"] = extract_flag(normalized["name"])
    normalized["country_code"] = str(cfg.get("country_code") or "").upper() or guess_country_code(normalized["name"])
    normalized["resolved_ip"] = str(cfg.get("resolved_ip") or "")
    normalized["dedup_key"] = compute_fingerprint(normalized)
    return normalized


# ---------------------------------------------------------------------------
# Individual URI parsers
# ---------------------------------------------------------------------------

def parse_vless(uri: str) -> dict[str, Any]:
    parsed = urlparse(uri)
    if not parsed.hostname:
        raise ValueError("VLESS URI missing hostname")
    qs = parse_qs(parsed.query, keep_blank_values=True)
    name = unquote(parsed.fragment) if parsed.fragment else f"VLESS {parsed.hostname}"
    network = _first(qs, "type", "net", default="tcp").lower()
    security = _first(qs, "security", "tls", default="none").lower()
    if security in ("1", "true"):
        security = "tls"
    extra: dict[str, Any] = {}
    if _first(qs, "xhttpMode", "mode") and network in ("xhttp", "splithttp"):
        extra["xhttp_mode"] = _first(qs, "xhttpMode", "mode")
    if _first(qs, "extra"):
        extra["xhttp_extra"] = _first(qs, "extra")
    if _first(qs, "packetEncoding"):
        extra["packet_encoding"] = _first(qs, "packetEncoding")
    return _normalize_config({
        "name": name,
        "protocol": "vless",
        "address": parsed.hostname,
        "port": parsed.port or 443,
        "uuid": unquote(parsed.username or ""),
        "encryption": _first(qs, "encryption", default="none"),
        "flow": _first(qs, "flow"),
        "network": network,
        "header_type": _first(qs, "headerType", "header_type"),
        "host": unquote(_first(qs, "host")),
        "path": unquote(_first(qs, "path")),
        "service_name": unquote(_first(qs, "serviceName", "service_name")),
        "grpc_mode": _first(qs, "mode", default="gun") if network == "grpc" else "gun",
        "security": security,
        "sni": _first(qs, "sni", "peer"),
        "fingerprint": _first(qs, "fp", "fingerprint"),
        "alpn": unquote(_first(qs, "alpn")),
        "allow_insecure": _to_bool(_first(qs, "allowInsecure", "insecure")),
        "pbk": _first(qs, "pbk", "publicKey"),
        "sid": _first(qs, "sid", "shortId"),
        "spx": unquote(_first(qs, "spx", "spiderX")),
        "extra": extra,
        "raw_uri": uri,
    })


def parse_vmess(uri: str) -> dict[str, Any]:
    body = uri[len("vmess://"):].strip()
    # Try standard v2rayN base64 JSON first
    try:
        decoded = safe_b64decode_str(body.split("#", 1)[0])
        obj = json.loads(decoded)
        if isinstance(obj, dict) and obj.get("add"):
            tls_val = str(obj.get("tls", "")).lower()
            security = "tls" if tls_val in ("tls", "1", "true") else (tls_val if tls_val in ("reality",) else "none")
            network = str(obj.get("net", "tcp") or "tcp").lower()
            path = str(obj.get("path", "") or "")
            service_name = path if network == "grpc" else ""
            return _normalize_config({
                "name": str(obj.get("ps") or f"VMess {obj.get('add')}"),
                "protocol": "vmess",
                "address": str(obj.get("add", "")),
                "port": _to_int(obj.get("port"), 443),
                "uuid": str(obj.get("id", "")),
                "alter_id": _to_int(obj.get("aid"), 0),
                "encryption": str(obj.get("scy") or "auto"),
                "network": network,
                "header_type": str(obj.get("type", "") or ""),
                "host": str(obj.get("host", "") or ""),
                "path": path if network != "grpc" else "",
                "service_name": service_name,
                "security": security,
                "sni": str(obj.get("sni") or obj.get("host") or ""),
                "fingerprint": str(obj.get("fp", "") or ""),
                "alpn": str(obj.get("alpn", "") or ""),
                "allow_insecure": _to_bool(obj.get("allowInsecure") or obj.get("insecure")),
                "raw_uri": uri,
            })
    except Exception:
        pass

    # Fallback: URL-style vmess://uuid@host:port?params#name
    parsed = urlparse(uri)
    if parsed.hostname:
        qs = parse_qs(parsed.query, keep_blank_values=True)
        return _normalize_config({
            "name": unquote(parsed.fragment) if parsed.fragment else f"VMess {parsed.hostname}",
            "protocol": "vmess",
            "address": parsed.hostname,
            "port": parsed.port or 443,
            "uuid": unquote(parsed.username or ""),
            "encryption": _first(qs, "encryption", "scy", default="auto"),
            "network": _first(qs, "type", "net", default="tcp"),
            "host": unquote(_first(qs, "host")),
            "path": unquote(_first(qs, "path")),
            "security": _first(qs, "security", "tls", default="none"),
            "sni": _first(qs, "sni"),
            "fingerprint": _first(qs, "fp"),
            "alpn": unquote(_first(qs, "alpn")),
            "allow_insecure": _to_bool(_first(qs, "allowInsecure", "insecure")),
            "raw_uri": uri,
        })
    raise ValueError("Invalid VMess URI")


def parse_trojan(uri: str) -> dict[str, Any]:
    parsed = urlparse(uri)
    if not parsed.hostname:
        raise ValueError("Trojan URI missing hostname")
    qs = parse_qs(parsed.query, keep_blank_values=True)
    name = unquote(parsed.fragment) if parsed.fragment else f"Trojan {parsed.hostname}"
    network = _first(qs, "type", "net", default="tcp").lower()
    security = _first(qs, "security", default="tls").lower()
    return _normalize_config({
        "name": name,
        "protocol": "trojan",
        "address": parsed.hostname,
        "port": parsed.port or 443,
        "password": unquote(parsed.username or ""),
        "network": network,
        "header_type": _first(qs, "headerType"),
        "host": unquote(_first(qs, "host")),
        "path": unquote(_first(qs, "path")),
        "service_name": unquote(_first(qs, "serviceName")),
        "grpc_mode": _first(qs, "mode", default="gun") if network == "grpc" else "gun",
        "security": security,
        "sni": _first(qs, "sni", "peer", default=parsed.hostname),
        "fingerprint": _first(qs, "fp", "fingerprint"),
        "alpn": unquote(_first(qs, "alpn")),
        "allow_insecure": _to_bool(_first(qs, "allowInsecure", "insecure")),
        "pbk": _first(qs, "pbk"),
        "sid": _first(qs, "sid"),
        "spx": unquote(_first(qs, "spx")),
        "raw_uri": uri,
    })


def parse_shadowsocks(uri: str) -> dict[str, Any]:
    raw = uri[len("ss://"):].strip()
    fragment = ""
    if "#" in raw:
        raw, fragment = raw.split("#", 1)
        fragment = unquote(fragment)
    query_str = ""
    if "?" in raw:
        raw, query_str = raw.split("?", 1)
    qs = parse_qs(query_str, keep_blank_values=True)

    method = ""
    password = ""
    host = ""
    port = 8388

    if "@" in raw:
        userinfo, hostport = raw.rsplit("@", 1)
        userinfo = unquote(userinfo)
        if ":" in userinfo:
            method, password = userinfo.split(":", 1)
        else:
            decoded_ui = safe_b64decode_str(userinfo)
            if ":" in decoded_ui:
                method, password = decoded_ui.split(":", 1)
        hostport = hostport.rstrip("/")
        if hostport.startswith("["):
            # IPv6 [::1]:port
            h, p = hostport.rsplit("]:", 1)
            host = h.lstrip("[")
            port = _to_int(p, 8388)
        elif ":" in hostport:
            host, p = hostport.rsplit(":", 1)
            port = _to_int(p, 8388)
        else:
            host = hostport
    else:
        decoded = safe_b64decode_str(raw.rstrip("/"))
        if "@" not in decoded:
            raise ValueError("Invalid Shadowsocks URI")
        userinfo, hostport = decoded.rsplit("@", 1)
        if ":" not in userinfo:
            raise ValueError("Invalid Shadowsocks credentials")
        method, password = userinfo.split(":", 1)
        if hostport.startswith("["):
            h, p = hostport.rsplit("]:", 1)
            host = h.lstrip("[")
            port = _to_int(p, 8388)
        else:
            host, p = hostport.rsplit(":", 1)
            port = _to_int(p, 8388)

    if not host:
        raise ValueError("Shadowsocks URI missing host")

    extra: dict[str, Any] = {}
    plugin = unquote(_first(qs, "plugin"))
    if plugin:
        extra["plugin"] = plugin

    return _normalize_config({
        "name": fragment or f"SS {host}",
        "protocol": "shadowsocks",
        "address": host,
        "port": port,
        "method": method.strip(),
        "password": password,
        "network": "tcp",
        "security": "none",
        "extra": extra,
        "raw_uri": uri,
    })


def parse_hysteria2(uri: str) -> dict[str, Any]:
    normalized_uri = uri
    if uri.lower().startswith("hy2://"):
        normalized_uri = "hysteria2://" + uri[6:]
    parsed = urlparse(normalized_uri)
    if not parsed.hostname:
        raise ValueError("Hysteria2 URI missing hostname")
    qs = parse_qs(parsed.query, keep_blank_values=True)
    name = unquote(parsed.fragment) if parsed.fragment else f"Hysteria2 {parsed.hostname}"
    password = unquote(parsed.username or "")
    if parsed.password:
        password = f"{password}:{unquote(parsed.password)}"
    extra: dict[str, Any] = {}
    if _first(qs, "obfs"):
        extra["obfs"] = _first(qs, "obfs")
    if _first(qs, "obfs-password"):
        extra["obfs_password"] = unquote(_first(qs, "obfs-password"))
    if _first(qs, "mport"):
        extra["mport"] = _first(qs, "mport")
    if _first(qs, "pinSHA256"):
        extra["pin_sha256"] = _first(qs, "pinSHA256")
    if _first(qs, "upmbps"):
        extra["up_mbps"] = _to_int(_first(qs, "upmbps"), 0)
    if _first(qs, "downmbps"):
        extra["down_mbps"] = _to_int(_first(qs, "downmbps"), 0)
    return _normalize_config({
        "name": name,
        "protocol": "hysteria2",
        "address": parsed.hostname,
        "port": parsed.port or 443,
        "password": password,
        "network": "udp",
        "security": "tls",
        "sni": _first(qs, "sni", "peer", default=parsed.hostname),
        "alpn": unquote(_first(qs, "alpn")),
        "allow_insecure": _to_bool(_first(qs, "insecure", "allowInsecure")),
        "extra": extra,
        "raw_uri": uri,
    })


def parse_tuic(uri: str) -> dict[str, Any]:
    parsed = urlparse(uri)
    if not parsed.hostname:
        raise ValueError("TUIC URI missing hostname")
    qs = parse_qs(parsed.query, keep_blank_values=True)
    name = unquote(parsed.fragment) if parsed.fragment else f"TUIC {parsed.hostname}"
    extra: dict[str, Any] = {
        "congestion_control": _first(qs, "congestion_control", default="bbr"),
        "udp_relay_mode": _first(qs, "udp_relay_mode", default="native"),
    }
    if _first(qs, "zero_rtt_handshake"):
        extra["zero_rtt"] = _to_bool(_first(qs, "zero_rtt_handshake"))
    if _first(qs, "disable_sni"):
        extra["disable_sni"] = _to_bool(_first(qs, "disable_sni"))
    return _normalize_config({
        "name": name,
        "protocol": "tuic",
        "address": parsed.hostname,
        "port": parsed.port or 443,
        "uuid": unquote(parsed.username or ""),
        "password": unquote(parsed.password or ""),
        "network": "udp",
        "security": "tls",
        "sni": _first(qs, "sni", default=parsed.hostname),
        "alpn": unquote(_first(qs, "alpn", default="h3")),
        "allow_insecure": _to_bool(_first(qs, "allow_insecure", "insecure", "allowInsecure")),
        "extra": extra,
        "raw_uri": uri,
    })


def parse_wireguard(uri: str) -> dict[str, Any]:
    norm = "wireguard://" + uri.split("://", 1)[1]
    parsed = urlparse(norm)
    if not parsed.hostname:
        raise ValueError("WireGuard URI missing hostname")
    qs = parse_qs(parsed.query, keep_blank_values=True)
    name = unquote(parsed.fragment) if parsed.fragment else f"WireGuard {parsed.hostname}"
    reserved_raw = _first(qs, "reserved")
    reserved = [int(x) for x in reserved_raw.split(",") if x.strip().isdigit()] if reserved_raw else []
    extra = {
        "private_key": unquote(parsed.username or ""),
        "public_key": unquote(_first(qs, "publickey", "public_key", "peerPublicKey")),
        "preshared_key": unquote(_first(qs, "presharedkey", "psk")),
        "local_address": unquote(_first(qs, "address", default="172.16.0.2/32")),
        "mtu": _to_int(_first(qs, "mtu"), 1280),
        "reserved": reserved,
    }
    return _normalize_config({
        "name": name,
        "protocol": "wireguard",
        "address": parsed.hostname,
        "port": parsed.port or 51820,
        "password": extra["private_key"],
        "network": "udp",
        "security": "none",
        "extra": extra,
        "raw_uri": uri,
    })


def parse_socks(uri: str) -> dict[str, Any]:
    parsed = urlparse(uri)
    if not parsed.hostname:
        raise ValueError("SOCKS URI missing hostname")
    name = unquote(parsed.fragment) if parsed.fragment else f"SOCKS {parsed.hostname}"
    username = unquote(parsed.username or "")
    password = unquote(parsed.password or "")
    # Some clients base64-encode user:pass in username
    if username and not password:
        try:
            dec = safe_b64decode_str(username)
            if ":" in dec and all(32 <= ord(c) < 127 for c in dec):
                username, password = dec.split(":", 1)
        except Exception:
            pass
    return _normalize_config({
        "name": name,
        "protocol": "socks",
        "address": parsed.hostname,
        "port": parsed.port or 1080,
        "uuid": username,
        "password": password,
        "network": "tcp",
        "security": "none",
        "raw_uri": uri,
    })


def parse_anytls(uri: str) -> dict[str, Any]:
    parsed = urlparse(uri)
    if not parsed.hostname:
        raise ValueError("AnyTLS URI missing hostname")
    qs = parse_qs(parsed.query, keep_blank_values=True)
    name = unquote(parsed.fragment) if parsed.fragment else f"AnyTLS {parsed.hostname}"
    return _normalize_config({
        "name": name,
        "protocol": "anytls",
        "address": parsed.hostname,
        "port": parsed.port or 443,
        "password": unquote(parsed.username or ""),
        "network": "tcp",
        "security": "tls",
        "sni": _first(qs, "sni", "peer", default=parsed.hostname),
        "fingerprint": _first(qs, "fp", "fingerprint"),
        "alpn": unquote(_first(qs, "alpn")),
        "allow_insecure": _to_bool(_first(qs, "insecure", "allowInsecure")),
        "raw_uri": uri,
    })


def parse_uri(uri: str) -> dict[str, Any] | None:
    """Parse a single proxy URI into normalized config dict, or None if invalid."""
    line = uri.strip()
    if not line or "://" not in line:
        return None
    low = line.lower()
    try:
        if low.startswith("vless://"):
            return parse_vless(line)
        if low.startswith("vmess://") or low.startswith("v2ray://"):
            return parse_vmess("vmess://" + line.split("://", 1)[1])
        if low.startswith("trojan://"):
            return parse_trojan(line)
        if low.startswith("ss://"):
            return parse_shadowsocks(line)
        if low.startswith(("hy2://", "hysteria2://", "hysteria://")):
            return parse_hysteria2("hysteria2://" + line.split("://", 1)[1])
        if low.startswith("tuic://"):
            return parse_tuic(line)
        if low.startswith("anytls://"):
            return parse_anytls(line)
        if low.startswith(("wireguard://", "wg://", "warp://")):
            return parse_wireguard(line)
        if low.startswith(("socks://", "socks5://", "socks4://")):
            return parse_socks(line)
    except Exception:
        return None
    return None


# ---------------------------------------------------------------------------
# Share-URI Serializer (Config -> Standard URI)
# ---------------------------------------------------------------------------

def config_to_uri(cfg: dict[str, Any]) -> str:
    """Convert a normalized config dict back to a standard share URI."""
    proto = str(cfg.get("protocol", "")).lower()
    host = cfg.get("address", "")
    port = int(cfg.get("port") or 443)
    host_fmt = f"[{host}]" if ":" in host and not host.startswith("[") else host
    name = quote(str(cfg.get("name") or f"{proto}-{host}"), safe="")
    extra = cfg.get("extra") if isinstance(cfg.get("extra"), dict) else {}

    def _q(params: dict[str, Any]) -> str:
        parts = []
        for k, v in params.items():
            if v is not None and v != "" and v is not False:
                if v is True:
                    v = "1"
                parts.append(f"{k}={quote(str(v), safe='')}")
        return "&".join(parts)

    if proto == "vless":
        params = {
            "encryption": cfg.get("encryption") or "none",
            "flow": cfg.get("flow"),
            "security": cfg.get("security") or "none",
            "sni": cfg.get("sni"),
            "fp": cfg.get("fingerprint"),
            "alpn": cfg.get("alpn"),
            "pbk": cfg.get("pbk"),
            "sid": cfg.get("sid"),
            "spx": cfg.get("spx"),
            "type": cfg.get("network") or "tcp",
            "headerType": cfg.get("header_type"),
            "host": cfg.get("host"),
            "path": cfg.get("path"),
            "serviceName": cfg.get("service_name"),
            "mode": cfg.get("grpc_mode") if cfg.get("network") == "grpc" else extra.get("xhttp_mode"),
            "allowInsecure": "1" if cfg.get("allow_insecure") else "",
        }
        return f"vless://{quote(str(cfg.get('uuid', '')), safe='')}@{host_fmt}:{port}?{_q(params)}#{name}"

    if proto == "vmess":
        net = cfg.get("network") or "tcp"
        payload = {
            "v": "2",
            "ps": cfg.get("name") or f"VMess {host}",
            "add": host,
            "port": str(port),
            "id": cfg.get("uuid") or "",
            "aid": str(cfg.get("alter_id") or 0),
            "scy": cfg.get("encryption") or "auto",
            "net": net,
            "type": cfg.get("header_type") or "none",
            "host": cfg.get("host") or "",
            "path": cfg.get("service_name") if net == "grpc" else (cfg.get("path") or ""),
            "tls": "tls" if cfg.get("security") == "tls" else "",
            "sni": cfg.get("sni") or "",
            "alpn": cfg.get("alpn") or "",
            "fp": cfg.get("fingerprint") or "",
        }
        encoded = base64.b64encode(json.dumps(payload, ensure_ascii=False).encode("utf-8")).decode("ascii")
        return f"vmess://{encoded}"

    if proto == "trojan":
        params = {
            "security": cfg.get("security") or "tls",
            "sni": cfg.get("sni"),
            "fp": cfg.get("fingerprint"),
            "alpn": cfg.get("alpn"),
            "pbk": cfg.get("pbk"),
            "sid": cfg.get("sid"),
            "spx": cfg.get("spx"),
            "type": cfg.get("network") or "tcp",
            "host": cfg.get("host"),
            "path": cfg.get("path"),
            "serviceName": cfg.get("service_name"),
            "allowInsecure": "1" if cfg.get("allow_insecure") else "",
        }
        return f"trojan://{quote(str(cfg.get('password', '')), safe='')}@{host_fmt}:{port}?{_q(params)}#{name}"

    if proto == "shadowsocks":
        cred = f"{cfg.get('method', 'aes-256-gcm')}:{cfg.get('password', '')}"
        b64_cred = base64.urlsafe_b64encode(cred.encode("utf-8")).decode("ascii").rstrip("=")
        q = _q({"plugin": extra.get("plugin")})
        qs = f"/?{q}" if q else ""
        return f"ss://{b64_cred}@{host_fmt}:{port}{qs}#{name}"

    if proto == "hysteria2":
        params = {
            "sni": cfg.get("sni"),
            "alpn": cfg.get("alpn"),
            "insecure": "1" if cfg.get("allow_insecure") else "",
            "obfs": extra.get("obfs"),
            "obfs-password": extra.get("obfs_password"),
            "mport": extra.get("mport"),
            "pinSHA256": extra.get("pin_sha256"),
        }
        return f"hysteria2://{quote(str(cfg.get('password', '')), safe=':')}@{host_fmt}:{port}?{_q(params)}#{name}"

    if proto == "tuic":
        params = {
            "sni": cfg.get("sni"),
            "alpn": cfg.get("alpn") or "h3",
            "congestion_control": extra.get("congestion_control", "bbr"),
            "udp_relay_mode": extra.get("udp_relay_mode", "native"),
            "allow_insecure": "1" if cfg.get("allow_insecure") else "",
        }
        u = quote(str(cfg.get("uuid", "")), safe="")
        p = quote(str(cfg.get("password", "")), safe="")
        return f"tuic://{u}:{p}@{host_fmt}:{port}?{_q(params)}#{name}"

    if proto == "wireguard":
        res = extra.get("reserved") or []
        params = {
            "publickey": extra.get("public_key", ""),
            "address": extra.get("local_address", "172.16.0.2/32"),
            "mtu": extra.get("mtu", 1280),
            "reserved": ",".join(str(x) for x in res) if res else "",
        }
        pk = quote(str(extra.get("private_key") or cfg.get("password") or ""), safe="")
        return f"wireguard://{pk}@{host_fmt}:{port}?{_q(params)}#{name}"

    if proto == "anytls":
        params = {
            "sni": cfg.get("sni"),
            "fp": cfg.get("fingerprint"),
            "alpn": cfg.get("alpn"),
            "insecure": "1" if cfg.get("allow_insecure") else "",
        }
        return f"anytls://{quote(str(cfg.get('password', '')), safe='')}@{host_fmt}:{port}?{_q(params)}#{name}"

    if proto == "socks":
        u = quote(str(cfg.get("uuid", "")), safe="")
        p = quote(str(cfg.get("password", "")), safe="")
        auth = f"{u}:{p}@" if u else ""
        return f"socks5://{auth}{host_fmt}:{port}#{name}"

    return str(cfg.get("raw_uri") or "")


# ---------------------------------------------------------------------------
# Clash YAML & JSON (sing-box / Xray) parsers
# ---------------------------------------------------------------------------

def _parse_clash_proxy(p: dict[str, Any]) -> dict[str, Any] | None:
    ptype = str(p.get("type", "")).lower()
    name = str(p.get("name") or f"{ptype} {p.get('server', '')}")
    server = str(p.get("server") or "")
    port = _to_int(p.get("port"), 443)
    if not server:
        return None

    network = str(p.get("network") or "tcp").lower()
    ws_opts = p.get("ws-opts") or {}
    grpc_opts = p.get("grpc-opts") or {}
    reality_opts = p.get("reality-opts") or {}
    host = ""
    path = ""
    service_name = ""
    if network == "ws" and isinstance(ws_opts, dict):
        path = str(ws_opts.get("path") or "")
        headers = ws_opts.get("headers") or {}
        if isinstance(headers, dict):
            host = str(headers.get("Host") or headers.get("host") or "")
    elif network == "grpc" and isinstance(grpc_opts, dict):
        service_name = str(grpc_opts.get("grpc-service-name") or "")

    alpn = p.get("alpn")
    alpn_str = ",".join(alpn) if isinstance(alpn, list) else str(alpn or "")

    if ptype == "vless":
        security = "reality" if reality_opts else ("tls" if p.get("tls") else "none")
        return _normalize_config({
            "name": name,
            "protocol": "vless",
            "address": server,
            "port": port,
            "uuid": str(p.get("uuid") or ""),
            "flow": str(p.get("flow") or ""),
            "network": network,
            "host": host,
            "path": path,
            "service_name": service_name,
            "security": security,
            "sni": str(p.get("servername") or p.get("sni") or ""),
            "fingerprint": str(p.get("client-fingerprint") or ""),
            "alpn": alpn_str,
            "allow_insecure": _to_bool(p.get("skip-cert-verify")),
            "pbk": str(reality_opts.get("public-key") or ""),
            "sid": str(reality_opts.get("short-id") or ""),
        })

    if ptype == "vmess":
        return _normalize_config({
            "name": name,
            "protocol": "vmess",
            "address": server,
            "port": port,
            "uuid": str(p.get("uuid") or ""),
            "alter_id": _to_int(p.get("alterId"), 0),
            "encryption": str(p.get("cipher") or "auto"),
            "network": network,
            "host": host,
            "path": path,
            "service_name": service_name,
            "security": "tls" if p.get("tls") else "none",
            "sni": str(p.get("servername") or p.get("sni") or ""),
            "fingerprint": str(p.get("client-fingerprint") or ""),
            "alpn": alpn_str,
            "allow_insecure": _to_bool(p.get("skip-cert-verify")),
        })

    if ptype == "trojan":
        security = "reality" if reality_opts else "tls"
        return _normalize_config({
            "name": name,
            "protocol": "trojan",
            "address": server,
            "port": port,
            "password": str(p.get("password") or ""),
            "network": network,
            "host": host,
            "path": path,
            "service_name": service_name,
            "security": security,
            "sni": str(p.get("sni") or server),
            "fingerprint": str(p.get("client-fingerprint") or ""),
            "alpn": alpn_str,
            "allow_insecure": _to_bool(p.get("skip-cert-verify")),
            "pbk": str(reality_opts.get("public-key") or ""),
            "sid": str(reality_opts.get("short-id") or ""),
        })

    if ptype in ("ss", "shadowsocks"):
        return _normalize_config({
            "name": name,
            "protocol": "shadowsocks",
            "address": server,
            "port": port,
            "method": str(p.get("cipher") or "aes-256-gcm"),
            "password": str(p.get("password") or ""),
        })

    if ptype in ("hysteria2", "hy2"):
        extra = {}
        if p.get("obfs"):
            extra["obfs"] = str(p.get("obfs"))
        if p.get("obfs-password"):
            extra["obfs_password"] = str(p.get("obfs-password"))
        return _normalize_config({
            "name": name,
            "protocol": "hysteria2",
            "address": server,
            "port": port,
            "password": str(p.get("password") or ""),
            "network": "udp",
            "security": "tls",
            "sni": str(p.get("sni") or server),
            "alpn": alpn_str,
            "allow_insecure": _to_bool(p.get("skip-cert-verify")),
            "extra": extra,
        })

    if ptype == "tuic":
        return _normalize_config({
            "name": name,
            "protocol": "tuic",
            "address": server,
            "port": port,
            "uuid": str(p.get("uuid") or ""),
            "password": str(p.get("password") or ""),
            "network": "udp",
            "security": "tls",
            "sni": str(p.get("sni") or server),
            "alpn": alpn_str or "h3",
            "allow_insecure": _to_bool(p.get("skip-cert-verify")),
            "extra": {
                "congestion_control": str(p.get("congestion-controller") or "bbr"),
                "udp_relay_mode": str(p.get("udp-relay-mode") or "native"),
            },
        })

    if ptype == "wireguard":
        return _normalize_config({
            "name": name,
            "protocol": "wireguard",
            "address": server,
            "port": port,
            "password": str(p.get("private-key") or ""),
            "network": "udp",
            "extra": {
                "private_key": str(p.get("private-key") or ""),
                "public_key": str(p.get("public-key") or ""),
                "local_address": str(p.get("ip") or "172.16.0.2/32"),
                "mtu": _to_int(p.get("mtu"), 1280),
                "reserved": p.get("reserved") or [],
            },
        })

    return None


def _parse_singbox_or_xray_json(obj: Any, parent_remark: str = "") -> list[dict[str, Any]]:
    """Extract proxy nodes from Xray JSON, sing-box JSON (outbounds + endpoints),
    BPB/Hiddify JSON arrays of full configs, SIP008 Shadowsocks JSON, or Outline ssconf JSON."""
    results: list[dict[str, Any]] = []

    if isinstance(obj, list):
        # Could be a list of raw outbounds OR a list of full Xray/sing-box config objects (BPB Panel / Fragment subs!)
        for item in obj:
            if isinstance(item, dict) and ("outbounds" in item or "endpoints" in item or "servers" in item):
                rem = str(item.get("remarks") or item.get("remark") or item.get("name") or "").strip()
                results.extend(_parse_singbox_or_xray_json(item, parent_remark=rem))
            elif isinstance(item, dict):
                results.extend(_parse_singbox_or_xray_json([item], parent_remark=parent_remark) if "outbounds" in item else _parse_single_json_outbound(item, parent_remark))
        return results

    if not isinstance(obj, dict):
        return []

    # 1. SIP008 Shadowsocks JSON ({"version": 1, "servers": [...]})
    if isinstance(obj.get("servers"), list):
        for srv in obj["servers"]:
            if isinstance(srv, dict) and srv.get("server") and srv.get("password"):
                results.append(_normalize_config({
                    "name": str(srv.get("remarks") or srv.get("remark") or srv.get("name") or f"SS {srv['server']}"),
                    "protocol": "shadowsocks",
                    "address": str(srv["server"]),
                    "port": _to_int(srv.get("server_port"), 8388),
                    "method": str(srv.get("method") or "chacha20-ietf-poly1305"),
                    "password": str(srv.get("password") or ""),
                }))
        if results:
            return results

    # 2. Outline single-key JSON (returned by ssconf:// URLs: {"server": ..., "server_port": ..., "password": ..., "method": ...})
    if "server" in obj and "server_port" in obj and "password" in obj and "method" in obj and "type" not in obj:
        return [_normalize_config({
            "name": str(obj.get("remarks") or obj.get("name") or parent_remark or f"Outline {obj['server']}"),
            "protocol": "shadowsocks",
            "address": str(obj["server"]),
            "port": _to_int(obj.get("server_port"), 443),
            "method": str(obj.get("method") or "chacha20-ietf-poly1305"),
            "password": str(obj.get("password") or ""),
        })]

    # 3. sing-box 1.12–1.14 top-level endpoints (WireGuard)
    if isinstance(obj.get("endpoints"), list):
        for ep in obj["endpoints"]:
            if isinstance(ep, dict) and str(ep.get("type", "")).lower() == "wireguard":
                peers = ep.get("peers") or []
                peer = peers[0] if peers and isinstance(peers[0], dict) else {}
                addr = str(peer.get("address") or ep.get("server") or "")
                if addr:
                    local_addr = ep.get("address") or ["172.16.0.2/32"]
                    results.append(_normalize_config({
                        "name": str(ep.get("tag") or parent_remark or f"WG {addr}"),
                        "protocol": "wireguard",
                        "address": addr,
                        "port": _to_int(peer.get("port") or ep.get("server_port"), 51820),
                        "password": str(ep.get("private_key") or ""),
                        "network": "udp",
                        "extra": {
                            "private_key": str(ep.get("private_key") or ""),
                            "public_key": str(peer.get("public_key") or ""),
                            "preshared_key": str(peer.get("pre_shared_key") or ""),
                            "local_address": ",".join(local_addr) if isinstance(local_addr, list) else str(local_addr),
                            "mtu": _to_int(ep.get("mtu"), 1280),
                            "reserved": peer.get("reserved") or [],
                        },
                    }))

    outbounds: list[Any] = []
    if "outbounds" in obj and isinstance(obj["outbounds"], list):
        outbounds = obj["outbounds"]
    elif "type" in obj or "protocol" in obj:
        outbounds = [obj]

    rem = str(obj.get("remarks") or obj.get("remark") or parent_remark or "").strip()
    for ob in outbounds:
        if isinstance(ob, dict):
            results.extend(_parse_single_json_outbound(ob, rem))
    return results


def _parse_single_json_outbound(ob: dict[str, Any], parent_remark: str = "") -> list[dict[str, Any]]:
    """Parse one sing-box or Xray outbound dict."""
    results: list[dict[str, Any]] = []
    skip_types = {"direct", "block", "dns", "dns-out", "freedom", "blackhole", "selector", "urltest", "fragment"}
    # sing-box outbound style
    if "type" in ob and "server" in ob:
        otype = str(ob.get("type", "")).lower()
        if otype in skip_types:
            return []
        tls = ob.get("tls") or {}
        reality = tls.get("reality") or {}
        transport = ob.get("transport") or {}
        security = "none"
        if tls.get("enabled"):
            security = "reality" if reality.get("enabled") else "tls"
        alpn = tls.get("alpn")
        alpn_str = ",".join(alpn) if isinstance(alpn, list) else str(alpn or "")
        net = str(transport.get("type") or ("udp" if otype in ("hysteria2", "tuic", "wireguard") else "tcp")).lower()
        headers = transport.get("headers") or {}
        host = headers.get("Host") or headers.get("host") or transport.get("host") or ""
        if isinstance(host, list):
            host = host[0] if host else ""
        extra: dict[str, Any] = {}
        if otype == "hysteria2" and isinstance(ob.get("obfs"), dict):
            extra["obfs"] = ob["obfs"].get("type", "")
            extra["obfs_password"] = ob["obfs"].get("password", "")
        elif otype == "tuic":
            extra["congestion_control"] = ob.get("congestion_control", "bbr")
            extra["udp_relay_mode"] = ob.get("udp_relay_mode", "native")
        elif otype == "wireguard":
            extra = {
                "private_key": ob.get("private_key", ""),
                "public_key": ob.get("peer_public_key", ""),
                "local_address": ",".join(ob.get("local_address", ["172.16.0.2/32"])),
                "mtu": ob.get("mtu", 1280),
                "reserved": ob.get("reserved", []),
            }
        tag = str(ob.get("tag") or "")
        name = parent_remark if (parent_remark and tag.lower() in ("", "proxy", "out", "outbound")) else (tag or parent_remark or f"{otype} {ob.get('server')}")
        results.append(_normalize_config({
            "name": name,
            "protocol": "shadowsocks" if otype == "ss" else otype,
            "address": str(ob.get("server")),
            "port": _to_int(ob.get("server_port"), 443),
            "uuid": str(ob.get("uuid") or ob.get("username") or ""),
            "password": str(ob.get("password") or ob.get("private_key") or ""),
            "method": str(ob.get("method") or ""),
            "encryption": str(ob.get("security") or ""),
            "flow": str(ob.get("flow") or ""),
            "network": net,
            "host": str(host),
            "path": str(transport.get("path") or ""),
            "service_name": str(transport.get("service_name") or ""),
            "security": security,
            "sni": str(tls.get("server_name") or ""),
            "fingerprint": str((tls.get("utls") or {}).get("fingerprint") or ""),
            "alpn": alpn_str,
            "allow_insecure": _to_bool(tls.get("insecure")),
            "pbk": str(reality.get("public_key") or ""),
            "sid": str(reality.get("short_id") or ""),
            "extra": extra,
            "raw_outbound": ob,
        }))
    # Xray outbound style
    elif "protocol" in ob:
        proto = str(ob.get("protocol", "")).lower()
        if proto in skip_types:
            return []
        settings = ob.get("settings") or {}
        stream = ob.get("streamSettings") or {}
        net = str(stream.get("network") or "tcp").lower()
        security = str(stream.get("security") or "none").lower()
        tls_s = stream.get("tlsSettings") or {}
        reality_s = stream.get("realitySettings") or {}
        ws_s = stream.get("wsSettings") or {}
        grpc_s = stream.get("grpcSettings") or {}
        xhttp_s = stream.get("xhttpSettings") or stream.get("splithttpSettings") or {}
        hu_s = stream.get("httpupgradeSettings") or {}
        ws_headers = ws_s.get("headers") or {}

        host = ws_headers.get("Host") or ws_headers.get("host") or xhttp_s.get("host") or hu_s.get("host") or ""
        path = ws_s.get("path") or xhttp_s.get("path") or hu_s.get("path") or ""
        service_name = grpc_s.get("serviceName") or ""
        sni = reality_s.get("serverName") or tls_s.get("serverName") or ""
        fp = reality_s.get("fingerprint") or tls_s.get("fingerprint") or ""
        alpn_list = tls_s.get("alpn") or []
        alpn_str = ",".join(alpn_list) if isinstance(alpn_list, list) else str(alpn_list)

        tag = str(ob.get("tag") or f"{proto}")
        if proto in ("vless", "vmess") and settings.get("vnext"):
            vnext = settings["vnext"][0]
            user = (vnext.get("users") or [{}])[0]
            nm = parent_remark or (tag if tag.lower() != "proxy" else f"{proto.upper()} {vnext.get('address')}")
            results.append(_normalize_config({
                "name": nm,
                "protocol": proto,
                "address": vnext.get("address", ""),
                "port": vnext.get("port", 443),
                "uuid": user.get("id", ""),
                "encryption": user.get("encryption") or user.get("security") or ("none" if proto == "vless" else "auto"),
                "flow": user.get("flow", ""),
                "alter_id": user.get("alterId", 0),
                "network": net,
                "host": host,
                "path": path,
                "service_name": service_name,
                "security": security,
                "sni": sni,
                "fingerprint": fp,
                "alpn": alpn_str,
                "allow_insecure": _to_bool(tls_s.get("allowInsecure")),
                "pbk": reality_s.get("publicKey", ""),
                "sid": reality_s.get("shortId", ""),
                "spx": reality_s.get("spiderX", ""),
                "raw_outbound": ob,
            }))
        elif proto in ("trojan", "shadowsocks") and settings.get("servers"):
            srv = settings["servers"][0]
            nm = parent_remark or (tag if tag.lower() != "proxy" else f"{proto.upper()} {srv.get('address')}")
            results.append(_normalize_config({
                "name": nm,
                "protocol": proto,
                "address": srv.get("address", ""),
                "port": srv.get("port", 443),
                "password": srv.get("password", ""),
                "method": srv.get("method", ""),
                "network": net,
                "host": host,
                "path": path,
                "service_name": service_name,
                "security": security,
                "sni": sni,
                "fingerprint": fp,
                "alpn": alpn_str,
                "allow_insecure": _to_bool(tls_s.get("allowInsecure")),
                "pbk": reality_s.get("publicKey", ""),
                "sid": reality_s.get("shortId", ""),
                "raw_outbound": ob,
            }))
    return results


# ---------------------------------------------------------------------------
# Universal Bulk Content Parser
# ---------------------------------------------------------------------------

def parse_content(text: str) -> list[dict[str, Any]]:
    """Auto-detect and parse URIs, Base64 subscriptions, Clash YAML, or Xray/sing-box JSON."""
    if not text or not text.strip():
        return []
    stripped = text.strip().lstrip("\ufeff")

    # 1. JSON (Xray or sing-box)
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            obj = json.loads(stripped)
            parsed_json = _parse_singbox_or_xray_json(obj)
            if parsed_json:
                return parsed_json
        except Exception:
            pass

    # 2. Direct lines (or URIs embedded in Telegram messages / concatenated on one line)
    # Guard short schemes (ss/wg) with negative lookbehind so "vless://" / "vmess://" are never split
    scheme_split_re = re.compile(
        r"(?=(?:vless|vmess|v2ray|trojan|hysteria2|hysteria|hy2|tuic|anytls|wireguard|warp|socks5|socks4|socks)://|(?<![a-zA-Z0-9+.-])(?:ss|wg)://)",
        re.IGNORECASE,
    )
    scheme_find_re = re.compile(
        r"((?:(?:vless|vmess|v2ray|trojan|hysteria2|hysteria|hy2|tuic|anytls|wireguard|warp|socks5|socks4|socks)|(?<![a-zA-Z0-9+.-])(?:ss|wg))://[^\s`\"'<>]+)",
        re.IGNORECASE,
    )

    def _extract_uris(blob: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for raw_line in blob.splitlines():
            line = raw_line.strip().strip("`\"'")
            if not line:
                continue
            low = line.lower()
            # If line starts with a proxy scheme, preserve spaces inside #remark while still splitting concatenated schemes
            if any(low.startswith(s) for s in SUPPORTED_SCHEMES):
                parts = [p.strip().rstrip("`") for p in scheme_split_re.split(line) if p.strip()]
                for part in parts:
                    cfg = parse_uri(part)
                    if cfg:
                        out.append(cfg)
            else:
                # Extract URIs embedded inside surrounding text (e.g. copied from Telegram posts)
                for m in scheme_find_re.finditer(line):
                    cfg = parse_uri(m.group(1).rstrip(".,;)`"))
                    if cfg:
                        out.append(cfg)
        return out

    direct = _extract_uris(stripped)
    if direct:
        return direct

    # 3. Clash / Mihomo YAML
    if "proxies:" in stripped or "server:" in stripped:
        try:
            doc = _load_yaml_safe(stripped)
            if isinstance(doc, dict) and isinstance(doc.get("proxies"), list):
                clash_nodes = []
                for p in doc["proxies"]:
                    if isinstance(p, dict):
                        c = _parse_clash_proxy(p)
                        if c:
                            clash_nodes.append(c)
                if clash_nodes:
                    return clash_nodes
        except Exception:
            pass

    # 4. Base64-encoded subscription payload (strip leading #profile-title / #subscription-userinfo comment lines first!)
    b64_candidate = "\n".join(
        ln for ln in stripped.splitlines() if ln.strip() and not ln.strip().startswith("#")
    ).strip()
    if b64_candidate:
        try:
            decoded = safe_b64decode_str(b64_candidate)
            if decoded and any(s in decoded.lower() for s in SUPPORTED_SCHEMES):
                b64_nodes = _extract_uris(decoded)
                if b64_nodes:
                    return b64_nodes
            dec_strip = decoded.strip()
            if dec_strip.startswith("{") or dec_strip.startswith("["):
                parsed_json = _parse_singbox_or_xray_json(json.loads(dec_strip))
                if parsed_json:
                    return parsed_json
            if "proxies:" in dec_strip:
                doc = _load_yaml_safe(dec_strip)
                if isinstance(doc, dict) and isinstance(doc.get("proxies"), list):
                    clash_nodes = [c for p in doc["proxies"] if isinstance(p, dict) and (c := _parse_clash_proxy(p))]
                    if clash_nodes:
                        return clash_nodes
        except Exception:
            pass

    return []


def _normalize_github_raw_url(url: str) -> str:
    """Convert standard GitHub web blob URLs into raw.githubusercontent.com URLs automatically."""
    m = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/blob/(.+)$", url, re.IGNORECASE)
    if m:
        return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/{m.group(3)}"
    return url


def unwrap_subscription_url(text: str) -> str:
    """Extract & unwrap subscription HTTP(S) URLs from direct URLs, GitHub blob links,
    Outline ssconf://, Happ, V2Box, Shadowrocket, Hiddify, v2rayNG, NekoBox, Karing,
    Clash/Mihomo/FlClash, FoXray, Streisand, sing-box, v2RayTun, or Telegram messages."""
    s = (text or "").strip().lstrip("\ufeff")
    if not s:
        return ""
    low = s.lower()

    # Outline dynamic access key: ssconf://example.com/key.json -> https://example.com/key.json
    if low.startswith("ssconf://"):
        return "https://" + s[9:].split("#", 1)[0].strip()

    # sub://base64(url) (Shadowrocket / Streisand often append ?remark=... or #label)
    if low.startswith("sub://"):
        try:
            b64_part = s[6:].split("#", 1)[0].split("?", 1)[0].strip()
            dec = safe_b64decode_str(b64_part).strip()
            if dec.lower().startswith(("http://", "https://")):
                return _normalize_github_raw_url(dec)
        except Exception:
            pass

    # Shadowrocket wrapped sub:// or https://
    if low.startswith("shadowrocket://add/"):
        inner = s[len("shadowrocket://add/"):].strip()
        return unwrap_subscription_url(inner)

    # Path-embedded deep links (Hiddify, Happ, Streisand, v2RayTun, sing-box, Outline)
    for prefix in (
        "hiddify://import/",
        "happ://add/",
        "streisand://import/",
        "v2raytun://import/",
        "sing-box://import-remote-profile?url=",
        "outline://",
    ):
        if low.startswith(prefix):
            inner = unquote(s[len(prefix):].split("#", 1)[0]).strip()
            if inner.lower().startswith(("http://", "https://", "ssconf://", "sub://")):
                return unwrap_subscription_url(inner)

    # Query-parameter deep links (v2rayNG, v2rayN, V2Box, NekoBox, NekoRay, Matsuri, Karing, Clash/Mihomo/FlClash, FoXray, SagerNet)
    deep_schemes = (
        "hiddify://", "happ://", "v2rayng://", "v2rayn://", "v2box://",
        "clash://", "clashmeta://", "mihomo://", "flclash://",
        "sing-box://", "nekobox://", "nekoray://", "matsuri://",
        "karing://", "foxray://", "sn://", "v2raytun://", "streisand://",
    )
    if low.startswith(deep_schemes):
        qs = parse_qs(urlparse(s).query)
        u = _first(qs, "url", "sub", "config", "link", "profile")
        if u:
            u_dec = unquote(u).strip()
            if u_dec.lower().startswith(("http://", "https://", "ssconf://", "sub://")):
                return unwrap_subscription_url(u_dec)

    # Direct single HTTP(S) URL
    if "\n" not in s and " " not in s and low.startswith(("http://", "https://")):
        return _normalize_github_raw_url(s)

    # Embedded HTTP(S) / deep-link URL inside copied Telegram message
    m_deep = re.search(
        r"((?:ssconf|sub|hiddify|happ|v2rayng|v2box|shadowrocket|karing|clash|sing-box|v2raytun)://[^\s<>\"'`]+)",
        s,
        re.IGNORECASE,
    )
    if m_deep:
        unwrapped = unwrap_subscription_url(m_deep.group(1).rstrip(".,;)"))
        if unwrapped:
            return unwrapped

    m = re.search(r"(https?://[^\s<>\"'`]+)", s, re.IGNORECASE)
    if m:
        return _normalize_github_raw_url(m.group(1).rstrip(".,;)"))
    return ""


def is_subscription_url(text: str) -> bool:
    """Return True if text is a direct or wrapped subscription URL."""
    s = (text or "").strip()
    if not s:
        return False
    low = s.lower()
    if any(low.startswith(sc) for sc in SUPPORTED_SCHEMES):
        return False
    if "\n" not in s and " " not in s:
        return bool(unwrap_subscription_url(s))
    return False


INFO_NODE_KEYWORDS = (
    "حجم", "باقی", "انقضا", "اعتبار", "تاریخ", "ترافیک", "مصرف", "سرویس", "پشتیبانی",
    "expire", "remaining", "traffic", "usage", "status", "support", "channel", "update",
    "📊", "⏳", "📅", "⚠", "📢", "💬", "🔔", "ℹ️",
)


def is_info_placeholder_node(cfg: dict[str, Any]) -> bool:
    """Detect dummy status/info nodes injected by Marzban/Hiddify/3x-ui panels."""
    addr = str(cfg.get("address", "")).strip().lower()
    port = int(cfg.get("port") or 0)
    name = str(cfg.get("name", "")).strip().lower()
    if not addr or port <= 0 or port > 65535:
        return True
    if addr in ("127.0.0.1", "0.0.0.0", "localhost", "::1", "127.0.0.2"):
        return True
    if addr.startswith("127.") or addr.startswith("0."):
        return True
    # Many Iranian panels point dummy traffic-info rows at 1.1.1.1:80 or 8.8.8.8:80 with a Persian status label
    if port in (1, 80, 1080) and addr in ("1.1.1.1", "8.8.8.8", "google.com", "example.com"):
        if any(kw in name for kw in INFO_NODE_KEYWORDS):
            return True
    return False
