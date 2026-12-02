"""Advanced Ping Testing (TCP + Multi-Probe Real Delay), GeoIP Flag Resolution, and Real Download/Upload Speed Test."""
from __future__ import annotations

import ipaddress
import json
import os
import socket
import ssl
import subprocess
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
# 1. Upgraded TCP Ping (DNS-excluded + dual-sample best RTT)
# ---------------------------------------------------------------------------

def test_tcp_ping(host: str, port: int, timeout: float = 2.8, samples: int = 2) -> int:
    """Resolve DNS separately and measure accurate TCP connect RTT in ms (best of samples), or -1."""
    if not host or not port:
        return -1
    try:
        infos = socket.getaddrinfo(host, int(port), type=socket.SOCK_STREAM)
        if not infos:
            return -1
        family, socktype, proto, _, sockaddr = infos[0]
    except Exception:
        return -1

    best_ms = -1
    for _ in range(max(1, samples)):
        sock = socket.socket(family, socktype, proto)
        sock.settimeout(timeout)
        start = time.perf_counter()
        try:
            sock.connect(sockaddr)
            elapsed = max(1, int((time.perf_counter() - start) * 1000))
            if best_ms == -1 or elapsed < best_ms:
                best_ms = elapsed
        except Exception:
            if best_ms == -1:
                break  # Don't waste another full timeout on a dead host
        finally:
            try:
                sock.close()
            except Exception:
                pass
    return best_ms


def batch_tcp_ping(
    configs: list[dict[str, Any]],
    timeout: float = 2.8,
    max_workers: int = 28,
    on_result: Callable[[int, int], None] | None = None,
) -> dict[int, int]:
    """Run fast concurrent TCP ping across configs. Returns {config_id: ping_ms}."""
    results: dict[int, int] = {}
    if not configs:
        return results
    with ThreadPoolExecutor(max_workers=min(max_workers, max(1, len(configs)))) as pool:
        futs = {
            pool.submit(test_tcp_ping, str(c.get("address", "")), int(c.get("port") or 443), timeout): int(c["id"])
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


def test_active_delay(http_port: int, test_url: str = "https://www.gstatic.com/generate_204", timeout: float = 6.0) -> int:
    """Measure accurate real HTTPS latency through the currently active local HTTP proxy."""
    return _http_via_local_proxy(http_port, test_url, timeout=timeout, probes=2)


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
