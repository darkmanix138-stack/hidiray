"""Advanced Ping Testing (TCP + Multi-Probe Real Delay), GeoIP Flag Resolution, and Real Download/Upload Speed Test."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import ipaddress
import json
import os
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable

from backend.config_builder import (
    build_singbox_outbound,
    build_singbox_wireguard_endpoint,
    build_xray_outbound,
)
from backend.parsers import guess_country_code


def _find_free_ports(count: int) -> list[int]:
    ports: list[int] = []
    sockets: list[socket.socket] = []
    try:
        for _ in range(count):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind(("127.0.0.1", 0))
            ports.append(s.getsockname()[1])
            sockets.append(s)
    finally:
        for s in sockets:
            s.close()
    return ports


def _wait_for_port(port: int, proc: subprocess.Popen, timeout: float = 3.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.15):
                return True
        except OSError:
            time.sleep(0.08)
    return False


# ---------------------------------------------------------------------------
# 1. Upgraded TCP Ping (Physical NIC IP_UNICAST_IF bypass for TUN + Real RTT)
# ---------------------------------------------------------------------------

_IP_UNICAST_IF = 31  # WinSock IPPROTO_IP option to bind socket to physical NIC, bypassing TUN!


def _get_physical_if_index() -> int:
    """Return the Windows IPv4 interface index of the real physical/PPPoE default NIC (skipping HidiRayTun & loopback)."""
    if sys.platform != "win32":
        return 0
    try:
        iphlpapi = ctypes.WinDLL("iphlpapi")

        # 1. Identify HidiRayTun (172.19.x.x) and loopback (127.x.x.x) interface indices via GetIpAddrTable
        class MIB_IPADDRROW(ctypes.Structure):
            _fields_ = [
                ("dwAddr", wintypes.DWORD),
                ("dwIndex", wintypes.DWORD),
                ("dwMask", wintypes.DWORD),
                ("dwBCastAddr", wintypes.DWORD),
                ("dwReasmSize", wintypes.DWORD),
                ("unused1", wintypes.WORD),
                ("wType", wintypes.WORD),
            ]

        excluded_if: set[int] = set()
        asz = wintypes.DWORD(0)
        iphlpapi.GetIpAddrTable(None, ctypes.byref(asz), False)
        if asz.value:
            abuf = ctypes.create_string_buffer(asz.value)
            if iphlpapi.GetIpAddrTable(abuf, ctypes.byref(asz), False) == 0:
                anum = struct.unpack_from("<I", abuf.raw, 0)[0]
                arow_sz = ctypes.sizeof(MIB_IPADDRROW)
                for i in range(anum):
                    off = 4 + i * arow_sz
                    if off + arow_sz > len(abuf.raw):
                        break
                    arow = MIB_IPADDRROW.from_buffer_copy(abuf.raw, off)
                    ip_s = socket.inet_ntoa(struct.pack("<I", arow.dwAddr))
                    if ip_s.startswith(("172.19.", "127.")):
                        excluded_if.add(int(arow.dwIndex))

        class MIB_IPFORWARDROW(ctypes.Structure):
            _fields_ = [
                ("dwForwardDest", wintypes.DWORD),
                ("dwForwardMask", wintypes.DWORD),
                ("dwForwardPolicy", wintypes.DWORD),
                ("dwForwardNextHop", wintypes.DWORD),
                ("dwForwardIfIndex", wintypes.DWORD),
                ("dwForwardType", wintypes.DWORD),
                ("dwForwardProto", wintypes.DWORD),
                ("dwForwardAge", wintypes.DWORD),
                ("dwForwardNextHopAS", wintypes.DWORD),
                ("dwForwardMetric1", wintypes.DWORD),
                ("dwForwardMetric2", wintypes.DWORD),
                ("dwForwardMetric3", wintypes.DWORD),
                ("dwForwardMetric4", wintypes.DWORD),
                ("dwForwardMetric5", wintypes.DWORD),
            ]

        size = wintypes.DWORD(0)
        iphlpapi.GetIpForwardTable(None, ctypes.byref(size), False)
        if not size.value:
            return 0
        buf = ctypes.create_string_buffer(size.value)
        if iphlpapi.GetIpForwardTable(buf, ctypes.byref(size), False) != 0:
            return 0
        num = struct.unpack_from("<I", buf.raw, 0)[0]
        row_sz = ctypes.sizeof(MIB_IPFORWARDROW)
        candidates: list[tuple[int, int, int]] = []
        for i in range(num):
            off = 4 + i * row_sz
            if off + row_sz > len(buf.raw):
                break
            row = MIB_IPFORWARDROW.from_buffer_copy(buf.raw, off)
            if row.dwForwardDest == 0 and row.dwForwardMask == 0:
                if_i = int(row.dwForwardIfIndex)
                nh = socket.inet_ntoa(struct.pack("<I", row.dwForwardNextHop))
                if if_i in excluded_if or nh.startswith("172.19."):
                    continue
                # Prefer non-zero gateway first, while STILL keeping PPPoE ADSL on-link (0.0.0.0) gateways!
                prio = 0 if nh != "0.0.0.0" else 1
                candidates.append((prio, int(row.dwForwardMetric1), if_i))
        candidates.sort()
        return candidates[0][2] if candidates else 0
    except Exception:
        return 0


def _is_non_local_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
        return not (ip.is_loopback or ip.is_private or ip.is_link_local)
    except Exception:
        return True


def _tls_probe_rtt(sock: socket.socket, server_name: str, timeout: float) -> int:
    """Fallback application-layer TLS handshake RTT when TUN intercepts TCP SYN-ACK locally."""
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        sock.settimeout(timeout)
        sni = server_name if server_name and not _is_ip_literal(server_name) else None
        start = time.perf_counter()
        with ctx.wrap_socket(sock, server_hostname=sni) as tls_sock:
            elapsed = max(1, int((time.perf_counter() - start) * 1000))
            return elapsed
    except ssl.SSLError:
        # Even a TLS alert / cert mismatch came from the real remote server — measure real round-trip!
        elapsed = max(1, int((time.perf_counter() - start) * 1000))
        return elapsed if elapsed > 3 else -1
    except Exception:
        return -1


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except Exception:
        return False


def test_tcp_ping(
    host: str,
    port: int,
    timeout: float = 2.8,
    samples: int = 2,
    tun_active: bool = False,
    phys_if_index: int | None = None,
    fallback_ip: str = "",
    sni_hint: str = "",
) -> int:
    """Resolve DNS separately and measure accurate TCP connect RTT in ms (best of samples), or -1.

    When Windows TUN mode is active, binds the probe socket to the physical NIC via IP_UNICAST_IF
    with graceful fallback (and cached resolved_ip fallback for Iran .ir relay domains), ensuring
    pings stay consistent both before and after connecting!
    """
    if not host or not port:
        return -1
    infos = []
    try:
        # Prefer IPv4 when TUN is active so IP_UNICAST_IF applies cleanly
        fam_hint = socket.AF_INET if tun_active else 0
        infos = socket.getaddrinfo(host, int(port), family=fam_hint, type=socket.SOCK_STREAM)
        if not infos and fam_hint:
            infos = socket.getaddrinfo(host, int(port), type=socket.SOCK_STREAM)
    except Exception:
        infos = []
    if not infos and fallback_ip:
        try:
            infos = socket.getaddrinfo(fallback_ip, int(port), type=socket.SOCK_STREAM)
        except Exception:
            infos = []
    if not infos:
        return -1
    if_idx = phys_if_index if phys_if_index is not None else (_get_physical_if_index() if tun_active else 0)
    tls_name = (sni_hint or "").strip() or host

    def _single_probe(info: tuple[Any, ...], use_phys: bool, probe_timeout: float) -> int:
        family, socktype, proto, _, sockaddr = info
        target_ip = str(sockaddr[0]) if sockaddr else ""
        sock = socket.socket(family, socktype, proto)
        sock.settimeout(probe_timeout)
        bound_phys = False
        if use_phys and tun_active and if_idx and family == socket.AF_INET:
            try:
                sock.setsockopt(socket.IPPROTO_IP, _IP_UNICAST_IF, socket.htonl(if_idx))
                bound_phys = True
            except OSError:
                bound_phys = False
        start = time.perf_counter()
        try:
            sock.connect(sockaddr)
            elapsed = max(1, int((time.perf_counter() - start) * 1000))
            # Guard against fake 1ms local TUN SYN-ACK only when physical NIC bypass was unavailable
            if tun_active and not bound_phys and elapsed <= 3 and _is_non_local_ip(target_ip):
                tls_ms = _tls_probe_rtt(sock, tls_name, timeout=min(probe_timeout, 2.5))
                if tls_ms > 0:
                    return tls_ms
                return -2  # Signal fake local TUN SYN-ACK
            return elapsed
        except (ConnectionRefusedError, ConnectionResetError):
            return -3  # Hard refuse — do not waste retries
        except Exception:
            return -1
        finally:
            try:
                sock.close()
            except Exception:
                pass

    best_ms = -1
    total_attempts = max(1, samples)
    for attempt in range(total_attempts):
        # On a transient failure, retry (rotating to a secondary DNS IP if available) so jittery ADSL lines don't falsely return -1
        info = infos[attempt % len(infos)] if (attempt > 0 and best_ms == -1 and len(infos) > 1) else infos[0]
        pt = timeout if (attempt == 0 or best_ms > 0) else min(timeout, 2.0)
        ms = _single_probe(info, use_phys=True, probe_timeout=pt)
        # If IP_UNICAST_IF failed on PPPoE/strict_route, gracefully retry without binding (HidiRay.exe is direct-bypassed in TUN!)
        if ms == -1 and tun_active and if_idx:
            ms = _single_probe(info, use_phys=False, probe_timeout=min(pt, 2.0))
        if ms > 0:
            if best_ms == -1 or ms < best_ms:
                best_ms = ms
        elif ms in (-2, -3):
            break
    return best_ms


def batch_tcp_ping(
    configs: list[dict[str, Any]],
    timeout: float = 2.8,
    max_workers: int = 28,
    on_result: Callable[[int, int], None] | None = None,
    tun_active: bool = False,
) -> dict[int, int]:
    """Run fast concurrent TCP ping across configs. Returns {config_id: ping_ms}."""
    results: dict[int, int] = {}
    if not configs:
        return results
    phys_idx = _get_physical_if_index() if tun_active else 0
    with ThreadPoolExecutor(max_workers=min(max_workers, max(1, len(configs)))) as pool:
        futs = {
            pool.submit(
                test_tcp_ping,
                str(c.get("address", "")),
                int(c.get("port") or 443),
                timeout,
                2,
                tun_active,
                phys_idx,
                str(c.get("resolved_ip") or ""),
                str(c.get("sni") or ""),
            ): int(c["id"])
            for c in configs
            if c.get("id") is not None
        }
        for fut in as_completed(futs):
            cid = futs[fut]
            try:
                ms = fut.result()
            except Exception:
                ms = -1
            results[cid] = ms
            if on_result:
                on_result(cid, ms)
    return results


# ---------------------------------------------------------------------------
# 2. Upgraded Real End-to-End Proxy Delay (Warm-up + Steady-State RTT)
# ---------------------------------------------------------------------------

def _http_via_local_proxy(port: int, url: str, timeout: float = 5.5, probes: int = 2) -> int:
    """Measure real HTTPS round-trip latency through a local HTTP proxy port.

    Runs up to `probes` quick requests (2nd probe measures warm-tunnel latency like Hiddify/v2rayN)
    and returns the lowest valid RTT in ms, or -1 on failure.
    """
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({
            "http": f"http://127.0.0.1:{port}",
            "https": f"http://127.0.0.1:{port}",
        }),
        urllib.request.HTTPSHandler(context=ctx),
    )

    best = -1
    for i in range(max(1, probes)):
        req = urllib.request.Request(url, headers={"User-Agent": "HidiRay/1.0", "Connection": "keep-alive"})
        start = time.perf_counter()
        try:
            with opener.open(req, timeout=timeout) as resp:
                if 200 <= resp.status < 400:
                    ms = max(1, int((time.perf_counter() - start) * 1000))
                    if best == -1 or ms < best:
                        best = ms
                else:
                    if i == 0:
                        return -1
        except Exception:
            if best == -1:
                return -1
            break
    return best


def test_active_delay(http_port: int, test_url: str = "https://www.gstatic.com/generate_204", timeout: float = 5.0) -> int:
    """Measure accurate real HTTPS/HTTP latency through the currently active local proxy using fast parallel probes."""
    primary_urls: list[str] = []
    for u in (test_url, "https://cp.cloudflare.com/generate_204", "https://www.gstatic.com/generate_204"):
        if u and u not in primary_urls:
            primary_urls.append(u)
        if len(primary_urls) >= 2:
            break

    probe_t = min(float(timeout), 4.5)
    best_ms = -1
    best_url = ""
    pool = ThreadPoolExecutor(max_workers=len(primary_urls))
    try:
        futs = {
            pool.submit(_http_via_local_proxy, http_port, u, probe_t, 1): u
            for u in primary_urls
        }
        for fut in as_completed(futs):
            u = futs[fut]
            try:
                ms = fut.result()
            except Exception:
                ms = -1
            if ms > 0:
                best_ms = ms
                best_url = u
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    if best_ms > 0:
        # If the first probe paid a cold TLS/tunnel handshake penalty (>1100ms), take 1 quick warm-up sample
        if best_ms > 1100 and best_url:
            warm = _http_via_local_proxy(http_port, best_url, timeout=min(probe_t, 3.0), probes=1)
            if 0 < warm < best_ms:
                best_ms = warm
        return best_ms

    # Lightweight plain-HTTP fallback if both HTTPS probes failed
    return _http_via_local_proxy(
        http_port,
        "http://connectivitycheck.gstatic.com/generate_204",
        timeout=min(probe_t, 3.5),
        probes=1,
    )


def probe_builtin_gateways(tun_active: bool = False) -> dict[str, int]:
    """Quickly probe real TCP/TLS reachability from the user's current ISP to free-mode endpoints."""
    phys_idx = _get_physical_if_index() if tun_active else 0
    targets = {
        "masque1": [
            ("162.159.198.2", 443),
            ("162.159.199.2", 443),
            ("162.159.195.2", 443),
            ("162.159.198.2", 4443),
            ("188.114.96.3", 443),
        ],
        "masque2": [
            ("162.159.198.2", 8443),
            ("162.159.199.2", 443),
            ("162.159.193.10", 443),
            ("162.159.198.2", 443),
            ("188.114.98.3", 443),
        ],
        "gool": [
            ("162.159.192.1", 443),
            ("162.159.199.2", 443),
            ("162.159.198.2", 443),
            ("188.114.97.2", 443),
            ("188.114.96.3", 443),
        ],
        "psiphon": [
            ("104.16.132.229", 443),
            ("www.cloudflare.com", 443),
            ("github.com", 443),
            ("151.101.1.69", 443),
        ],
    }

    def _probe_group(pairs: list[tuple[str, int]]) -> int:
        best = -1
        for host, port in pairs:
            ms = test_tcp_ping(host, port, timeout=2.5, samples=1, tun_active=tun_active, phys_if_index=phys_idx)
            if ms > 0 and (best == -1 or ms < best):
                best = ms
                if ms < 350:
                    break
        return best

    out: dict[str, int] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {pool.submit(_probe_group, pairs): name for name, pairs in targets.items()}
        for fut in as_completed(futs):
            name = futs[fut]
            try:
                out[name] = fut.result()
            except Exception:
                out[name] = -1
    return out


def check_connection_health(
    http_port: int | None = None,
    test_url: str = "https://www.gstatic.com/generate_204",
    tun_active: bool = False,
) -> dict[str, Any]:
    """Run a comprehensive real Ping & Health check (active tunnel Google/YouTube/IP + built-in gateway reachability)."""
    res: dict[str, Any] = {
        "ok": False,
        "healthy": False,
        "via_proxy": bool(http_port),
        "ping_ms": -1,
        "google_ms": -1,
        "youtube_ms": -1,
        "ip": "",
        "country_code": "",
        "country": "",
        "city": "",
        "isp": "",
        "builtin_pings": {},
    }

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_builtin = pool.submit(probe_builtin_gateways, tun_active)
        if http_port:
            f_google = pool.submit(_http_via_local_proxy, http_port, test_url, 9.0, 2)
            f_yt = pool.submit(_http_via_local_proxy, http_port, "https://www.youtube.com/generate_204", 9.0, 1)
            f_ip = pool.submit(check_external_ip, http_port, 9.0)

            g_ms = f_google.result()
            y_ms = f_yt.result()
            ip_info = f_ip.result()
            res["google_ms"] = g_ms
            res["youtube_ms"] = y_ms
            valid = [m for m in (g_ms, y_ms) if m > 0]
            res["ping_ms"] = min(valid) if valid else -1
            res["healthy"] = bool(valid)
            res["ok"] = bool(valid)
            if ip_info.get("ok"):
                res["ip"] = ip_info.get("ip", "")
                res["country_code"] = ip_info.get("country_code", "")
                res["country"] = ip_info.get("country", "")
                res["city"] = ip_info.get("city", "")
                res["isp"] = ip_info.get("isp", "")
        res["builtin_pings"] = f_builtin.result()
        if not http_port:
            valid_b = [m for m in res["builtin_pings"].values() if m > 0]
            res["ping_ms"] = min(valid_b) if valid_b else -1
            res["healthy"] = bool(valid_b)
            res["ok"] = True
    return res


def _run_batch_via_xray(
    configs: list[dict[str, Any]],
    xray_path: Path,
    settings: dict[str, Any],
    test_url: str,
    timeout: float,
    on_result: Callable[[int, int], None] | None,
) -> dict[int, int]:
    results: dict[int, int] = {}
    batch_size = 24
    use_frag = bool(settings.get("fragment_enabled", False))

    for i in range(0, len(configs), batch_size):
        chunk = configs[i : i + batch_size]
        inbounds = []
        outbounds = []
        rules = []
        port_map: dict[int, int] = {}
        ports = _find_free_ports(len(chunk))

        for idx, cfg in enumerate(chunk):
            cid = int(cfg["id"])
            tag_in = f"in-{idx}"
            tag_out = f"out-{idx}"
            proto = str(cfg.get("protocol", "")).lower()
            try:
                ob = build_xray_outbound(
                    cfg,
                    settings,
                    tag=tag_out,
                    use_fragment=(use_frag and proto not in ("wireguard", "socks")),
                )
            except Exception:
                results[cid] = -1
                if on_result:
                    on_result(cid, -1)
                continue
            inbounds.append({
                "tag": tag_in,
                "listen": "127.0.0.1",
                "port": ports[idx],
                "protocol": "http",
                "settings": {"allowTransparent": False},
            })
            outbounds.append(ob)
            rules.append({"type": "field", "inboundTag": [tag_in], "outboundTag": tag_out})
            port_map[cid] = ports[idx]

        if not inbounds:
            continue

        if use_frag:
            outbounds.append({
                "tag": "fragment",
                "protocol": "freedom",
                "settings": {
                    "fragment": {
                        "packets": str(settings.get("fragment_packets") or "tlshello"),
                        "length": str(settings.get("fragment_length") or "10-30"),
                        "interval": str(settings.get("fragment_interval") or "10-20"),
                    }
                },
                "streamSettings": {"sockopt": {"tcpNoDelay": True}},
            })

        doc = {
            "log": {"loglevel": "none"},
            "inbounds": inbounds,
            "outbounds": outbounds,
            "routing": {"domainStrategy": "AsIs", "rules": rules},
        }
        tmp_cfg = Path(tempfile.gettempdir()) / f"hidiray_test_xray_{int(time.time()*1000)}.json"
        proc = None
        try:
            tmp_cfg.write_text(json.dumps(doc), encoding="utf-8")
            proc = subprocess.Popen(
                [str(xray_path), "run", "-c", str(tmp_cfg)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            first_port = next(iter(port_map.values()))
            if not _wait_for_port(first_port, proc, timeout=3.0):
                raise RuntimeError("xray test instance failed to bind")

            with ThreadPoolExecutor(max_workers=min(16, len(port_map))) as pool:
                futs = {
                    pool.submit(_http_via_local_proxy, p, test_url, timeout, 2): cid
                    for cid, p in port_map.items()
                }
                for fut in as_completed(futs):
                    cid = futs[fut]
                    ms = fut.result()
                    results[cid] = ms
                    if on_result:
                        on_result(cid, ms)
        except Exception:
            for cid in port_map:
                results[cid] = -1
                if on_result:
                    on_result(cid, -1)
        finally:
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            tmp_cfg.unlink(missing_ok=True)
    return results


def _run_batch_via_singbox(
    configs: list[dict[str, Any]],
    sb_path: Path,
    settings: dict[str, Any],
    test_url: str,
    timeout: float,
    on_result: Callable[[int, int], None] | None,
) -> dict[int, int]:
    results: dict[int, int] = {}
    batch_size = 24
    for i in range(0, len(configs), batch_size):
        chunk = configs[i : i + batch_size]
        inbounds = []
        outbounds = []
        endpoints = []
        rules = []
        port_map: dict[int, int] = {}
        ports = _find_free_ports(len(chunk))

        for idx, cfg in enumerate(chunk):
            cid = int(cfg["id"])
            tag_in = f"in-{idx}"
            tag_out = f"out-{idx}"
            try:
                if str(cfg.get("protocol", "")).lower() == "wireguard":
                    endpoints.append(build_singbox_wireguard_endpoint(cfg, tag=tag_out))
                else:
                    outbounds.append(build_singbox_outbound(cfg, settings, tag=tag_out))
            except Exception:
                results[cid] = -1
                if on_result:
                    on_result(cid, -1)
                continue
            inbounds.append({
                "type": "http",
                "tag": tag_in,
                "listen": "127.0.0.1",
                "listen_port": ports[idx],
            })
            rules.append({"inbound": [tag_in], "outbound": tag_out})
            port_map[cid] = ports[idx]

        if not inbounds:
            continue

        outbounds.append({"type": "direct", "tag": "direct"})
        doc: dict[str, Any] = {
            "log": {"level": "error"},
            "dns": {"servers": [{"type": "local", "tag": "local"}]},
            "inbounds": inbounds,
            "outbounds": outbounds,
            "route": {"default_domain_resolver": "local", "rules": rules, "final": "direct"},
        }
        if endpoints:
            doc["endpoints"] = endpoints
        tmp_cfg = Path(tempfile.gettempdir()) / f"hidiray_test_sb_{int(time.time()*1000)}.json"
        proc = None
        try:
            tmp_cfg.write_text(json.dumps(doc), encoding="utf-8")
            proc = subprocess.Popen(
                [str(sb_path), "run", "-c", str(tmp_cfg)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            first_port = next(iter(port_map.values()))
            if not _wait_for_port(first_port, proc, timeout=3.0):
                raise RuntimeError("sing-box test instance failed to bind")

            with ThreadPoolExecutor(max_workers=min(16, len(port_map))) as pool:
                futs = {
                    pool.submit(_http_via_local_proxy, p, test_url, timeout, 2): cid
                    for cid, p in port_map.items()
                }
                for fut in as_completed(futs):
                    cid = futs[fut]
                    ms = fut.result()
                    results[cid] = ms
                    if on_result:
                        on_result(cid, ms)
        except Exception:
            for cid in port_map:
                results[cid] = -1
                if on_result:
                    on_result(cid, -1)
        finally:
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            tmp_cfg.unlink(missing_ok=True)
    return results


def batch_real_delay(
    configs: list[dict[str, Any]],
    xray_path: Path | None,
    singbox_path: Path | None,
    settings: dict[str, Any],
    test_url: str = "https://www.gstatic.com/generate_204",
    timeout: float = 5.5,
    on_result: Callable[[int, int], None] | None = None,
) -> dict[int, int]:
    """Run real end-to-end HTTPS URL-test through Xray-core / sing-box."""
    results: dict[int, int] = {}
    sb_list: list[dict[str, Any]] = []
    xray_list: list[dict[str, Any]] = []

    for c in configs:
        proto = str(c.get("protocol", "")).lower()
        if proto in ("hysteria2", "tuic") or not xray_path:
            if singbox_path:
                sb_list.append(c)
            else:
                cid = int(c["id"])
                results[cid] = -1
                if on_result:
                    on_result(cid, -1)
        else:
            xray_list.append(c)

    if xray_list and xray_path:
        results.update(_run_batch_via_xray(xray_list, xray_path, settings, test_url, timeout, on_result))
    if sb_list and singbox_path:
        results.update(_run_batch_via_singbox(sb_list, singbox_path, settings, test_url, timeout, on_result))
    return results


# ---------------------------------------------------------------------------
# 3. External IP + Batch Server IP Geo-Flag Resolver
# ---------------------------------------------------------------------------

def _make_opener(http_port: int | None = None) -> urllib.request.OpenerDirector:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    handlers: list[Any] = [urllib.request.HTTPSHandler(context=ctx)]
    if http_port:
        handlers.append(
            urllib.request.ProxyHandler({
                "http": f"http://127.0.0.1:{http_port}",
                "https": f"http://127.0.0.1:{http_port}",
            })
        )
    else:
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def check_external_ip(http_port: int | None = None, timeout: float = 8.0) -> dict[str, Any]:
    """Check current external IP, Country, ISO-2 country_code, City, and ISP."""
    opener = _make_opener(http_port)
    endpoints = [
        "https://ipwho.is/",
        "https://ipapi.co/json/",
        "http://ip-api.com/json/?fields=status,country,countryCode,city,isp,org,query",
    ]
    for url in endpoints:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "HidiRay/1.0"})
            with opener.open(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                ip = data.get("ip") or data.get("query") or ""
                if ip:
                    country = data.get("country") or data.get("country_name") or ""
                    code = str(data.get("country_code") or data.get("countryCode") or "").upper()
                    isp = (
                        (data.get("connection") or {}).get("isp")
                        if isinstance(data.get("connection"), dict)
                        else (data.get("org") or data.get("isp") or "")
                    )
                    city = data.get("city") or ""
                    return {
                        "ok": True,
                        "ip": ip,
                        "country": country,
                        "country_code": code,
                        "city": city,
                        "isp": isp,
                        "via_proxy": bool(http_port),
                    }
        except Exception:
            continue
    # Ultra-fast Cloudflare trace fallback (never rate-limited!)
    try:
        req = urllib.request.Request("https://www.cloudflare.com/cdn-cgi/trace", headers={"User-Agent": "HidiRay/2.3"})
        with opener.open(req, timeout=timeout) as resp:
            kv = dict(
                line.split("=", 1)
                for line in resp.read().decode("utf-8", errors="replace").splitlines()
                if "=" in line
            )
            if kv.get("ip"):
                return {
                    "ok": True,
                    "ip": kv.get("ip", ""),
                    "country": kv.get("loc", ""),
                    "country_code": str(kv.get("loc", "")).upper(),
                    "city": kv.get("colo", ""),
                    "isp": "Cloudflare",
                    "via_proxy": bool(http_port),
                }
    except Exception:
        pass
    return {"ok": False, "ip": "", "country": "", "country_code": "", "city": "", "isp": "", "via_proxy": bool(http_port)}


def _resolve_host_to_ip(host: str) -> str:
    h = (host or "").strip().strip("[]")
    if not h:
        return ""
    try:
        ipaddress.ip_address(h)
        return h
    except ValueError:
        pass
    try:
        return socket.gethostbyname(h)
    except Exception:
        return ""


def batch_resolve_geo(
    configs: list[dict[str, Any]],
    http_port: int | None = None,
    on_result: Callable[[int, str, str], None] | None = None,
) -> dict[int, dict[str, str]]:
    """Resolve server IPs and ISO-2 country codes in batches (up to 100 IPs per request)."""
    results: dict[int, dict[str, str]] = {}
    if not configs:
        return results

    # Step 1: Resolve hostnames concurrently
    host_to_ip: dict[str, str] = {}
    unique_hosts = list({str(c.get("address", "")).strip() for c in configs if c.get("address")})
    with ThreadPoolExecutor(max_workers=min(20, max(1, len(unique_hosts)))) as pool:
        futs = {pool.submit(_resolve_host_to_ip, h): h for h in unique_hosts}
        for fut in as_completed(futs):
            h = futs[fut]
            try:
                host_to_ip[h] = fut.result()
            except Exception:
                host_to_ip[h] = ""

    # Collect public IPs to query via GeoIP batch API
    public_ips: list[str] = []
    seen_ip: set[str] = set()
    for ip in host_to_ip.values():
        if not ip or ip in seen_ip:
            continue
        try:
            obj = ipaddress.ip_address(ip)
            if obj.is_private or obj.is_loopback or obj.is_reserved:
                continue
        except ValueError:
            continue
        seen_ip.add(ip)
        public_ips.append(ip)

    ip_to_cc: dict[str, str] = {}
    if public_ips:
        openers = [_make_opener(http_port)]
        if http_port:
            openers.append(_make_opener(None))
        for i in range(0, len(public_ips), 95):
            batch = public_ips[i : i + 95]
            payload = json.dumps([{"query": ip, "fields": "query,status,countryCode"} for ip in batch]).encode("utf-8")
            for op in openers:
                try:
                    req = urllib.request.Request(
                        "http://ip-api.com/batch",
                        data=payload,
                        headers={"Content-Type": "application/json", "User-Agent": "HidiRay/1.0"},
                        method="POST",
                    )
                    with op.open(req, timeout=8) as resp:
                        arr = json.loads(resp.read().decode("utf-8", errors="replace"))
                        if isinstance(arr, list):
                            for item in arr:
                                if item.get("status") == "success" and item.get("countryCode"):
                                    ip_to_cc[item["query"]] = str(item["countryCode"]).upper()
                            break
                except Exception:
                    continue

    # Map results back to configs (fallback to remark country keyword if offline)
    for c in configs:
        cid = int(c["id"])
        host = str(c.get("address", "")).strip()
        rip = host_to_ip.get(host, "")
        cc = ip_to_cc.get(rip, "") or str(c.get("country_code") or "").upper() or guess_country_code(str(c.get("name", "")))
        results[cid] = {"country_code": cc, "resolved_ip": rip}
        if on_result and (cc or rip):
            on_result(cid, cc, rip)
    return results


# ---------------------------------------------------------------------------
# 4. Real Download & Upload Speed Test (Cloudflare + Fallbacks, Live Streaming)
# ---------------------------------------------------------------------------

def run_speed_test(
    http_port: int | None,
    cancel_event: threading.Event,
    on_update: Callable[[dict[str, Any]], None],
    test_url: str = "https://www.gstatic.com/generate_204",
) -> dict[str, Any]:
    """Run real Ping/Jitter + Download (Mbps) + Upload (Mbps) speed test via active proxy (or direct)."""
    state: dict[str, Any] = {
        "running": True,
        "phase": "ping",       # ping | download | upload | done | cancelled | error
        "progress": 5,
        "ping_ms": 0,
        "jitter_ms": 0,
        "down_mbps": 0.0,
        "up_mbps": 0.0,
        "via_proxy": bool(http_port),
        "error": "",
    }
    on_update(dict(state))
    opener = _make_opener(http_port)

    try:
        # ---- Phase 1: Ping & Jitter (3 probes) ----
        samples: list[int] = []
        for idx in range(3):
            if cancel_event.is_set():
                state.update(running=False, phase="cancelled")
                on_update(dict(state))
                return state
            req = urllib.request.Request(test_url, headers={"User-Agent": "HidiRay/1.0"})
            t0 = time.perf_counter()
            try:
                with opener.open(req, timeout=6) as resp:
                    if 200 <= resp.status < 400:
                        samples.append(max(1, int((time.perf_counter() - t0) * 1000)))
            except Exception:
                pass
            state["progress"] = 8 + idx * 6
            if samples:
                state["ping_ms"] = int(sum(samples) / len(samples))
                if len(samples) >= 2:
                    diffs = [abs(samples[j] - samples[j - 1]) for j in range(1, len(samples))]
                    state["jitter_ms"] = int(sum(diffs) / len(diffs))
            on_update(dict(state))

        if not samples:
            raise RuntimeError("Network or proxy unreachable during latency probe")

        # ---- Phase 2: Download Speed Test (up to 15 MB or 6 seconds) ----
        state["phase"] = "download"
        state["progress"] = 25
        on_update(dict(state))

        dl_urls = [
            "https://speed.cloudflare.com/__down?bytes=15000000",
            "https://proof.ovh.net/files/10Mb.dat",
            "https://cachefly.cachefly.net/10mb.test",
        ]
        dl_ok = False
        max_dl_sec = 6.0
        for url in dl_urls:
            if cancel_event.is_set():
                state.update(running=False, phase="cancelled")
                on_update(dict(state))
                return state
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "HidiRay/1.0"})
                with opener.open(req, timeout=10) as resp:
                    total_bytes = 0
                    t_start = time.perf_counter()
                    last_emit = t_start
                    while not cancel_event.is_set():
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        total_bytes += len(chunk)
                        now = time.perf_counter()
                        elapsed = now - t_start
                        if now - last_emit >= 0.22:
                            mbps = round((total_bytes * 8) / max(0.05, elapsed) / 1_000_000, 2)
                            state["down_mbps"] = mbps
                            state["progress"] = min(62, 25 + int((elapsed / max_dl_sec) * 37))
                            on_update(dict(state))
                            last_emit = now
                        if elapsed >= max_dl_sec:
                            break
                    elapsed = max(0.05, time.perf_counter() - t_start)
                    if total_bytes > 16384:
                        state["down_mbps"] = round((total_bytes * 8) / elapsed / 1_000_000, 2)
                        dl_ok = True
                        break
            except Exception:
                continue

        if cancel_event.is_set():
            state.update(running=False, phase="cancelled")
            on_update(dict(state))
            return state
        if not dl_ok:
            raise RuntimeError("Download speed test failed")

        # ---- Phase 3: Upload Speed Test (multiple 512 KB chunks up to 5 seconds) ----
        state["phase"] = "upload"
        state["progress"] = 65
        on_update(dict(state))

        up_urls = [
            "https://speed.cloudflare.com/__up",
            "https://httpbin.org/post",
        ]
        chunk_payload = os.urandom(512 * 1024)  # 512 KB per upload burst
        max_up_sec = 5.0
        up_ok = False
        for url in up_urls:
            if cancel_event.is_set():
                state.update(running=False, phase="cancelled")
                on_update(dict(state))
                return state
            total_sent = 0
            t_start = time.perf_counter()
            try:
                for step in range(8):  # up to 4 MB
                    if cancel_event.is_set():
                        break
                    req = urllib.request.Request(
                        url,
                        data=chunk_payload,
                        headers={
                            "User-Agent": "HidiRay/1.0",
                            "Content-Type": "application/octet-stream",
                        },
                        method="POST",
                    )
                    with opener.open(req, timeout=10) as resp:
                        resp.read(1024)
                    total_sent += len(chunk_payload)
                    elapsed = max(0.05, time.perf_counter() - t_start)
                    state["up_mbps"] = round((total_sent * 8) / elapsed / 1_000_000, 2)
                    state["progress"] = min(98, 65 + int((min(elapsed, max_up_sec) / max_up_sec) * 33))
                    on_update(dict(state))
                    if elapsed >= max_up_sec:
                        break
                if total_sent > 0:
                    up_ok = True
                    break
            except Exception:
                continue

        if cancel_event.is_set():
            state.update(running=False, phase="cancelled")
            on_update(dict(state))
            return state

        state["running"] = False
        state["phase"] = "done"
        state["progress"] = 100
        if not up_ok:
            state["up_mbps"] = 0.0
        on_update(dict(state))
        return state

    except Exception as exc:
        state["running"] = False
        state["phase"] = "error"
        state["error"] = str(exc)
        on_update(dict(state))
        return state
