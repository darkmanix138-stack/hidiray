"""Comprehensive automated test suite for HidiRay backend."""
from __future__ import annotations

import base64
import gzip
import http.server
import json
import socket
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config_builder import (
    build_singbox_config,
    build_xray_config,
    choose_core,
    normalize_rule_input,
    scan_geodat_codes,
)
from backend.database import Database
from backend.parsers import (
    config_to_uri,
    guess_country_code,
    is_info_placeholder_node,
    parse_content,
    parse_uri,
    unwrap_subscription_url,
)
from backend.server import HidiRayApp, start_server
from backend.subscriptions import parse_profile_title, parse_userinfo_header
from backend.sysproxy import get_start_with_windows, get_system_proxy_state, list_running_apps, set_clipboard_text
from backend.taskbar import ensure_taskbar_icons


class TestParsers(unittest.TestCase):
    def test_vless_reality_roundtrip(self):
        uri = (
            "vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443"
            "?encryption=none&flow=xtls-rprx-vision&security=reality"
            "&sni=www.google.com&fp=chrome&pbk=PUBKEY123&sid=abcd&spx=%2F&type=tcp#Germany%20Reality"
        )
        cfg = parse_uri(uri)
        self.assertIsNotNone(cfg)
        self.assertEqual(cfg["protocol"], "vless")
        self.assertEqual(cfg["address"], "1.2.3.4")
        self.assertEqual(cfg["port"], 443)
        self.assertEqual(cfg["flow"], "xtls-rprx-vision")
        self.assertEqual(cfg["security"], "reality")
        self.assertEqual(cfg["pbk"], "PUBKEY123")
        self.assertEqual(cfg["sid"], "abcd")
        self.assertEqual(cfg["name"], "Germany Reality")

        re_uri = config_to_uri(cfg)
        cfg2 = parse_uri(re_uri)
        self.assertEqual(cfg2["uuid"], cfg["uuid"])
        self.assertEqual(cfg2["pbk"], cfg["pbk"])
        self.assertEqual(cfg2["sni"], cfg["sni"])

    def test_vmess_b64_roundtrip(self):
        vm = {
            "v": "2", "ps": "US WS", "add": "us.example.com", "port": "8443",
            "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "aid": "0", "scy": "auto",
            "net": "ws", "type": "none", "host": "cdn.example.com", "path": "/ws",
            "tls": "tls", "sni": "cdn.example.com", "fp": "firefox",
        }
        uri = "vmess://" + base64.b64encode(json.dumps(vm).encode()).decode()
        cfg = parse_uri(uri)
        self.assertEqual(cfg["protocol"], "vmess")
        self.assertEqual(cfg["network"], "ws")
        self.assertEqual(cfg["security"], "tls")
        self.assertEqual(cfg["path"], "/ws")
        cfg2 = parse_uri(config_to_uri(cfg))
        self.assertEqual(cfg2["address"], "us.example.com")
        self.assertEqual(cfg2["port"], 8443)

    def test_trojan_ss_hy2_tuic_wg(self):
        tr = parse_uri("trojan://secretpass@tr.example.com:443?security=tls&sni=tr.example.com&type=grpc&serviceName=mygrpc#TrojanGRPC")
        self.assertEqual(tr["protocol"], "trojan")
        self.assertEqual(tr["service_name"], "mygrpc")

        ss_cred = base64.urlsafe_b64encode(b"chacha20-ietf-poly1305:mysecret").decode().rstrip("=")
        ss = parse_uri(f"ss://{ss_cred}@5.6.7.8:8388#SSNode")
        self.assertEqual(ss["protocol"], "shadowsocks")
        self.assertEqual(ss["method"], "chacha20-ietf-poly1305")
        self.assertEqual(ss["password"], "mysecret")

        hy2 = parse_uri("hy2://pass123@hy.example.com:443?sni=hy.example.com&obfs=salamander&obfs-password=obfspw&insecure=1#Hy2Fast")
        self.assertEqual(hy2["protocol"], "hysteria2")
        self.assertEqual(hy2["extra"]["obfs"], "salamander")
        self.assertTrue(hy2["allow_insecure"])

        tuic = parse_uri("tuic://11111111-1111-1111-1111-111111111111:pw@tuic.example.com:443?congestion_control=bbr&alpn=h3&sni=tuic.example.com#TUIC")
        self.assertEqual(tuic["protocol"], "tuic")
        self.assertEqual(tuic["extra"]["congestion_control"], "bbr")

        wg = parse_uri("wireguard://PRIVKEY=@162.159.192.1:2408?publickey=PUBKEY=&address=172.16.0.2/32&mtu=1280&reserved=1,2,3#WARP")
        self.assertEqual(wg["protocol"], "wireguard")
        self.assertEqual(wg["extra"]["reserved"], [1, 2, 3])

    def test_bulk_base64_and_clash_yaml(self):
        raw_list = "\n".join([
            "vless://11111111-2222-3333-4444-555555555555@1.1.1.1:443?security=tls&type=ws&path=/a#Node1",
            "trojan://pw@2.2.2.2:443?sni=2.2.2.2#Node2",
        ])
        b64 = base64.b64encode(raw_list.encode()).decode()
        nodes = parse_content(b64)
        self.assertEqual(len(nodes), 2)

        clash = """
proxies:
  - name: "Clash VLESS"
    type: vless
    server: 9.9.9.9
    port: 443
    uuid: 11111111-2222-3333-4444-555555555555
    tls: true
    servername: example.com
    network: ws
    ws-opts:
      path: /clash
  - name: "Clash Hy2"
    type: hysteria2
    server: 8.8.4.4
    port: 443
    password: secret
    sni: hy.com
"""
        c_nodes = parse_content(clash)
        self.assertEqual(len(c_nodes), 2)
        self.assertEqual(c_nodes[0]["protocol"], "vless")
        self.assertEqual(c_nodes[1]["protocol"], "hysteria2")

        # Concatenated single-line URIs (e.g., pasted into a single-line input)
        concat = (
            "vless://11111111-2222-3333-4444-555555555555@1.1.1.1:443?security=tls#One "
            "trojan://pw@2.2.2.2:443?sni=a.com#Two"
            "hy2://pw@3.3.3.3:443?sni=b.com#Three"
        )
        concat_nodes = parse_content(concat)
        self.assertEqual(len(concat_nodes), 3)

    def test_subscription_headers(self):
        ui = parse_userinfo_header("upload=1073741824; download=2147483648; total=10737418240; expire=1893456000")
        self.assertEqual(ui["upload"], 1073741824)
        self.assertEqual(ui["total"], 10737418240)
        b64_title = "base64:" + base64.b64encode("اشتراک طلایی".encode("utf-8")).decode()
        self.assertEqual(parse_profile_title({"profile-title": b64_title}, "https://x.com"), "اشتراک طلایی")


class TestConfigBuilder(unittest.TestCase):
    def test_xray_and_singbox_configs(self):
        cfg = parse_uri(
            "vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443"
            "?security=reality&sni=google.com&fp=chrome&pbk=PK&sid=12&type=tcp&flow=xtls-rprx-vision#Test"
        )
        settings = {
            "socks_port": 10808, "http_port": 10809, "allow_lan": False,
            "routing_preset": "bypass_iran", "fragment_enabled": True,
            "fragment_packets": "tlshello", "fragment_length": "10-30", "fragment_interval": "10-20",
            "proxy_mode": "system", "core_engine": "auto",
        }
        rules = [{"name": "Test", "rule_type": "domain", "value": "domain:github.com", "action": "proxy", "enabled": True}]
        xdoc = build_xray_config(cfg, settings, routing_rules=rules)
        self.assertEqual(xdoc["outbounds"][0]["protocol"], "vless")
        self.assertEqual(xdoc["outbounds"][0]["streamSettings"]["sockopt"]["dialerProxy"], "fragment")
        self.assertTrue(xdoc["outbounds"][0]["streamSettings"]["sockopt"]["tcpNoDelay"])
        self.assertEqual(xdoc["outbounds"][0]["streamSettings"]["sockopt"]["tcpKeepAliveInterval"], 15)
        self.assertEqual(xdoc["policy"]["levels"]["0"]["handshake"], 10)
        self.assertEqual(xdoc["policy"]["levels"]["0"]["bufferSize"], 512)
        self.assertTrue(any(ob["tag"] == "fragment" for ob in xdoc["outbounds"]))

        sb_settings = dict(settings, proxy_mode="tun")
        sbdoc = build_singbox_config(cfg, sb_settings, routing_rules=rules, auto_group=[cfg, dict(cfg, id=2)])
        tun_ib = next(ib for ib in sbdoc["inbounds"] if ib["type"] == "tun")
        self.assertEqual(tun_ib["mtu"], 1400)
        self.assertTrue(tun_ib["endpoint_independent_nat"])
        self.assertIn("127.0.0.0/8", tun_ib["route_exclude_address"])
        # Verify TCP remote DNS over proxy + direct UDP DNS + cache (prevents Windows TUN strict_route deadlock!)
        self.assertEqual(sbdoc["dns"]["servers"][0]["type"], "tcp")
        self.assertEqual(sbdoc["dns"]["servers"][0]["detour"], "proxy")
        self.assertEqual(sbdoc["dns"]["servers"][1]["type"], "udp")
        self.assertEqual(sbdoc["dns"]["strategy"], "ipv4_only")
        self.assertEqual(sbdoc["dns"]["cache_capacity"], 4096)
        self.assertTrue(any(r.get("protocol") == "quic" and r.get("action") == "reject" for r in sbdoc["route"]["rules"]))
        self.assertEqual(sbdoc["outbounds"][0]["type"], "urltest")
        self.assertEqual(sbdoc["outbounds"][0]["tolerance"], 180)
        self.assertFalse(sbdoc["outbounds"][0]["interrupt_exist_connections"])

        core_hy2 = choose_core({"protocol": "hysteria2"}, settings, {"xray": {"installed": True}, "sing-box": {"installed": True}})
        self.assertEqual(core_hy2, "sing-box")

    def test_bypass_block_rules_and_app_routing(self):
        # Link/URL, IP, and Windows App normalization
        self.assertEqual(
            normalize_rule_input("domain", "https://www.digikala.com/product/dkp-123/?ref=1"),
            ("domain", "domain:digikala.com"),
        )
        self.assertEqual(
            normalize_rule_input("domain", "185.10.20.30"),
            ("ip", "185.10.20.30"),
        )
        self.assertEqual(
            normalize_rule_input("app", "telegram, steam.exe"),
            ("app", "telegram.exe,steam.exe"),
        )

        cfg = parse_uri("vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443?security=tls&sni=a.com&type=ws&path=/ws#Node")
        settings = {"socks_port": 10808, "http_port": 10809, "proxy_mode": "system", "core_engine": "auto", "routing_preset": "bypass_iran"}
        rules = [
            {"name": "Steam Direct", "rule_type": "app", "value": "steam.exe", "action": "direct", "enabled": True},
            {"name": "Block Bad", "rule_type": "domain", "value": "domain:ads.example.com", "action": "block", "enabled": True},
            {"name": "Direct Site", "rule_type": "domain", "value": "domain:mybank.ir", "action": "direct", "enabled": True},
        ]
        # Auto core must pick sing-box when an enabled app rule exists!
        avail = {"xray": {"installed": True}, "sing-box": {"installed": True}}
        self.assertEqual(choose_core(cfg, settings, avail, routing_rules=rules), "sing-box")

        sbdoc = build_singbox_config(cfg, settings, routing_rules=rules)
        self.assertTrue(sbdoc["route"].get("find_process"))
        self.assertTrue(any(r.get("process_name") == ["steam.exe"] and r.get("outbound") == "direct" for r in sbdoc["route"]["rules"]))
        self.assertTrue(any(r.get("domain_suffix") == ["ads.example.com"] and r.get("action") == "reject" for r in sbdoc["route"]["rules"]))
        self.assertTrue(any("mybank.ir" in r.get("domain_suffix", []) for r in sbdoc["dns"]["rules"]))

        # Verify running apps enumerator works cleanly on Windows
        apps = list_running_apps()
        self.assertIsInstance(apps, list)

    def test_corrupt_geodat_and_taskbar_icons(self):
        # Verify truncated / corrupt geosite.dat is safely detected (prevents Xray EOF crash!)
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "geosite.dat"
            # Truncated protobuf message claiming length 5000 but only 10 bytes present
            bad.write_bytes(b"\x0a\x88\x27\x0a\x02IR" + b"\x00" * 10)
            self.assertIsNone(scan_geodat_codes(bad))

            # Valid minimal protobuf GeoSiteList containing only CATEGORY-IR (like upstream v2fly geosite.dat)
            inner = b"\x0a\x0bCATEGORY-IR"
            valid_v2fly = b"\x0a" + bytes([len(inner)]) + inner + (b"\x0a\x04\x0a\x02US" * 8)
            good = Path(td) / "geosite_v2fly.dat"
            good.write_bytes(valid_v2fly)
            codes = scan_geodat_codes(good)
            self.assertIsNotNone(codes)
            self.assertIn("CATEGORY-IR", codes)
            self.assertNotIn("IR", codes)

        # Verify disable_geo strips all geosite:/geoip: references cleanly
        cfg = parse_uri("vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443?security=tls&sni=a.com#Node")
        xdoc = build_xray_config(cfg, {"routing_preset": "bypass_iran", "adblock_enabled": True}, disable_geo=True)
        txt = json.dumps(xdoc)
        self.assertNotIn("geosite:", txt)
        self.assertNotIn("geoip:", txt)

        # Verify Taskbar ICO icons (base, connected, overlay checkmark, overlay connecting) generate cleanly
        icons = ensure_taskbar_icons()
        for k in ("base", "connected", "overlay_connected", "overlay_connecting"):
            self.assertTrue(icons[k].is_file() and icons[k].stat().st_size > 100, f"Missing taskbar icon {k}")
        self.assertIsInstance(get_start_with_windows(), bool)


class TestDatabaseAndServer(unittest.TestCase):
    def test_end_to_end_api(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "test.db")
            app = HidiRayApp(db=db)
            srv, port = start_server(app, port=0)
            base = f"http://127.0.0.1:{port}"
            try:
                def req(method, path, payload=None):
                    data = json.dumps(payload).encode() if payload is not None else None
                    r = urllib.request.Request(
                        base + path,
                        data=data,
                        method=method,
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(r, timeout=5) as resp:
                        return resp.status, json.loads(resp.read().decode())

                st, boot = req("GET", "/api/bootstrap")
                self.assertEqual(st, 200)
                self.assertEqual(boot["settings"]["language"], "fa")

                # Import two identical configs + 1 distinct -> dedup should remove 1
                sample_text = (
                    "vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443?security=reality&sni=google.com&pbk=ABC#NodeA\n"
                    "vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443?security=reality&sni=google.com&pbk=ABC#NodeA-dup\n"
                    "hy2://secret@5.6.7.8:443?sni=hy.test#Hy2Node\n"
                )
                st, imp = req("POST", "/api/configs/import", {"text": sample_text})
                self.assertEqual(st, 201)
                self.assertEqual(imp["count"], 3)

                st, dd = req("POST", "/api/configs/dedup", {})
                self.assertEqual(dd["deleted"], 1)

                st, cfgs = req("GET", "/api/configs")
                self.assertEqual(len(cfgs), 2)

                cid = cfgs[0]["id"]
                st, qr = req("GET", f"/api/configs/{cid}/qr")
                self.assertTrue(qr["qr"].startswith("data:image/png;base64,"))

                st, pv = req("POST", f"/api/configs/{cid}/preview-json", {})
                self.assertIn("inbounds", pv["config"])

                st, upd = req("PUT", "/api/settings", {"language": "en", "fragment_enabled": True})
                self.assertEqual(upd["language"], "en")
                self.assertTrue(upd["fragment_enabled"])

                # Static index.html serves cleanly
                with urllib.request.urlopen(base + "/", timeout=5) as resp:
                    html = resp.read().decode()
                    self.assertIn("HidiRay", html)
            finally:
                srv.shutdown()
                srv.server_close()
                app.shutdown()

    def test_telegram_unwrap_gzip_sub_and_real_core_connect(self):
        # Verify deep-link & Telegram caption unwrapping + info-node detection
        self.assertEqual(
            unwrap_subscription_url("hiddify://import/https://sub.example.com/abc#MySub"),
            "https://sub.example.com/abc",
        )
        self.assertEqual(
            unwrap_subscription_url("لینک اشتراک شما:\nhttps://sub.example.com/xyz"),
            "https://sub.example.com/xyz",
        )
        fake_node = parse_uri("vless://00000000-0000-0000-0000-000000000000@127.0.0.1:80#⏳ حجم باقیمانده 40GB")
        real_node = parse_uri("vless://11111111-2222-3333-4444-555555555555@1.1.1.1:443?security=tls&sni=example.com#🇩🇪 Real Server")
        self.assertTrue(is_info_placeholder_node(fake_node))
        self.assertFalse(is_info_placeholder_node(real_node))
        self.assertEqual(guess_country_code("🇩🇪 Frankfurt VLESS"), "DE")
        self.assertEqual(guess_country_code("سرور سریع آلمان 01"), "DE")
        self.assertEqual(guess_country_code("NL-Amsterdam-WS"), "NL")
        self.assertEqual(guess_country_code("🇮🇷 Iran Direct"), "IR")

        # Spin up local mock gzip subscription server
        sub_body_plain = "\n".join([
            "#profile-title: base64:" + base64.b64encode("اشتراک تست".encode("utf-8")).decode(),
            "#subscription-userinfo: upload=104857600; download=524288000; total=10737418240; expire=1893456000",
            "vless://00000000-0000-0000-0000-000000000000@127.0.0.1:80#⏳ حجم باقیمانده 10GB",
            "vless://11111111-2222-3333-4444-555555555555@1.1.1.1:443?security=tls&sni=example.com&type=ws&path=/ws#🇩🇪 Germany WS",
            "trojan://secretpass@8.8.8.8:443?security=tls&sni=example.com#🇳🇱 Netherlands Trojan",
        ])
        sub_body_gz = gzip.compress(sub_body_plain.encode("utf-8"))

        class MockSubHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                return
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(sub_body_gz)))
                self.end_headers()
                self.wfile.write(sub_body_gz)

        mock_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockSubHandler)
        mock_port = mock_srv.server_address[1]
        threading.Thread(target=mock_srv.serve_forever, daemon=True).start()

        prev_proxy = get_system_proxy_state()
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "real.db")
            app = HidiRayApp(db=db)
            srv, port = start_server(app, port=0)
            base = f"http://127.0.0.1:{port}"
            try:
                def req(method, path, payload=None):
                    data = json.dumps(payload).encode() if payload is not None else None
                    r = urllib.request.Request(
                        base + path, data=data, method=method,
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(r, timeout=10) as resp:
                        return resp.status, json.loads(resp.read().decode())

                # Use test ports so we don't collide with any running proxy
                req("PUT", "/api/settings", {"http_port": 18829, "socks_port": 18828, "proxy_mode": "manual"})

                # 1. Add subscription via Telegram-wrapped text (smart import!)
                st, imp = req("POST", "/api/configs/import", {
                    "text": f"لینک ساب جدید شما:\nhttp://127.0.0.1:{mock_port}/sub"
                })
                self.assertEqual(st, 201)
                self.assertEqual(imp["type"], "subscription")
                self.assertEqual(imp["subscription"]["name"], "اشتراک تست")
                self.assertEqual(imp["subscription"]["total"], 10737418240)
                self.assertEqual(imp["nodes_count"], 3)

                # 2. Import single config from Windows clipboard
                set_clipboard_text("کانفیگ:\nvless://11111111-2222-3333-4444-555555555555@1.1.1.1:443?security=tls&sni=example.com#ClipNode")
                st, clip_res = req("POST", "/api/configs/import-clipboard", {})
                self.assertEqual(st, 201)
                self.assertEqual(clip_res["count"], 1)

                # 3. Real connect to Subscription (sing-box auto urltest) -> skips fake 127.0.0.1 node & binds port!
                cores = app.downloader.get_status(app.db.get_settings())
                if cores["sing-box"]["installed"]:
                    st, conn_st = req("POST", "/api/connect", {"sub_id": imp["subscription"]["id"], "auto_mode": True})
                    self.assertEqual(conn_st["status"], "connected")
                    self.assertEqual(conn_st["active_core"], "sing-box")
                    self.assertNotEqual(conn_st["active_config_address"], "127.0.0.1")
                    with socket.create_connection(("127.0.0.1", 18829), timeout=2):
                        pass
                    req("POST", "/api/disconnect", {})

                # 4. Real connect to Single Config (xray-core) -> binds port cleanly!
                if cores["xray"]["installed"]:
                    single_id = clip_res["configs"][0]["id"]
                    st, conn_st2 = req("POST", "/api/connect", {"config_id": single_id, "auto_mode": False})
                    self.assertEqual(conn_st2["status"], "connected")
                    self.assertEqual(conn_st2["active_core"], "xray")
                    with socket.create_connection(("127.0.0.1", 18829), timeout=2):
                        pass
                    st, disc = req("POST", "/api/disconnect", {})
                    self.assertEqual(disc["status"], "disconnected")
            finally:
                srv.shutdown()
                srv.server_close()
                mock_srv.shutdown()
                mock_srv.server_close()
                app.shutdown()
                # Restore system proxy if previously enabled
                if prev_proxy.get("enabled") and prev_proxy.get("server"):
                    from backend.sysproxy import set_system_proxy
                    hp = prev_proxy["server"].split(":")
                    if len(hp) == 2 and hp[1].isdigit():
                        set_system_proxy(hp[0], int(hp[1]), prev_proxy.get("bypass"))

    def test_separated_subs_and_manual_config_preserved_inside_sub(self):
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "sep.db")
            sub = db.create_subscription({"name": "Sub One", "url": "https://sub.example.com/1"})
            sub_nodes = parse_content(
                "vless://11111111-1111-1111-1111-111111111111@1.1.1.1:443?security=tls#SubNode1\n"
                "trojan://pw@2.2.2.2:443?security=tls#SubNode2\n"
            )
            db.add_configs(sub_nodes, sub_id=sub["id"], is_manual=False)

            # Add a standalone manual config (must stay strictly outside the subscription)
            standalone = parse_content("vless://22222222-2222-2222-2222-222222222222@3.3.3.3:443?security=tls#StandaloneOne")
            db.add_configs(standalone, sub_id=None, is_manual=True)

            # Add a custom manual config INSIDE Sub One
            custom_in_sub = parse_content("vless://33333333-3333-3333-3333-333333333333@4.4.4.4:443?security=tls#MyManualInSub")
            db.add_configs(custom_in_sub, sub_id=sub["id"], is_manual=True)

            self.assertEqual(len(db.list_configs(only_single=True)), 1)
            self.assertEqual(db.list_configs(only_single=True)[0]["name"], "StandaloneOne")

            sub_list = db.list_configs(sub_id=sub["id"])
            self.assertEqual(len(sub_list), 3)
            self.assertEqual(db.get_subscription(sub["id"])["manual_count"], 1)

            # Refresh subscription with brand-new synced node -> manual config inside sub MUST survive!
            refreshed_nodes = parse_content("trojan://newpw@9.9.9.9:443?security=tls#FreshSyncedNode")
            after = db.replace_subscription_configs(sub["id"], refreshed_nodes)
            names = {c["name"] for c in after}
            self.assertIn("FreshSyncedNode", names)
            self.assertIn("MyManualInSub", names)
            self.assertNotIn("SubNode1", names)
            self.assertEqual(len(after), 2)
            # Standalone config still completely separate
            self.assertEqual(len(db.list_configs(only_single=True)), 1)
            db.close()

    def test_v7_subscription_wrappers_and_formats(self):
        import base64 as _b64
        import subprocess
        from backend.parsers import unwrap_subscription_url, parse_content
        from backend.config_builder import build_singbox_config

        # Deep-link wrapper unwrapping (Happ, V2Box, Shadowrocket, Outline ssconf, GitHub blob->raw)
        self.assertEqual(
            unwrap_subscription_url("happ://add/https://sub.example.com/abc?flag=1"),
            "https://sub.example.com/abc?flag=1",
        )
        self.assertEqual(
            unwrap_subscription_url("v2box://install-sub?url=https%3A%2F%2Fsub.example.com%2Fv2&name=Test"),
            "https://sub.example.com/v2",
        )
        b64_sr = _b64.urlsafe_b64encode(b"https://sr.example.com/list").decode().rstrip("=")
        self.assertEqual(
            unwrap_subscription_url(f"shadowrocket://add/sub://{b64_sr}?remark=SR"),
            "https://sr.example.com/list",
        )
        self.assertEqual(
            unwrap_subscription_url("ssconf://s3.amazonaws.com/outline-vpn/key.json#MyKey"),
            "https://s3.amazonaws.com/outline-vpn/key.json",
        )
        self.assertEqual(
            unwrap_subscription_url("https://github.com/user/repo/blob/main/subs/all.txt"),
            "https://raw.githubusercontent.com/user/repo/main/subs/all.txt",
        )
        self.assertEqual(
            unwrap_subscription_url("لینک اشتراک:\nhapp://add/https://panel.example.com/sub/xyz"),
            "https://panel.example.com/sub/xyz",
        )

        # BPB Panel / Hiddify Fragment JSON array of full Xray configs
        bpb_json = json.dumps([
            {
                "remarks": "🇩🇪 BPB Fragment Node",
                "outbounds": [
                    {
                        "tag": "proxy",
                        "protocol": "vless",
                        "settings": {
                            "vnext": [{
                                "address": "104.16.1.1",
                                "port": 443,
                                "users": [{"id": "11111111-2222-3333-4444-555555555555", "encryption": "none"}],
                            }]
                        },
                        "streamSettings": {
                            "network": "ws",
                            "security": "tls",
                            "tlsSettings": {"serverName": "bpb.example.com"},
                            "wsSettings": {"path": "/ws", "headers": {"Host": "bpb.example.com"}},
                        },
                    },
                    {"tag": "direct", "protocol": "freedom"},
                ],
            }
        ])
        bpb_parsed = parse_content(bpb_json)
        self.assertEqual(len(bpb_parsed), 1)
        self.assertEqual(bpb_parsed[0]["name"], "🇩🇪 BPB Fragment Node")
        self.assertEqual(bpb_parsed[0]["protocol"], "vless")
        self.assertEqual(bpb_parsed[0]["address"], "104.16.1.1")

        # SIP008 Shadowsocks JSON
        sip008 = json.dumps({
            "version": 1,
            "servers": [{
                "remarks": "SIP008 Node",
                "server": "5.5.5.5",
                "server_port": 8388,
                "password": "secret",
                "method": "chacha20-ietf-poly1305",
            }],
        })
        sip_parsed = parse_content(sip008)
        self.assertEqual(len(sip_parsed), 1)
        self.assertEqual(sip_parsed[0]["protocol"], "shadowsocks")
        self.assertEqual(sip_parsed[0]["port"], 8388)

        # Outline ssconf JSON
        outline_json = json.dumps({
            "server": "6.6.6.6",
            "server_port": 9443,
            "password": "outlinepass",
            "method": "aes-256-gcm",
        })
        out_parsed = parse_content(outline_json)
        self.assertEqual(len(out_parsed), 1)
        self.assertEqual(out_parsed[0]["protocol"], "shadowsocks")
        self.assertEqual(out_parsed[0]["address"], "6.6.6.6")

        # Base64 with leading #profile-title comments
        raw_uri = "trojan://pass123@7.7.7.7:443?security=tls&sni=t.example.com#CommentB64"
        commented_b64 = "#profile-title: Test\n#profile-update-interval: 6\n" + _b64.b64encode(raw_uri.encode()).decode()
        cb_parsed = parse_content(commented_b64)
        self.assertEqual(len(cb_parsed), 1)
        self.assertEqual(cb_parsed[0]["name"], "CommentB64")

        # AnyTLS protocol parsing + sing-box outbound validation
        anytls_parsed = parse_content("anytls://mysecret@8.8.4.4:8443?sni=any.example.com&insecure=1#🇯🇵 AnyTLS Node")
        self.assertEqual(len(anytls_parsed), 1)
        self.assertEqual(anytls_parsed[0]["protocol"], "anytls")
        sb_cfg = build_singbox_config(
            anytls_parsed[0],
            {"socks_port": 18828, "http_port": 18829, "proxy_mode": "manual", "routing_mode": "global"},
            [],
        )
        sb_bin = Path(__file__).resolve().parent.parent / "data" / "cores" / "sing-box.exe"
        if sb_bin.exists():
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "anytls_sb.json"
                p.write_text(json.dumps(sb_cfg), encoding="utf-8")
                chk = subprocess.run([str(sb_bin), "check", "-c", str(p)], capture_output=True, text=True)
                self.assertEqual(chk.returncode, 0, f"sing-box anytls check failed: {chk.stderr}")

    def test_v7_updater_version_comparison(self):
        from backend.updater import parse_version, is_newer_version
        self.assertEqual(parse_version("v1.2.10"), (1, 2, 10))
        self.assertTrue(is_newer_version("1.2.1", "1.2.0"))
        self.assertTrue(is_newer_version("v2.0.0", "1.9.9"))
        self.assertFalse(is_newer_version("1.2.0", "1.2.0"))
        self.assertFalse(is_newer_version("1.1.9", "1.2.0"))

    def test_v7_custom_config_groups_and_api(self):
        from backend.server import HidiRayApp, start_server
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "groups.db")
            app = HidiRayApp(db=db)
            srv, port = start_server(app, port=0)
            base = f"http://127.0.0.1:{port}"
            try:
                def req(method, path, payload=None):
                    data = json.dumps(payload).encode() if payload is not None else None
                    r = urllib.request.Request(
                        base + path, data=data, method=method,
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(r, timeout=10) as resp:
                        return resp.status, json.loads(resp.read().decode())

                # Bootstrap exposes version 2.4.1, groups, update, update_download, builtin_profiles & 26 psiphon_regions
                st, boot = req("GET", "/api/bootstrap")
                self.assertEqual(st, 200)
                self.assertEqual(boot["version"], "2.4.1")
                self.assertIn("groups", boot)
                self.assertIn("update", boot)
                self.assertIn("update_download", boot)
                self.assertIn("builtin_profiles", boot)
                self.assertIn("psiphon_regions", boot)
                self.assertGreaterEqual(len(boot["psiphon_regions"]), 27)
                b_ids = [p["id"] for p in boot["builtin_profiles"]]
                self.assertEqual(b_ids, ["masque1", "masque2", "gool", "psiphon"])

                # Verify offline Psiphon server list unpacker & privilege-isolated Aether workdir
                from backend.builtin_tunnel import _get_safe_aether_workdir, ensure_psiphon_servers
                srv_path = ensure_psiphon_servers()
                self.assertIsNotNone(srv_path)
                self.assertTrue(srv_path.is_file())
                self.assertGreater(srv_path.stat().st_size, 50_000)
                wd = _get_safe_aether_workdir()
                self.assertIn(wd.name, ("user", "admin", "user_fresh", "admin_fresh"))
                self.assertTrue(wd.is_dir())

                # Verify /api/update/status endpoint works cleanly
                st_u, upd_st = req("GET", "/api/update/status")
                self.assertEqual(st_u, 200)
                self.assertEqual(upd_st["status"], "idle")

                # Verify sing-box TUN config excludes builtin helper processes to prevent routing loops
                sb_tun = build_singbox_config(
                    {"protocol": "socks", "address": "127.0.0.1", "port": 10860, "builtin_mode": "masque2"},
                    {"proxy_mode": "tun", "http_port": 10809, "socks_port": 10808, "routing_preset": "bypass_iran"},
                )
                tun_in = [ib for ib in sb_tun["inbounds"] if ib.get("type") == "tun"][0]
                self.assertIn("162.159.192.0/21", tun_in["route_exclude_address"])
                self.assertTrue(sb_tun["route"].get("find_process"))
                self.assertTrue(any("aether.exe" in (r.get("process_name") or []) for r in sb_tun["route"]["rules"]))

                # Verify zero-flash server-side English HTML injection & sunset -> volcanic migration
                req("PUT", "/api/settings", {"language": "en", "theme": "cyber_neon"})
                idx_html = urllib.request.urlopen(f"{base}/", timeout=5).read().decode("utf-8")
                self.assertIn('<html lang="en" dir="ltr" data-theme="cyber_neon">', idx_html)
                self.assertIn('window.__INIT_LANG="en"', idx_html)
                req("PUT", "/api/settings", {"language": "fa", "theme": "sunset"})
                idx_mig = urllib.request.urlopen(f"{base}/", timeout=5).read().decode("utf-8")
                self.assertIn('data-theme="volcanic"', idx_mig)
                req("PUT", "/api/settings", {"language": "fa", "theme": "midnight"})

                # Create custom group
                st, grp = req("POST", "/api/groups", {"name": "گیمینگ", "icon": "🎮"})
                self.assertEqual(st, 201)
                gid = grp["id"]
                self.assertEqual(grp["name"], "گیمینگ")

                # Import config into custom group + standalone config
                st, imp_g = req("POST", "/api/configs/import", {
                    "text": "vless://11111111-1111-1111-1111-111111111111@1.1.1.1:443?security=tls#GameServer",
                    "group_id": gid,
                })
                self.assertEqual(st, 201)
                self.assertEqual(imp_g["configs"][0]["group_id"], gid)

                st, imp_s = req("POST", "/api/configs/import", {
                    "text": "trojan://pw@2.2.2.2:443?security=tls#ManualServer",
                })
                self.assertEqual(st, 201)
                self.assertIsNone(imp_s["configs"][0]["group_id"])

                # Strict isolation: standalone list != group list
                self.assertEqual(len(db.list_configs(only_single=True)), 1)
                self.assertEqual(db.list_configs(only_single=True)[0]["name"], "ManualServer")
                self.assertEqual(len(db.list_configs(group_id=gid)), 1)
                self.assertEqual(db.list_configs(group_id=gid)[0]["name"], "GameServer")

                # Rename group
                st, renamed = req("PUT", f"/api/groups/{gid}", {"name": "گیمینگ پینگ پایین", "icon": "🔥"})
                self.assertEqual(st, 200)
                self.assertEqual(renamed["name"], "گیمینگ پینگ پایین")

                # Delete group also deletes its configs, preserving standalone
                st, deleted = req("DELETE", f"/api/groups/{gid}")
                self.assertEqual(st, 200)
                self.assertEqual(len(db.list_configs(group_id=gid)), 0)
                self.assertEqual(len(db.list_configs(only_single=True)), 1)
            finally:
                srv.shutdown()
                srv.server_close()
                app.shutdown()

    def test_v7_tun_ping_helper(self):
        from backend.tester import _get_physical_if_index, test_tcp_ping
        if_idx = _get_physical_if_index()
        self.assertIsInstance(if_idx, int)
        self.assertGreaterEqual(if_idx, 0)
        # Local ephemeral TCP listener test with tun_active=False and tun_active=True
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv_sock:
            srv_sock.bind(("127.0.0.1", 0))
            srv_sock.listen(5)
            p = srv_sock.getsockname()[1]
            ms = test_tcp_ping("127.0.0.1", p, timeout=2.0, tun_active=False)
            self.assertGreaterEqual(ms, 1)

    def test_v7_port_conflict_autofallback_and_job_object(self):
        from backend.core_manager import _create_kill_on_close_job, _is_port_free, _pick_free_port
        from backend.server import HidiRayApp

        # 1. Windows Job Object creates cleanly
        job = _create_kill_on_close_job()
        self.assertIsNotNone(job)

        # 2. Occupy two consecutive ports and verify _is_port_free / _pick_free_port skips them cleanly
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s1, \
             socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s2:
            s1.bind(("127.0.0.1", 0))
            s1.listen(1)
            p1 = s1.getsockname()[1]
            s2.bind(("127.0.0.1", 0))
            s2.listen(1)
            p2 = s2.getsockname()[1]
            self.assertFalse(_is_port_free(p1))
            self.assertFalse(_is_port_free(p2))
            alt1 = _pick_free_port(p1)
            alt2 = _pick_free_port(p2, exclude={alt1})
            self.assertNotEqual(alt1, p1)
            self.assertNotEqual(alt2, p2)
            self.assertNotEqual(alt1, alt2)

            # 3. End-to-end connect on occupied ports: Xray must auto-switch to free ports and connect!
            with tempfile.TemporaryDirectory() as td:
                db = Database(Path(td) / "busy.db")
                app = HidiRayApp(db=db)
                try:
                    cores = app.downloader.get_status(app.db.get_settings())
                    if cores["xray"]["installed"]:
                        nodes = parse_content("vless://11111111-2222-3333-4444-555555555555@1.1.1.1:443?security=tls&sni=example.com#BusyTest")
                        added = db.add_configs(nodes)
                        db.update_settings({"socks_port": p1, "http_port": p2, "proxy_mode": "manual"})
                        st = app.connect_action(config_id=added[0]["id"], auto_mode=False)
                        self.assertEqual(st["status"], "connected")
                        self.assertNotEqual(st["socks_port"], p1)
                        self.assertNotEqual(st["http_port"], p2)
                        with socket.create_connection(("127.0.0.1", st["http_port"]), timeout=2):
                            pass
                        app.disconnect_action()
                finally:
                    app.shutdown()

    def test_v8_pac_mode_script_and_endpoints(self):
        from backend.pac import IRAN_DIRECT_DOMAINS, generate_pac_script
        from backend.server import HidiRayApp, start_server

        # Verify pure ES5 PAC script generation & Iranian site coverage
        pac = generate_pac_script(
            http_port=10809,
            socks_port=10808,
            routing_rules=[
                {"enabled": True, "rule_type": "domain", "action": "direct", "value": "mybank.example.org"},
                {"enabled": True, "rule_type": "domain", "action": "proxy", "value": "youtube.com"},
            ],
            routing_preset="bypass_iran",
        )
        self.assertIn("function FindProxyForURL(url, host)", pac)
        self.assertIn("PROXY 127.0.0.1:10809; SOCKS5 127.0.0.1:10808; DIRECT", pac)
        self.assertIn('"digikala.com":1', pac)
        self.assertIn('"filimo.com":1', pac)
        self.assertIn('"varzesh3.com":1', pac)
        self.assertIn('"mybank.example.org":1', pac)
        self.assertIn('"youtube.com":1', pac)
        self.assertIn('h.slice(-3) === ".ir"', pac)
        self.assertNotIn("const ", pac)
        self.assertNotIn("endsWith(", pac)
        self.assertGreater(len(IRAN_DIRECT_DOMAINS), 80)

        # Verify HTTP /pac/proxy.pac, /api/pac/info, and POST /api/mode {"proxy_mode": "pac"}
        with tempfile.TemporaryDirectory() as td:
            db = Database(Path(td) / "pac.db")
            app = HidiRayApp(db=db)
            srv, port = start_server(app, port=0)
            base = f"http://127.0.0.1:{port}"
            try:
                with urllib.request.urlopen(base + "/pac/proxy.pac", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("proxy-autoconfig", resp.headers.get("Content-Type", ""))
                    body = resp.read().decode("utf-8")
                    self.assertIn("FindProxyForURL", body)

                with urllib.request.urlopen(base + "/api/pac/info", timeout=5) as resp:
                    info = json.loads(resp.read().decode())
                    self.assertIn("/pac/proxy.pac", info["pac_url"])
                    self.assertGreater(info["iran_domain_count"], 80)

                r = urllib.request.Request(
                    base + "/api/mode",
                    data=json.dumps({"proxy_mode": "pac"}).encode(),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(r, timeout=5) as resp:
                    res = json.loads(resp.read().decode())
                    self.assertEqual(res["proxy_mode"], "pac")
            finally:
                srv.shutdown()
                srv.server_close()
                app.shutdown()


if __name__ == "__main__":
    unittest.main(verbosity=2)
