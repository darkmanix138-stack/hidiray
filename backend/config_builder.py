"""Xray-core and sing-box JSON configuration builder.

Supports:
- Protocols: VLESS (Vision/REALITY/TLS/WS/gRPC/XHTTP/SplitHTTP/HTTPUpgrade/TCP),
             VMess, Trojan, Shadowsocks, Hysteria2, TUIC, WireGuard, SOCKS
- Dual-core auto selection (Xray-core vs sing-box)
- Hiddify-style Auto/URL-Test outbound group in sing-box
- Anti-DPI TLS Fragment & Mux
- Routing presets (Global, Bypass Iran + LAN, Bypass LAN, Direct, Custom) + AdBlock
- Graceful fallback when geoip.dat / geosite.dat are not downloaded yet
- Live telemetry endpoints (Xray Stats API & sing-box Clash API)
"""
from __future__ import annotations

import copy
import ipaddress
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from backend.pac import IRAN_DIRECT_DOMAINS
from backend.paths import ASSETS_DIR, CORES_DIR

SINGBOX_ONLY_PROTOCOLS = {"hysteria2", "tuic", "anytls"}
XRAY_PREFERRED_PROTOCOLS = {"vless", "vmess", "trojan", "shadowsocks", "socks"}


def has_app_rules(routing_rules: list[dict[str, Any]] | None) -> bool:
    """Return True if any enabled routing rule targets a local app/process."""
    for r in (routing_rules or []):
        if r.get("enabled", True) and str(r.get("rule_type", "")).lower() == "app" and str(r.get("value", "")).strip():
            return True
    return False


def normalize_rule_input(rule_type: str, raw_value: str) -> tuple[str, str]:
    """Normalize pasted URLs, domains, IPs, or Windows app names/paths into clean rule entries.

    Returns (normalized_rule_type, comma_separated_values).
    """
    rtype = str(rule_type or "domain").lower().strip()
    tokens = [t.strip() for t in re.split(r"[\r\n,]+", str(raw_value or "")) if t.strip()]
    if not tokens:
        return rtype, ""

    if rtype == "app":
        cleaned_apps: list[str] = []
        seen: set[str] = set()
        for tok in tokens:
            t = tok.strip().strip('"').strip("'")
            if not t:
                continue
            # If user passed a plain app name like "telegram" or "steam", ensure .exe on Windows
            if "\\" not in t and "/" not in t and "." not in t:
                t = f"{t}.exe"
            key = t.lower()
            if key not in seen:
                seen.add(key)
                cleaned_apps.append(t)
        return "app", ",".join(cleaned_apps)

    if rtype == "port":
        cleaned_ports = [t for t in tokens if re.match(r"^\d+(-\d+)?$", t)]
        return "port", ",".join(cleaned_ports or tokens)

    # Domain / Link / IP smart normalization
    domains: list[str] = []
    ips: list[str] = []
    seen_vals: set[str] = set()

    for tok in tokens:
        t = tok.strip()
        if not t:
            continue
        # Preserve explicit Xray/sing-box prefixes
        if t.startswith(("geosite:", "domain:", "full:", "keyword:", "regexp:", "geoip:")):
            if t.lower() not in seen_vals:
                seen_vals.add(t.lower())
                if t.startswith("geoip:"):
                    ips.append(t)
                else:
                    domains.append(t)
            continue

        # Check if raw IP or CIDR
        ip_candidate = t
        if "://" in t or "/" in t:
            # Could be CIDR (e.g. 192.168.1.0/24) OR a URL (e.g. https://site.com/path or site.com/path)
            is_cidr = False
            if "://" not in t:
                try:
                    ipaddress.ip_network(t, strict=False)
                    is_cidr = True
                except ValueError:
                    is_cidr = False
            if is_cidr:
                if t not in seen_vals:
                    seen_vals.add(t)
                    ips.append(t)
                continue
            parsed = urlparse(t if "://" in t else f"https://{t}")
            host = (parsed.hostname or "").strip().lower()
            ip_candidate = host
        else:
            # Strip wildcard prefix & trailing port if host:port
            host = t.lower().lstrip("*.")
            if ":" in host and host.count(":") == 1:
                h_part, p_part = host.split(":", 1)
                if p_part.isdigit():
                    host = h_part
            ip_candidate = host

        if not ip_candidate:
            continue

        # Detect IP address
        try:
            ipaddress.ip_address(ip_candidate)
            if ip_candidate not in seen_vals:
                seen_vals.add(ip_candidate)
                ips.append(ip_candidate)
            continue
        except ValueError:
            pass

        # Strip leading www. for broader subdomain matching (e.g. www.digikala.com -> digikala.com)
        if ip_candidate.startswith("www.") and ip_candidate.count(".") >= 2:
            ip_candidate = ip_candidate[4:]

        dom_val = f"domain:{ip_candidate}"
        if dom_val not in seen_vals:
            seen_vals.add(dom_val)
            domains.append(dom_val)

    if rtype == "ip" or (ips and not domains):
        return "ip", ",".join(ips if ips else tokens)
    return "domain", ",".join(domains if domains else tokens)


def choose_core(
    config: dict[str, Any],
    settings: dict[str, Any],
    available_cores: dict[str, Any],
    auto_group: list[dict[str, Any]] | None = None,
    routing_rules: list[dict[str, Any]] | None = None,
) -> str:
    """Determine whether to run 'xray' or 'sing-box' for this connection."""
    proxy_mode = str(settings.get("proxy_mode", "system")).lower()
    preferred = str(settings.get("core_engine", "auto")).lower()
    proto = str(config.get("protocol", "")).lower()
    net = str(config.get("network", "tcp")).lower()

    has_xray = bool(available_cores.get("xray", {}).get("installed"))
    has_sb = bool(available_cores.get("sing-box", {}).get("installed"))

    # TUN mode requires sing-box
    if proxy_mode == "tun":
        return "sing-box"

    # Hysteria2 & TUIC require sing-box
    if proto in SINGBOX_ONLY_PROTOCOLS:
        return "sing-box"

    # XHTTP / SplitHTTP works natively in Xray-core
    if net in ("xhttp", "splithttp") and has_xray:
        return "xray"

    # Per-app bypass/block rules require sing-box (Windows process lookup)
    if has_app_rules(routing_rules) and has_sb and preferred != "xray":
        return "sing-box"

    # Auto-group (URL-Test) works natively in sing-box if multiple nodes provided and sing-box available
    if auto_group and len(auto_group) > 1 and preferred == "auto" and has_sb:
        return "sing-box"

    if preferred == "xray":
        return "xray" if has_xray or not has_sb else "sing-box"
    if preferred == "sing-box":
        return "sing-box" if has_sb or not has_xray else "xray"

    # Auto default: prefer xray for standard single configs (better XHTTP/Fragment), else sing-box
    if has_xray and proto in XRAY_PREFERRED_PROTOCOLS:
        return "xray"
    if has_sb:
        return "sing-box"
    return "xray"


_GEO_CACHE: dict[str, tuple[float, int, set[str] | None]] = {}


def scan_geodat_codes(path: Path) -> set[str] | None:
    """Validate protobuf integrity of geoip.dat / geosite.dat and return uppercase country codes.

    Returns None if the file is missing, empty, or truncated (which would cause Xray EOF crashes).
    """
    if not path.is_file():
        return None
    try:
        st = path.stat()
    except OSError:
        return None
    if st.st_size < 32:
        return None
    key = str(path.resolve())
    cached = _GEO_CACHE.get(key)
    if cached and cached[0] == st.st_mtime and cached[1] == st.st_size:
        return cached[2]

    try:
        data = path.read_bytes()
    except OSError:
        return None
    n = len(data)
    codes: set[str] = set()
    pos = 0
    while pos < n:
        if data[pos] != 0x0A:
            _GEO_CACHE[key] = (st.st_mtime, st.st_size, None)
            return None
        pos += 1
        msg_len = 0
        shift = 0
        while True:
            if pos >= n or shift > 35:
                _GEO_CACHE[key] = (st.st_mtime, st.st_size, None)
                return None
            b = data[pos]
            pos += 1
            msg_len |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        msg_end = pos + msg_len
        if msg_end > n:
            # Truncated / half-downloaded .dat file -> would cause Xray EOF!
            _GEO_CACHE[key] = (st.st_mtime, st.st_size, None)
            return None
        if pos < msg_end and data[pos] == 0x0A:
            p2 = pos + 1
            clen = 0
            sh2 = 0
            while p2 < msg_end and sh2 <= 21:
                b2 = data[p2]
                p2 += 1
                clen |= (b2 & 0x7F) << sh2
                if not (b2 & 0x80):
                    break
                sh2 += 7
            if p2 + clen <= msg_end:
                code = data[p2:p2 + clen].decode("ascii", errors="ignore").upper()
                if code:
                    codes.add(code)
        pos = msg_end

    res = codes if codes else None
    _GEO_CACHE[key] = (st.st_mtime, st.st_size, res)
    return res


def _inspect_geo_assets(xray_dir: Path | None = None) -> tuple[set[str], set[str]]:
    """Inspect the exact geoip.dat & geosite.dat Xray will load (XRAY_LOCATION_ASSET = ASSETS_DIR first).

    Returns (geoip_codes, geosite_codes); empty set if missing or corrupt.
    """
    dirs = [ASSETS_DIR]
    if xray_dir and xray_dir not in dirs:
        dirs.append(xray_dir)
    if CORES_DIR not in dirs:
        dirs.append(CORES_DIR)

    geoip_codes: set[str] = set()
    for d in dirs:
        p = d / "geoip.dat"
        if p.is_file():
            # Xray loads the FIRST file it finds in XRAY_LOCATION_ASSET; if that file is corrupt, treat as unusable!
            geoip_codes = scan_geodat_codes(p) or set()
            break

    geosite_codes: set[str] = set()
    for d in dirs:
        p = d / "geosite.dat"
        if p.is_file():
            geosite_codes = scan_geodat_codes(p) or set()
            break

    return geoip_codes, geosite_codes


def _split_alpn(alpn: str) -> list[str]:
    return [x.strip() for x in (alpn or "").split(",") if x.strip()]


# ===========================================================================
# XRAY-CORE CONFIG BUILDER
# ===========================================================================

def build_xray_outbound(
    cfg: dict[str, Any],
    settings: dict[str, Any],
    tag: str = "proxy",
    use_fragment: bool = False,
) -> dict[str, Any]:
    """Build a single Xray outbound object from normalized config dict."""
    if cfg.get("raw_outbound") and isinstance(cfg["raw_outbound"], dict):
        raw = cfg["raw_outbound"]
        if "protocol" in raw and "settings" in raw:
            ob = copy.deepcopy(raw)
            ob["tag"] = tag
            return ob

    proto = str(cfg.get("protocol", "vless")).lower()
    address = str(cfg.get("address", ""))
    port = int(cfg.get("port") or 443)
    extra = cfg.get("extra") if isinstance(cfg.get("extra"), dict) else {}
    allow_insecure = bool(cfg.get("allow_insecure") or settings.get("allow_insecure", False))

    outbound: dict[str, Any] = {"tag": tag}

    if proto == "vless":
        user: dict[str, Any] = {
            "id": cfg.get("uuid", ""),
            "encryption": cfg.get("encryption") or "none",
        }
        if cfg.get("flow"):
            user["flow"] = cfg["flow"]
        outbound["protocol"] = "vless"
        outbound["settings"] = {
            "vnext": [{"address": address, "port": port, "users": [user]}]
        }
    elif proto == "vmess":
        outbound["protocol"] = "vmess"
        outbound["settings"] = {
            "vnext": [{
                "address": address,
                "port": port,
                "users": [{
                    "id": cfg.get("uuid", ""),
                    "alterId": int(cfg.get("alter_id") or 0),
                    "security": cfg.get("encryption") or "auto",
                }],
            }]
        }
    elif proto == "trojan":
        outbound["protocol"] = "trojan"
        outbound["settings"] = {
            "servers": [{
                "address": address,
                "port": port,
                "password": cfg.get("password", ""),
            }]
        }
    elif proto == "shadowsocks":
        outbound["protocol"] = "shadowsocks"
        outbound["settings"] = {
            "servers": [{
                "address": address,
                "port": port,
                "method": cfg.get("method") or "aes-256-gcm",
                "password": cfg.get("password", ""),
            }]
        }
    elif proto == "wireguard":
        local_addrs = [a.strip() for a in str(extra.get("local_address", "172.16.0.2/32")).split(",") if a.strip()]
        peer: dict[str, Any] = {
            "publicKey": extra.get("public_key", ""),
            "endpoint": f"{address}:{port}",
        }
        if extra.get("preshared_key"):
            peer["preSharedKey"] = extra["preshared_key"]
        wg_settings: dict[str, Any] = {
            "secretKey": extra.get("private_key") or cfg.get("password", ""),
            "address": local_addrs,
            "peers": [peer],
            "mtu": int(extra.get("mtu") or 1280),
        }
        if extra.get("reserved"):
            wg_settings["reserved"] = extra["reserved"]
        outbound["protocol"] = "wireguard"
        outbound["settings"] = wg_settings
        return outbound
    elif proto == "socks":
        srv: dict[str, Any] = {"address": address, "port": port}
        if cfg.get("uuid"):
            srv["users"] = [{"user": cfg["uuid"], "pass": cfg.get("password", "")}]
        outbound["protocol"] = "socks"
        outbound["settings"] = {"servers": [srv]}
        return outbound
    else:
        raise ValueError(f"Protocol '{proto}' is not supported by Xray-core. Use sing-box.")

    # Stream settings
    net = str(cfg.get("network") or "tcp").lower()
    if net == "splithttp":
        net = "xhttp"
    security = str(cfg.get("security") or "none").lower()
    stream: dict[str, Any] = {"network": net, "security": security}

    if security == "tls":
        tls_obj: dict[str, Any] = {
            "allowInsecure": allow_insecure,
            "serverName": cfg.get("sni") or cfg.get("host") or address,
        }
        if cfg.get("fingerprint"):
            tls_obj["fingerprint"] = cfg["fingerprint"]
        alpn_list = _split_alpn(cfg.get("alpn", ""))
        if alpn_list:
            tls_obj["alpn"] = alpn_list
        stream["tlsSettings"] = tls_obj
    elif security == "reality":
        stream["realitySettings"] = {
            "show": False,
            "fingerprint": cfg.get("fingerprint") or "chrome",
            "serverName": cfg.get("sni") or "",
            "publicKey": cfg.get("pbk") or "",
            "shortId": cfg.get("sid") or "",
            "spiderX": cfg.get("spx") or "/",
        }

    # Transport settings
    if net == "ws":
        ws: dict[str, Any] = {
            "path": cfg.get("path") or "/",
            "heartbeatPeriod": 15,
        }
        if cfg.get("host"):
            ws["headers"] = {"Host": cfg["host"]}
        stream["wsSettings"] = ws
    elif net == "grpc":
        stream["grpcSettings"] = {
            "serviceName": cfg.get("service_name") or cfg.get("path") or "",
            "multiMode": (cfg.get("grpc_mode") == "multi"),
            "idle_timeout": 60,
            "health_check_timeout": 20,
            "permit_without_stream": True,
        }
    elif net == "httpupgrade":
        hu: dict[str, Any] = {"path": cfg.get("path") or "/"}
        if cfg.get("host"):
            hu["host"] = cfg["host"]
        stream["httpupgradeSettings"] = hu
    elif net == "xhttp":
        xh: dict[str, Any] = {"path": cfg.get("path") or "/"}
        if cfg.get("host"):
            xh["host"] = cfg["host"]
        if extra.get("xhttp_mode"):
            xh["mode"] = extra["xhttp_mode"]
        stream["xhttpSettings"] = xh
    elif net == "h2":
        h2: dict[str, Any] = {"path": cfg.get("path") or "/"}
        if cfg.get("host"):
            h2["host"] = [h.strip() for h in cfg["host"].split(",") if h.strip()]
        stream["httpSettings"] = h2
    elif net == "tcp" and cfg.get("header_type") == "http":
        stream["tcpSettings"] = {
            "header": {
                "type": "http",
                "request": {
                    "path": [cfg.get("path") or "/"],
                    "headers": {"Host": [cfg.get("host") or address]},
                },
            }
        }

    # Always tune TCP KeepAlive & NoDelay to prevent NAT/ISP idle drops and reduce latency
    sockopt: dict[str, Any] = {
        "tcpNoDelay": True,
        "tcpKeepAliveInterval": 15,
        "tcpKeepAliveIdle": 45,
    }
    if use_fragment:
        sockopt["dialerProxy"] = "fragment"
    stream["sockopt"] = sockopt

    outbound["streamSettings"] = stream

    # Mux (only when enabled and not using xtls-rprx-vision)
    if settings.get("mux_enabled") and not cfg.get("flow"):
        outbound["mux"] = {
            "enabled": True,
            "concurrency": int(settings.get("mux_concurrency") or 8),
        }

    return outbound


def build_xray_config(
    cfg: dict[str, Any],
    settings: dict[str, Any],
    routing_rules: list[dict[str, Any]] | None = None,
    xray_dir: Path | None = None,
    socks_port: int | None = None,
    http_port: int | None = None,
    api_port: int = 10085,
    disable_geo: bool = False,
) -> dict[str, Any]:
    """Generate a complete Xray-core JSON config."""
    listen = "0.0.0.0" if settings.get("allow_lan") else "127.0.0.1"
    sp = int(socks_port if socks_port is not None else settings.get("socks_port", 10808))
    hp = int(http_port if http_port is not None else settings.get("http_port", 10809))
    sniff_enabled = bool(settings.get("sniffing_enabled", True))
    use_fragment = bool(settings.get("fragment_enabled", False)) and str(cfg.get("protocol", "")).lower() not in ("wireguard", "socks")

    sniffing = {
        "enabled": sniff_enabled,
        "destOverride": ["http", "tls", "quic"],
        "routeOnly": False,
    }

    inbounds: list[dict[str, Any]] = [
        {
            "tag": "socks-in",
            "listen": listen,
            "port": sp,
            "protocol": "socks",
            "settings": {"auth": "noauth", "udp": True, "userLevel": 0},
            "sniffing": sniffing,
        },
        {
            "tag": "http-in",
            "listen": listen,
            "port": hp,
            "protocol": "http",
            "settings": {"allowTransparent": False, "userLevel": 0},
            "sniffing": sniffing,
        },
    ]
    if api_port:
        inbounds.append({
            "tag": "api-in",
            "listen": "127.0.0.1",
            "port": api_port,
            "protocol": "dokodemo-door",
            "settings": {"address": "127.0.0.1"},
        })

    proxy_ob = build_xray_outbound(cfg, settings, tag="proxy", use_fragment=use_fragment)
    outbounds: list[dict[str, Any]] = [
        proxy_ob,
        {
            "tag": "direct",
            "protocol": "freedom",
            "settings": {},
            "streamSettings": {
                "sockopt": {
                    "domainStrategy": "UseIPv4",
                    "tcpNoDelay": True,
                    "tcpKeepAliveInterval": 15,
                    "tcpKeepAliveIdle": 45,
                }
            },
        },
        {"tag": "block", "protocol": "blackhole", "settings": {"response": {"type": "http"}}},
    ]

    if use_fragment:
        outbounds.append({
            "tag": "fragment",
            "protocol": "freedom",
            "settings": {
                "fragment": {
                    "packets": str(settings.get("fragment_packets") or "tlshello"),
                    "length": str(settings.get("fragment_length") or "10-30"),
                    "interval": str(settings.get("fragment_interval") or "10-20"),
                },
            },
            "streamSettings": {
                "sockopt": {"tcpNoDelay": True, "tcpKeepAliveInterval": 15, "tcpKeepAliveIdle": 45}
            },
        })

    # Routing rules — inspect exact protobuf codes inside geoip.dat & geosite.dat
    # so Xray NEVER crashes on missing/incompatible codes (e.g. upstream v2fly geosite.dat lacking 'IR') or truncated EOF!
    if disable_geo:
        geoip_codes, geosite_codes = set(), set()
    else:
        geoip_codes, geosite_codes = _inspect_geo_assets(xray_dir)

    def _valid_geosite_rule(expr: str) -> bool:
        if not expr.startswith("geosite:"):
            return True
        code = expr[8:].split("@", 1)[0].strip().upper()
        return bool(code and code in geosite_codes)

    def _valid_geoip_rule(expr: str) -> bool:
        if not expr.startswith("geoip:"):
            return True
        code = expr[6:].strip().upper()
        return bool(code and code in geoip_codes)

    rules: list[dict[str, Any]] = []
    if api_port:
        rules.append({"type": "field", "inboundTag": ["api-in"], "outboundTag": "api"})

    # Custom user rules (highest priority)
    for r in (routing_rules or []):
        if not r.get("enabled", True):
            continue
        rtype = str(r.get("rule_type", "domain")).lower()
        val = str(r.get("value", "")).strip()
        action = str(r.get("action", "proxy")).lower()
        if not val or action not in ("proxy", "direct", "block"):
            continue
        items = [x.strip() for x in val.split(",") if x.strip()]
        if rtype == "domain":
            valid = [x for x in items if _valid_geosite_rule(x)]
            if valid:
                rules.append({"type": "field", "domain": valid, "outboundTag": action})
        elif rtype == "ip":
            valid = [x for x in items if _valid_geoip_rule(x)]
            if valid:
                rules.append({"type": "field", "ip": valid, "outboundTag": action})
        elif rtype == "port":
            rules.append({"type": "field", "port": val, "outboundTag": action})

    # Ad block toggle (only if validated geosite.dat contains CATEGORY-ADS-ALL)
    if settings.get("adblock_enabled") and "CATEGORY-ADS-ALL" in geosite_codes:
        rules.append({"type": "field", "domain": ["geosite:category-ads-all"], "outboundTag": "block"})

    preset = str(settings.get("routing_preset", "bypass_iran")).lower()
    private_ips = [
        "127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12",
        "192.168.0.0/16", "169.254.0.0/16", "::1/128", "fc00::/7", "fe80::/10",
    ]
    if preset == "bypass_iran":
        ir_domains = ["regexp:\\.ir$", "domain:ir"] + [
            f"domain:{d}" for d in IRAN_DIRECT_DOMAINS if not d.endswith(".ir")
        ]
        if "IR" in geosite_codes:
            ir_domains.insert(0, "geosite:ir")
        elif "CATEGORY-IR" in geosite_codes:
            ir_domains.insert(0, "geosite:category-ir")
        if "PRIVATE" in geosite_codes:
            ir_domains.append("geosite:private")
        rules.append({"type": "field", "domain": ir_domains, "outboundTag": "direct"})
        ir_ips = list(private_ips)
        if "IR" in geoip_codes:
            ir_ips.insert(0, "geoip:ir")
        if "PRIVATE" in geoip_codes:
            ir_ips.append("geoip:private")
        rules.append({"type": "field", "ip": ir_ips, "outboundTag": "direct"})
    elif preset == "bypass_lan":
        lan_ips = ["geoip:private"] if "PRIVATE" in geoip_codes else private_ips
        rules.append({"type": "field", "ip": lan_ips, "outboundTag": "direct"})
    elif preset == "direct":
        rules.append({"type": "field", "port": "0-65535", "outboundTag": "direct"})

    # Default catch-all -> proxy
    if preset != "direct":
        rules.append({"type": "field", "port": "0-65535", "outboundTag": "proxy"})

    remote_dns = str(settings.get("remote_dns") or "1.1.1.1")
    direct_dns = str(settings.get("direct_dns") or "8.8.8.8")
    dns_servers: list[Any] = [remote_dns, direct_dns, "localhost"]

    # High-stability connection timeouts & larger throughput buffer (512KB)
    level0: dict[str, Any] = {
        "handshake": 10,
        "connIdle": 300,
        "uplinkOnly": 3,
        "downlinkOnly": 5,
        "bufferSize": 512,
    }
    if api_port:
        level0["statsUserUplink"] = True
        level0["statsUserDownlink"] = True

    doc: dict[str, Any] = {
        "log": {"loglevel": str(settings.get("log_level") or "warning")},
        "dns": {
            "servers": dns_servers,
            "queryStrategy": "UseIPv4",
            "disableCache": False,
        },
        "inbounds": inbounds,
        "outbounds": outbounds,
        "routing": {
            # Use AsIs so proxied domains are resolved remotely by the proxy server,
            # preventing local ISP DNS poisoning (e.g. 10.10.34.35 matching geoip:private -> direct)!
            "domainStrategy": "AsIs",
            "rules": rules,
        },
        "policy": {
            "levels": {"0": level0},
        },
    }
    if api_port:
        doc["stats"] = {}
        doc["api"] = {"tag": "api", "services": ["StatsService"]}
        doc["policy"]["system"] = {
            "statsInboundUplink": True,
            "statsInboundDownlink": True,
            "statsOutboundUplink": True,
            "statsOutboundDownlink": True,
        }
    return doc


# ===========================================================================
# SING-BOX CONFIG BUILDER
# ===========================================================================

def _parse_singbox_dns_server(
    raw_addr: str,
    tag: str,
    detour: str | None = None,
    prefer_tcp: bool = False,
) -> dict[str, Any]:
    """Convert a DNS string (IP, udp://, tcp://, tls://, https://) into sing-box 1.12–1.14+ typed DNS format.

    When prefer_tcp=True (used for remote DNS over proxy), plain IPs default to TCP port 53
    so DNS resolution works reliably even on proxies that do not forward UDP (WS/gRPC/CDN/etc.).
    """
    s = (raw_addr or "").strip()
    if not s or s.lower() in ("local", "system"):
        return {"type": "local", "tag": tag}

    if "://" in s:
        p = urlparse(s)
        scheme = p.scheme.lower()
        host = p.hostname or "1.1.1.1"
        if scheme == "https":
            srv: dict[str, Any] = {
                "type": "https",
                "tag": tag,
                "server": host,
                "server_port": p.port or 443,
                "path": p.path or "/dns-query",
            }
        elif scheme == "tls":
            srv = {"type": "tls", "tag": tag, "server": host, "server_port": p.port or 853}
        elif scheme == "tcp":
            srv = {"type": "tcp", "tag": tag, "server": host, "server_port": p.port or 53}
        else:
            srv = {"type": "udp", "tag": tag, "server": host, "server_port": p.port or 53}
        if not all(c in "0123456789.:" for c in host) and tag != "direct-dns":
            srv["domain_resolver"] = "direct-dns"
    else:
        host, port = s, 53
        if ":" in s and s.count(":") == 1:
            h, prt = s.split(":", 1)
            if prt.isdigit():
                host, port = h, int(prt)
        srv = {
            "type": "tcp" if prefer_tcp else "udp",
            "tag": tag,
            "server": host,
            "server_port": port,
        }

    if detour:
        srv["detour"] = detour
    return srv


def build_singbox_wireguard_endpoint(cfg: dict[str, Any], tag: str = "proxy") -> dict[str, Any]:
    """Build a sing-box 1.12–1.14+ WireGuard endpoint object."""
    extra = cfg.get("extra") if isinstance(cfg.get("extra"), dict) else {}
    local_addrs = [a.strip() for a in str(extra.get("local_address", "172.16.0.2/32")).split(",") if a.strip()]
    peer: dict[str, Any] = {
        "address": str(cfg.get("address", "")),
        "port": int(cfg.get("port") or 51820),
        "public_key": str(extra.get("public_key", "")),
        "allowed_ips": ["0.0.0.0/0", "::/0"],
    }
    if extra.get("preshared_key"):
        peer["pre_shared_key"] = str(extra["preshared_key"])
    if extra.get("reserved"):
        peer["reserved"] = extra["reserved"]
    return {
        "type": "wireguard",
        "tag": tag,
        "address": local_addrs,
        "private_key": str(extra.get("private_key") or cfg.get("password", "")),
        "mtu": int(extra.get("mtu") or 1280),
        "peers": [peer],
    }


def build_singbox_outbound(
    cfg: dict[str, Any],
    settings: dict[str, Any],
    tag: str = "proxy",
) -> dict[str, Any]:
    """Build a sing-box 1.12–1.14+ outbound dict from normalized config."""
    if cfg.get("raw_outbound") and isinstance(cfg["raw_outbound"], dict):
        raw = cfg["raw_outbound"]
        if "type" in raw and "server" in raw:
            ob = copy.deepcopy(raw)
            ob["tag"] = tag
            return ob

    proto = str(cfg.get("protocol", "vless")).lower()
    net = str(cfg.get("network") or "tcp").lower()
    if net in ("xhttp", "splithttp"):
        raise ValueError("xhttp transport is only supported by Xray-core")
    if proto == "wireguard":
        raise ValueError("wireguard uses sing-box endpoints, not legacy outbounds")

    address = str(cfg.get("address", ""))
    port = int(cfg.get("port") or 443)
    extra = cfg.get("extra") if isinstance(cfg.get("extra"), dict) else {}
    allow_insecure = bool(cfg.get("allow_insecure") or settings.get("allow_insecure", False))

    ob: dict[str, Any] = {
        "tag": tag,
        "server": address,
        "server_port": port,
        "connect_timeout": "10s",
        "udp_fragment": True,
    }
    if proto in ("vless", "vmess", "trojan", "shadowsocks", "socks"):
        ob["tcp_keep_alive"] = "30s"
        ob["tcp_keep_alive_interval"] = "15s"

    if proto == "vless":
        if not cfg.get("uuid"):
            raise ValueError("VLESS missing uuid")
        ob["type"] = "vless"
        ob["uuid"] = cfg.get("uuid", "")
        if cfg.get("flow"):
            ob["flow"] = cfg["flow"]
    elif proto == "vmess":
        if not cfg.get("uuid"):
            raise ValueError("VMess missing uuid")
        ob["type"] = "vmess"
        ob["uuid"] = cfg.get("uuid", "")
        ob["security"] = cfg.get("encryption") or "auto"
        ob["alter_id"] = int(cfg.get("alter_id") or 0)
    elif proto == "trojan":
        if not cfg.get("password"):
            raise ValueError("Trojan missing password")
        ob["type"] = "trojan"
        ob["password"] = cfg.get("password", "")
    elif proto == "shadowsocks":
        if not cfg.get("password"):
            raise ValueError("Shadowsocks missing password")
        ob["type"] = "shadowsocks"
        ob["method"] = cfg.get("method") or "aes-256-gcm"
        ob["password"] = cfg.get("password", "")
        return ob
    elif proto == "hysteria2":
        if not cfg.get("password"):
            raise ValueError("Hysteria2 missing password")
        ob["type"] = "hysteria2"
        ob["password"] = cfg.get("password", "")
        if extra.get("obfs"):
            ob["obfs"] = {
                "type": extra["obfs"],
                "password": extra.get("obfs_password", ""),
            }
        if extra.get("up_mbps"):
            ob["up_mbps"] = int(extra["up_mbps"])
        if extra.get("down_mbps"):
            ob["down_mbps"] = int(extra["down_mbps"])
    elif proto == "tuic":
        ob["type"] = "tuic"
        ob["uuid"] = cfg.get("uuid", "")
        ob["password"] = cfg.get("password", "")
        ob["congestion_control"] = extra.get("congestion_control", "bbr")
        ob["udp_relay_mode"] = extra.get("udp_relay_mode", "native")
        if extra.get("zero_rtt"):
            ob["zero_rtt_handshake"] = True
    elif proto == "anytls":
        if not cfg.get("password"):
            raise ValueError("AnyTLS missing password")
        ob["type"] = "anytls"
        ob["password"] = cfg.get("password", "")
    elif proto == "socks":
        ob["type"] = "socks"
        ob["version"] = "5"
        if cfg.get("uuid"):
            ob["username"] = cfg["uuid"]
            ob["password"] = cfg.get("password", "")
        return ob
    else:
        raise ValueError(f"Unsupported protocol for sing-box: {proto}")

    # TLS / Reality
    security = str(cfg.get("security") or "none").lower()
    if security in ("tls", "reality") or proto in ("hysteria2", "tuic", "anytls"):
        tls_obj: dict[str, Any] = {
            "enabled": True,
            "server_name": cfg.get("sni") or cfg.get("host") or address,
            "insecure": allow_insecure,
        }
        alpn_list = _split_alpn(cfg.get("alpn", ""))
        if alpn_list:
            tls_obj["alpn"] = alpn_list
        if cfg.get("fingerprint") and proto not in ("hysteria2", "tuic"):
            tls_obj["utls"] = {"enabled": True, "fingerprint": cfg["fingerprint"]}
        if security == "reality":
            tls_obj["utls"] = {"enabled": True, "fingerprint": cfg.get("fingerprint") or "chrome"}
            tls_obj["reality"] = {
                "enabled": True,
                "public_key": cfg.get("pbk") or "",
                "short_id": cfg.get("sid") or "",
            }
        ob["tls"] = tls_obj

    # Transport
    if proto in ("vless", "vmess", "trojan"):
        if net == "ws":
            tr: dict[str, Any] = {"type": "ws", "path": cfg.get("path") or "/"}
            if cfg.get("host"):
                tr["headers"] = {"Host": cfg["host"]}
            ob["transport"] = tr
        elif net == "grpc":
            ob["transport"] = {
                "type": "grpc",
                "service_name": cfg.get("service_name") or cfg.get("path") or "",
                "idle_timeout": "15s",
                "ping_timeout": "15s",
            }
        elif net == "httpupgrade":
            tr = {"type": "httpupgrade", "path": cfg.get("path") or "/"}
            if cfg.get("host"):
                tr["host"] = cfg["host"]
            ob["transport"] = tr
        elif net == "h2":
            tr = {"type": "http", "path": cfg.get("path") or "/"}
            if cfg.get("host"):
                tr["host"] = [h.strip() for h in cfg["host"].split(",") if h.strip()]
            ob["transport"] = tr

    return ob


def build_singbox_config(
    cfg: dict[str, Any],
    settings: dict[str, Any],
    routing_rules: list[dict[str, Any]] | None = None,
    auto_group: list[dict[str, Any]] | None = None,
    clash_api_port: int = 9090,
) -> dict[str, Any]:
    """Generate a modern sing-box 1.12–1.14+ JSON config (Single node, WireGuard endpoint, Auto URL-Test, Mixed & TUN)."""
    listen = "0.0.0.0" if settings.get("allow_lan") else "127.0.0.1"
    http_port = int(settings.get("http_port", 10809))
    socks_port = int(settings.get("socks_port", 10808))
    proxy_mode = str(settings.get("proxy_mode", "system")).lower()

    inbounds: list[dict[str, Any]] = [
        {
            "type": "mixed",
            "tag": "mixed-in",
            "listen": listen,
            "listen_port": http_port,
        }
    ]
    if socks_port != http_port:
        inbounds.append({
            "type": "socks",
            "tag": "socks-in",
            "listen": listen,
            "listen_port": socks_port,
        })

    if proxy_mode == "tun":
        mtu_val = int(settings.get("tun_mtu") or 1400)
        if mtu_val > 4000:
            mtu_val = 1400  # Avoid fragmentation drops on Windows/Iran LTE & PPPoE ISPs
        if cfg.get("builtin_mode") and mtu_val > 1280:
            mtu_val = 1280  # Prevent double-encapsulated packet blackholes on Asiatech/TCI ADSL PPPoE
        exclude_addrs = [
            "127.0.0.0/8",
            "10.0.0.0/8",
            "172.16.0.0/12",
            "192.168.0.0/16",
        ]
        if cfg.get("builtin_mode"):
            exclude_addrs.extend([
                "162.159.192.0/21",
                "188.114.96.0/22",
                "162.159.137.105/32",
                "162.159.138.105/32",
                "104.18.0.6/32",
            ])
        inbounds.append({
            "type": "tun",
            "tag": "tun-in",
            "interface_name": "HidiRayTun",
            "address": ["172.19.0.1/30"],
            "mtu": mtu_val,
            "auto_route": True,
            "strict_route": bool(settings.get("tun_strict_route", True)),
            "stack": str(settings.get("tun_stack") or "mixed"),
            "endpoint_independent_nat": True,
            "udp_timeout": "5m",
            "route_exclude_address": exclude_addrs,
        })

    endpoints: list[dict[str, Any]] = []
    outbounds: list[dict[str, Any]] = []

    if auto_group and len(auto_group) > 1:
        node_tags: list[str] = []
        for idx, item in enumerate(auto_group[:40]):
            t = f"node-{idx}-{item.get('id', idx)}"
            try:
                if str(item.get("protocol", "")).lower() == "wireguard":
                    endpoints.append(build_singbox_wireguard_endpoint(item, tag=t))
                    node_tags.append(t)
                else:
                    node_ob = build_singbox_outbound(item, settings, tag=t)
                    outbounds.append(node_ob)
                    node_tags.append(t)
            except Exception:
                continue
        if len(node_tags) > 1:
            outbounds.insert(0, {
                "type": "urltest",
                "tag": "proxy",
                "outbounds": node_tags,
                "url": str(settings.get("test_url") or "https://www.gstatic.com/generate_204"),
                "interval": "5m",
                "tolerance": 180,
                "idle_timeout": "30m",
                "interrupt_exist_connections": False,
            })
        elif len(node_tags) == 1:
            # Rename the lone node to 'proxy'
            if outbounds:
                outbounds[0]["tag"] = "proxy"
            elif endpoints:
                endpoints[0]["tag"] = "proxy"
        else:
            if str(cfg.get("protocol", "")).lower() == "wireguard":
                endpoints.append(build_singbox_wireguard_endpoint(cfg, tag="proxy"))
            else:
                outbounds.insert(0, build_singbox_outbound(cfg, settings, tag="proxy"))
    else:
        if str(cfg.get("protocol", "")).lower() == "wireguard":
            endpoints.append(build_singbox_wireguard_endpoint(cfg, tag="proxy"))
        else:
            outbounds.append(build_singbox_outbound(cfg, settings, tag="proxy"))

    outbounds.append({
        "type": "direct",
        "tag": "direct",
        "connect_timeout": "10s",
        "tcp_keep_alive": "30s",
    })

    # Routing rules (sing-box 1.12–1.14+ rule-actions compatible)
    sb_rules: list[dict[str, Any]] = [
        {"action": "sniff"},
        {"protocol": "dns", "action": "hijack-dns"},
        {"ip_is_private": True, "outbound": "direct"},
    ]
    # In TUN mode, reject UDP QUIC (HTTP/3) so browsers immediately use reliable HTTPS/TCP
    # instead of hanging when the proxy server drops UDP 443 (very common on WS/gRPC/CDN nodes).
    if proxy_mode == "tun":
        sb_rules.append({"protocol": "quic", "action": "reject"})

    app_rule_active = False
    if proxy_mode == "tun":
        # Always bypass HidiRay's own direct ping sockets, temporary test cores & built-in helpers
        # so TCP Ping and Real Delay tests NEVER loop back into HidiRayTun while connected!
        # (Traffic sent explicitly to 127.0.0.1:http_port stays loopback and still goes through the VPN.)
        sb_rules.append({
            "process_name": [
                "HidiRay.exe",
                "xray.exe",
                "aether.exe",
                "psiphon-tunnel-core.exe",
                "usque.exe",
                "warp-plus.exe",
            ],
            "outbound": "direct",
        })
        app_rule_active = True
    direct_custom_suffixes: list[str] = []

    for r in (routing_rules or []):
        if not r.get("enabled", True):
            continue
        rtype = str(r.get("rule_type", "domain")).lower()
        val = str(r.get("value", "")).strip()
        action = str(r.get("action", "proxy")).lower()
        if not val or action not in ("proxy", "direct", "block"):
            continue
        items = [x.strip() for x in val.split(",") if x.strip()]
        rule_obj: dict[str, Any] = {"action": "reject"} if action == "block" else {"outbound": action}
        if rtype == "app":
            proc_names: list[str] = []
            proc_paths: list[str] = []
            for it in items:
                if "\\" in it or "/" in it:
                    proc_paths.append(it)
                else:
                    proc_names.append(it)
            if proc_names:
                app_rule_active = True
                r_name = dict(rule_obj)
                r_name["process_name"] = proc_names
                sb_rules.append(r_name)
            if proc_paths:
                app_rule_active = True
                r_path = dict(rule_obj)
                r_path["process_path"] = proc_paths
                sb_rules.append(r_path)
        elif rtype == "domain":
            suffixes, fulls, keywords = [], [], []
            for it in items:
                if it.startswith("full:"):
                    fulls.append(it[5:])
                elif it.startswith("keyword:"):
                    keywords.append(it[8:])
                elif it.startswith("domain:"):
                    suffixes.append(it[7:])
                elif not it.startswith("geosite:"):
                    suffixes.append(it)
            if suffixes:
                rule_obj["domain_suffix"] = suffixes
                if action == "direct":
                    direct_custom_suffixes.extend(suffixes)
            if fulls:
                rule_obj["domain"] = fulls
            if keywords:
                rule_obj["domain_keyword"] = keywords
            if any(k in rule_obj for k in ("domain_suffix", "domain", "domain_keyword")):
                sb_rules.append(rule_obj)
        elif rtype == "ip":
            cidrs = [x for x in items if not x.startswith("geoip:")]
            if cidrs:
                rule_obj["ip_cidr"] = cidrs
                sb_rules.append(rule_obj)
        elif rtype == "port":
            ports = [int(p) for p in items if p.isdigit()]
            if ports:
                rule_obj["port"] = ports
                sb_rules.append(rule_obj)

    preset = str(settings.get("routing_preset", "bypass_iran")).lower()
    sb_iran_suffixes = [".ir"] + [d for d in IRAN_DIRECT_DOMAINS if not d.endswith(".ir")]
    if preset == "bypass_iran":
        sb_rules.append({
            "domain_suffix": sb_iran_suffixes,
            "outbound": "direct",
        })

    final_outbound = "direct" if preset == "direct" else "proxy"

    # Remote DNS: default to TCP port 53 over proxy so DNS NEVER fails on TCP-only/WS/gRPC/CDN proxies!
    remote_dns_srv = _parse_singbox_dns_server(
        str(settings.get("remote_dns") or "1.1.1.1"),
        tag="remote",
        detour="proxy",
        prefer_tcp=True,
    )
    # Direct DNS: in TUN mode, NEVER use OS 'local' resolver (causes Windows strict_route DNS deadlock!).
    # A direct UDP IP bound via auto_detect_interface bypasses TUN directly out of the physical NIC.
    direct_dns_raw = str(settings.get("direct_dns") or "8.8.8.8").strip()
    if proxy_mode == "tun" and direct_dns_raw.lower() in ("", "local", "system"):
        direct_dns_raw = "8.8.8.8"
    direct_dns_srv = _parse_singbox_dns_server(direct_dns_raw, tag="direct-dns", prefer_tcp=False)

    dns_servers = [remote_dns_srv, direct_dns_srv]
    default_resolver = "direct-dns"

    dns_rules: list[dict[str, Any]] = []
    if direct_custom_suffixes:
        dns_rules.append({
            "domain_suffix": list(dict.fromkeys(direct_custom_suffixes)),
            "server": default_resolver,
        })
    if preset == "bypass_iran":
        dns_rules.append({
            "domain_suffix": sb_iran_suffixes,
            "server": default_resolver,
        })

    sb_lvl = str(settings.get("log_level") or "warn").lower()
    if sb_lvl == "warning":
        sb_lvl = "warn"
    elif sb_lvl == "none":
        sb_lvl = "fatal"

    dns_obj: dict[str, Any] = {
        "servers": dns_servers,
        "rules": dns_rules,
        "final": "remote" if final_outbound == "proxy" else default_resolver,
        "strategy": "ipv4_only" if proxy_mode == "tun" else "prefer_ipv4",
        "cache_capacity": 4096,
    }

    route_obj: dict[str, Any] = {
        "auto_detect_interface": True,
        "default_domain_resolver": default_resolver,
        "rules": sb_rules,
        "final": final_outbound,
    }
    if app_rule_active:
        route_obj["find_process"] = True

    doc: dict[str, Any] = {
        "log": {"level": sb_lvl, "timestamp": True},
        "dns": dns_obj,
        "inbounds": inbounds,
        "outbounds": outbounds,
        "route": route_obj,
    }
    if endpoints:
        doc["endpoints"] = endpoints
    if clash_api_port:
        doc["experimental"] = {
            "clash_api": {
                "external_controller": f"127.0.0.1:{clash_api_port}",
            }
        }
    return doc


def pretty_json(obj: dict[str, Any]) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)
