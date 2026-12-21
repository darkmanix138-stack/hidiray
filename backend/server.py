"""Local HTTP REST API, SSE real-time event stream, and static UI server for HidiRay."""
from __future__ import annotations

import base64
import io
import json
import mimetypes
import queue
import re
import socket
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from backend import __author__, __github__, __version__
from backend.builtin_tunnel import BUILTIN_PROFILES, PSIPHON_REGIONS, VALID_PSIPHON_CODES, get_builtin_profile
from backend.config_builder import (
    build_singbox_config,
    build_xray_config,
    choose_core,
    normalize_rule_input,
)
from backend.core_manager import CoreManager
from backend.database import Database
from backend.downloader import CoreDownloader
from backend.pac import IRAN_DIRECT_DOMAINS, generate_pac_script
from backend.parsers import (
    config_to_uri,
    is_info_placeholder_node,
    is_subscription_url,
    parse_content,
    unwrap_subscription_url,
)
from backend.paths import FRONTEND_DIR
from backend.subscriptions import fetch_subscription
from backend.sysproxy import (
    browse_exe_file,
    get_clipboard_text,
    get_start_with_windows,
    list_running_apps,
    relaunch_as_admin,
    set_clipboard_text,
    set_start_with_windows,
)
from backend.tester import (
    batch_real_delay,
    batch_resolve_geo,
    batch_tcp_ping,
    check_connection_health,
    check_external_ip,
    run_speed_test,
    test_active_delay,
    test_tcp_ping,
)
from backend.updater import (
    check_for_updates,
    download_update_in_app,
    is_portable_install,
    launch_downloaded_update,
)


class HidiRayApp:
    """Facade combining DB, CoreManager, Downloader, Subscription auto-updater, and SSE hub."""

    def __init__(self, db: Database | None = None):
        self.db = db or Database()
        self.downloader = CoreDownloader()
        self.core = CoreManager(self.downloader)
        self.downloader._log = lambda lvl, msg: self.core.log(lvl, msg, source="downloader")

        self._sse_clients: list[queue.Queue[str]] = []
        self._sse_lock = threading.Lock()
        self._tray_refresh_cb = None
        self._show_window_cb = None
        self._quit_app_cb = None
        self._speedtest_cancel = threading.Event()
        self.speedtest_state: dict[str, Any] = {
            "running": False, "phase": "idle", "progress": 0,
            "ping_ms": 0, "jitter_ms": 0, "down_mbps": 0.0, "up_mbps": 0.0,
            "via_proxy": False, "error": "",
        }
        self.update_info: dict[str, Any] = {
            "checked": False,
            "current_version": __version__,
            "latest_version": __version__,
            "has_update": False,
            "is_portable": is_portable_install(),
            "can_self_update": False,
            "release_url": f"{__github__}/releases/latest",
            "download_url": f"{__github__}/releases/latest",
            "asset_name": "",
            "asset_size": 0,
            "notes": "",
            "error": "",
        }
        self.update_download_state: dict[str, Any] = {
            "status": "idle",  # idle | downloading | ready | installing | error
            "percent": 0,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "speed_bps": 0,
            "version": "",
            "file_path": "",
            "error": "",
        }
        self._update_dl_lock = threading.Lock()
        self.core.has_ui_clients_cb = lambda: bool(self._sse_clients)
        self.core.add_listener(self._on_core_event)

        # Start periodic subscription auto-updater thread + one-shot startup update check
        self._stop_bg = threading.Event()
        threading.Thread(target=self._sub_auto_update_loop, daemon=True).start()
        threading.Thread(target=self._startup_update_check, daemon=True).start()

    def set_tray_refresh_callback(self, cb) -> None:
        self._tray_refresh_cb = cb

    def set_window_callbacks(self, on_show=None, on_quit=None) -> None:
        self._show_window_cb = on_show
        self._quit_app_cb = on_quit

    def _notify_tray(self) -> None:
        if self._tray_refresh_cb:
            try:
                self._tray_refresh_cb()
            except Exception:
                pass

    def _on_core_event(self, event_type: str, payload: dict[str, Any]) -> None:
        self.broadcast(event_type, payload)
        if event_type == "state":
            self._notify_tray()

    def broadcast(self, event_type: str, payload: dict[str, Any]) -> None:
        msg = f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        with self._sse_lock:
            dead = []
            for q in self._sse_clients:
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self._sse_clients.remove(q)

    def subscribe_sse(self) -> queue.Queue[str]:
        q: queue.Queue[str] = queue.Queue(maxsize=200)
        with self._sse_lock:
            self._sse_clients.append(q)
        return q

    def unsubscribe_sse(self, q: queue.Queue[str]) -> None:
        with self._sse_lock:
            if q in self._sse_clients:
                self._sse_clients.remove(q)

    def _sub_auto_update_loop(self) -> None:
        while not self._stop_bg.wait(300):
            try:
                now = int(time.time())
                for sub in self.db.list_subscriptions():
                    if not sub.get("auto_update") or not sub.get("enabled"):
                        continue
                    interval_sec = max(1, int(sub.get("update_interval_hours") or 6)) * 3600
                    if now - int(sub.get("last_updated") or 0) >= interval_sec:
                        self.refresh_subscription(int(sub["id"]))
            except Exception:
                pass

    # ------------------------------------------------------------------
    # High-Level Actions
    # ------------------------------------------------------------------

    def _startup_update_check(self) -> None:
        if self._stop_bg.wait(6.0):
            return
        try:
            self.run_update_check()
        except Exception:
            pass

    def run_update_check(self) -> dict[str, Any]:
        proxy_port = self.core.active_http_port if self.core.status == "connected" else None
        info = check_for_updates(proxy_http_port=proxy_port)
        self.update_info = info
        self.broadcast("update", info)
        return info

    def start_in_app_update_download(self, auto_install: bool = True) -> dict[str, Any]:
        with self._update_dl_lock:
            if self.update_download_state.get("status") == "downloading":
                return dict(self.update_download_state)
            info = self.update_info
            if not info.get("checked") or not info.get("download_url", "").lower().endswith(".exe"):
                info = self.run_update_check()
            dl_url = str(info.get("download_url") or "")
            if not dl_url.lower().endswith(".exe"):
                raise RuntimeError("No downloadable Windows update package found in release")
            ver = str(info.get("latest_version") or __version__)
            portable = bool(info.get("is_portable", is_portable_install()))
            exp_size = int(info.get("asset_size") or 0)
            self.update_download_state = {
                "status": "downloading",
                "percent": 1,
                "downloaded_bytes": 0,
                "total_bytes": exp_size,
                "speed_bps": 0,
                "version": ver,
                "file_path": "",
                "error": "",
            }
            self.broadcast("update_progress", dict(self.update_download_state))

        def _worker() -> None:
            proxy_port = self.core.active_http_port if self.core.status == "connected" else None

            def _on_prog(st: dict[str, Any]) -> None:
                self.update_download_state = dict(st)
                self.broadcast("update_progress", dict(st))

            try:
                path = download_update_in_app(
                    dl_url,
                    ver,
                    is_portable=portable,
                    expected_size=exp_size,
                    proxy_http_port=proxy_port,
                    on_progress=_on_prog,
                )
                self.core.log("INFO", f"Update v{ver} downloaded inside HidiRay -> {path.name}")
                if auto_install:
                    self.apply_downloaded_update()
            except Exception as exc:
                self.update_download_state = {
                    "status": "error",
                    "percent": 0,
                    "downloaded_bytes": 0,
                    "total_bytes": 0,
                    "speed_bps": 0,
                    "version": ver,
                    "file_path": "",
                    "error": str(exc),
                }
                self.broadcast("update_progress", dict(self.update_download_state))
                self.core.log("ERROR", f"In-app update download failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()
        return dict(self.update_download_state)

    def apply_downloaded_update(self) -> dict[str, Any]:
        fp_str = str(self.update_download_state.get("file_path") or "")
        fp = Path(fp_str) if fp_str else None
        if not fp or not fp.is_file():
            raise RuntimeError("Update file not downloaded yet")
        portable = bool(self.update_info.get("is_portable", is_portable_install()))
        self.update_download_state["status"] = "installing"
        self.broadcast("update_progress", dict(self.update_download_state))
        self.core.shutdown()
        ok = launch_downloaded_update(fp, is_portable=portable)
        if not ok:
            raise RuntimeError("Could not launch downloaded updater")

        def _exit_for_update() -> None:
            time.sleep(0.45)
            try:
                if self._quit_app_cb:
                    self._quit_app_cb()
            except Exception:
                pass
            os._exit(0)

        threading.Thread(target=_exit_for_update, daemon=True).start()
        return {"ok": True, "installing": True, "file": fp.name}

    def _is_tun_connected(self) -> bool:
        return self.core.status == "connected" and self.core.active_proxy_mode == "tun"

    def get_bootstrap(self) -> dict[str, Any]:
        settings = self.db.get_settings()
        settings["start_with_windows"] = get_start_with_windows()
        return {
            "version": __version__,
            "author": __author__,
            "github": __github__,
            "update": self.update_info,
            "update_download": self.update_download_state,
            "state": self.core.get_state(),
            "settings": settings,
            "subscriptions": self.db.list_subscriptions(),
            "groups": self.db.list_groups(),
            "configs": self.db.list_configs(),
            "routing_rules": self.db.list_routing_rules(),
            "cores": self.downloader.get_status(settings),
            "builtin_profiles": list(BUILTIN_PROFILES.values()),
            "psiphon_regions": PSIPHON_REGIONS,
            "logs": self.core.get_logs(250),
        }

    def connect_action(
        self,
        config_id: int | None = None,
        sub_id: int | None = None,
        auto_mode: bool | None = None,
        builtin_mode: str | None = None,
        psiphon_region: str | None = None,
    ) -> dict[str, Any]:
        if psiphon_region is not None:
            reg = str(psiphon_region).strip().upper()
            if reg not in VALID_PSIPHON_CODES:
                reg = ""
            self.db.update_settings({"psiphon_region": reg})
        settings = self.db.get_settings()
        rules = self.db.list_routing_rules()

        # Built-in free configless mode (MASQUE 1 / MASQUE 2 / Gool)
        explicit_builtin = str(builtin_mode).strip().lower() if builtin_mode is not None else None
        if explicit_builtin is not None:
            if explicit_builtin and get_builtin_profile(explicit_builtin):
                self.db.update_settings({"selected_builtin_mode": explicit_builtin})
                return self.core.connect(None, settings, routing_rules=rules, builtin_mode=explicit_builtin)
            else:
                self.db.update_settings({"selected_builtin_mode": ""})
        elif config_id is None and sub_id is None and not auto_mode:
            saved_builtin = str(settings.get("selected_builtin_mode") or "").strip().lower()
            if saved_builtin and get_builtin_profile(saved_builtin):
                return self.core.connect(None, settings, routing_rules=rules, builtin_mode=saved_builtin)

        use_auto = bool(settings.get("auto_select_mode")) if auto_mode is None else bool(auto_mode)
        target_sub_id = sub_id if sub_id is not None else settings.get("selected_sub_id")
        target_cfg_id = config_id if config_id is not None else settings.get("selected_config_id")

        auto_group: list[dict[str, Any]] | None = None
        chosen_cfg: dict[str, Any] | None = None

        if use_auto and target_sub_id:
            sub_nodes = self.db.list_configs(sub_id=int(target_sub_id))
            if not sub_nodes:
                raise ValueError("NO_NODES_IN_SUB")
            # Filter out fake panel info/status nodes (127.0.0.1, remaining-GB placeholders)
            real_nodes = [c for c in sub_nodes if not is_info_placeholder_node(c)]
            if real_nodes:
                sub_nodes = real_nodes

            # Sort by best known ping/delay so primary fallback is already fastest
            def _score(c: dict[str, Any]) -> int:
                rd = int(c.get("real_delay") or 0)
                tp = int(c.get("tcp_ping") or 0)
                if rd > 0:
                    return rd
                if tp > 0:
                    return tp + 1000
                if rd == -1 or tp == -1:
                    return 999999
                return 50000

            sub_nodes.sort(key=_score)
            chosen_cfg = sub_nodes[0]
            auto_group = sub_nodes
        else:
            if target_cfg_id:
                chosen_cfg = self.db.get_config(int(target_cfg_id))
            if not chosen_cfg:
                all_cfgs = self.db.list_configs()
                if not all_cfgs:
                    raise ValueError("NO_CONFIGS")
                chosen_cfg = all_cfgs[0]

        self.db.update_settings({
            "selected_config_id": chosen_cfg["id"],
            "selected_sub_id": chosen_cfg.get("sub_id") if not use_auto else target_sub_id,
            "selected_builtin_mode": "",
            "auto_select_mode": use_auto,
        })
        return self.core.connect(
            chosen_cfg,
            settings,
            routing_rules=rules,
            auto_group=auto_group,
            auto_sub_id=int(target_sub_id) if (use_auto and target_sub_id) else None,
        )

    def disconnect_action(self) -> dict[str, Any]:
        return self.core.disconnect()

    def reload_active_if_connected(self) -> None:
        """If currently connected, cleanly reload active core in background to apply updated routing/bypass rules."""
        if self.core.status != "connected":
            return

        def _reload() -> None:
            try:
                self.connect_action()
            except Exception as exc:
                self.core.log("WARNING", f"Could not auto-apply rule change: {exc}")

        threading.Thread(target=_reload, daemon=True).start()

    def refresh_subscription(self, sub_id: int) -> dict[str, Any]:
        sub = self.db.get_subscription(sub_id)
        if not sub:
            raise ValueError("Subscription not found")
        proxy_port = self.core.active_http_port if self.core.status == "connected" else None
        self.core.log("INFO", f"Updating subscription '{sub['name']}'...")
        res = fetch_subscription(
            sub["url"],
            user_agent=sub.get("user_agent") or "HiddifyNext/2.5.7",
            proxy_http_port=proxy_port,
        )
        patch: dict[str, Any] = {
            "upload": res["upload"],
            "download": res["download"],
            "total": res["total"],
            "expire": res["expire"],
            "support_url": res["support_url"],
            "web_page_url": res["web_page_url"],
            "last_updated": int(time.time()),
        }
        if res["update_interval"] > 0:
            patch["update_interval_hours"] = res["update_interval"]
        if sub["name"] in ("", "Subscription") and res["title"]:
            patch["name"] = res["title"]
        updated_sub = self.db.update_subscription(sub_id, patch)
        nodes = self.db.replace_subscription_configs(sub_id, res["configs"])
        self.core.log("INFO", f"Subscription '{updated_sub['name']}' updated: {len(nodes)} nodes.")
        self.broadcast("refresh", {"scope": "subscriptions"})
        return {"subscription": updated_sub, "nodes_count": len(nodes)}

    def add_subscription_and_fetch(self, data: dict[str, Any]) -> dict[str, Any]:
        raw_url = str(data.get("url") or "").strip()
        url = unwrap_subscription_url(raw_url) or raw_url
        if not url or not url.lower().startswith(("http://", "https://")):
            raise ValueError("INVALID_SUB_URL")
        proxy_port = self.core.active_http_port if self.core.status == "connected" else None
        res = fetch_subscription(
            url,
            user_agent=str(data.get("user_agent") or "HiddifyNext/2.5.7"),
            proxy_http_port=proxy_port,
        )
        if not res["configs"]:
            raise ValueError("SUB_EMPTY_NODES")
        sub_name = str(data.get("name") or "").strip() or res["title"] or "Subscription"
        sub = self.db.create_subscription({
            "name": sub_name,
            "url": url,
            "user_agent": str(data.get("user_agent") or "HiddifyNext/2.5.7"),
            "update_interval_hours": int(data.get("update_interval_hours") or res["update_interval"] or 6),
            "auto_update": bool(data.get("auto_update", True)),
            "upload": res["upload"],
            "download": res["download"],
            "total": res["total"],
            "expire": res["expire"],
            "support_url": res["support_url"],
            "web_page_url": res["web_page_url"],
            "last_updated": int(time.time()),
        })
        nodes = self.db.add_configs(res["configs"], sub_id=int(sub["id"]), is_manual=False)
        sub = self.db.get_subscription(int(sub["id"]))
        # Auto-select newly added subscription in Hiddify Auto mode so pressing Connect immediately uses it
        real_nodes = [c for c in nodes if not is_info_placeholder_node(c)] or nodes
        if real_nodes:
            self.db.update_settings({
                "selected_config_id": real_nodes[0]["id"],
                "selected_sub_id": sub["id"],
                "auto_select_mode": True,
            })
        self.core.log("INFO", f"Added subscription '{sub['name']}' with {len(nodes)} nodes.")
        self.broadcast("refresh", {"scope": "all"})
        if nodes:
            self.start_geo_resolve([int(c["id"]) for c in nodes])
        return {"type": "subscription", "subscription": sub, "nodes_count": len(nodes)}

    def smart_import(
        self,
        text: str,
        sub_id: int | None = None,
        auto_detect_sub: bool = True,
        is_manual: bool | None = None,
        group_id: int | None = None,
    ) -> dict[str, Any]:
        cleaned = (text or "").strip()
        if not cleaned:
            raise ValueError("EMPTY_INPUT")
        # When explicitly adding into an existing subscription or custom group, treat as manual config(s)
        effective_auto_sub = auto_detect_sub and (sub_id is None) and (group_id is None)
        manual_flag = True if (is_manual is None and (sub_id is not None or group_id is not None)) else is_manual

        # 1. Direct or wrapped subscription URL
        if effective_auto_sub and is_subscription_url(cleaned):
            return self.add_subscription_and_fetch({"url": cleaned})
        # 2. Try parsing proxy configs directly (URIs, Base64, Clash YAML, JSON, or Telegram post with URIs)
        parsed = parse_content(cleaned)
        if parsed:
            added = self.db.add_configs(
                parsed,
                sub_id=sub_id,
                is_manual=manual_flag if manual_flag is not None else True,
                group_id=group_id if sub_id is None else None,
            )
            real_added = [c for c in added if not is_info_placeholder_node(c)] or added
            if real_added and sub_id is None:
                self.db.update_settings({
                    "selected_config_id": real_added[0]["id"],
                    "selected_sub_id": None,
                    "auto_select_mode": False,
                })
            self.core.log("INFO", f"Imported {len(added)} config(s)" + (f" into subscription #{sub_id}." if sub_id else f" into group #{group_id}." if group_id else "."))
            self.broadcast("refresh", {"scope": "all" if (sub_id or group_id) else "configs"})
            if added:
                self.start_geo_resolve([int(c["id"]) for c in added])
            return {"type": "configs", "count": len(added), "configs": added, "sub_id": sub_id, "group_id": group_id}
        # 3. Fallback: embedded HTTP(S) subscription URL inside copied Telegram message
        if effective_auto_sub:
            extracted_url = unwrap_subscription_url(cleaned)
            if extracted_url:
                return self.add_subscription_and_fetch({"url": extracted_url})
        raise ValueError("NO_VALID_CONFIGS")

    def start_batch_tcp_test(self, ids: list[int] | None = None) -> dict[str, Any]:
        all_cfgs = self.db.list_configs()
        targets = [c for c in all_cfgs if (not ids or c["id"] in ids)]
        total = len(targets)
        counter = {"done": 0, "passed": 0}
        tun_on = self._is_tun_connected()

        def _worker() -> None:
            def _on_res(cid: int, ms: int) -> None:
                self.db.update_ping(cid, tcp_ping=ms)
                counter["done"] += 1
                if ms > 0:
                    counter["passed"] += 1
                self.broadcast("ping", {
                    "id": cid, "kind": "tcp", "value": ms,
                    "done": counter["done"], "total": total, "passed": counter["passed"],
                })

            batch_tcp_ping(targets, timeout=2.8, on_result=_on_res, tun_active=tun_on)
            self.broadcast("ping_done", {"kind": "tcp", "count": total, "passed": counter["passed"]})

        threading.Thread(target=_worker, daemon=True).start()
        return {"started": True, "count": total}

    def start_batch_real_test(self, ids: list[int] | None = None) -> dict[str, Any]:
        settings = self.db.get_settings()
        xray_path = self.downloader.get_core_path("xray", str(settings.get("custom_xray_path") or ""))
        sb_path = self.downloader.get_core_path("sing-box", str(settings.get("custom_singbox_path") or ""))
        if not xray_path and not sb_path:
            raise ValueError("CORE_NOT_INSTALLED:xray")

        all_cfgs = self.db.list_configs()
        targets = [c for c in all_cfgs if (not ids or c["id"] in ids)]
        total = len(targets)
        counter = {"done": 0, "passed": 0}
        test_url = str(settings.get("test_url") or "https://www.gstatic.com/generate_204")

        def _worker() -> None:
            def _on_res(cid: int, ms: int) -> None:
                self.db.update_ping(cid, real_delay=ms)
                counter["done"] += 1
                if ms > 0:
                    counter["passed"] += 1
                self.broadcast("ping", {
                    "id": cid, "kind": "real", "value": ms,
                    "done": counter["done"], "total": total, "passed": counter["passed"],
                })

            batch_real_delay(targets, xray_path, sb_path, settings, test_url=test_url, on_result=_on_res)
            self.broadcast("ping_done", {"kind": "real", "count": total, "passed": counter["passed"]})

        threading.Thread(target=_worker, daemon=True).start()
        return {"started": True, "count": total}

    def start_geo_resolve(self, ids: list[int] | None = None) -> dict[str, Any]:
        all_cfgs = self.db.list_configs()
        targets = [c for c in all_cfgs if (not ids or c["id"] in ids)]
        proxy_port = self.core.active_http_port if self.core.status == "connected" else None

        def _worker() -> None:
            def _on_geo(cid: int, cc: str, rip: str) -> None:
                try:
                    self.db.update_geo(cid, cc, rip)
                except Exception:
                    return
                self.broadcast("geo", {"id": cid, "country_code": cc, "resolved_ip": rip})

            batch_resolve_geo(targets, http_port=proxy_port, on_result=_on_geo)
            self.broadcast("geo_done", {"count": len(targets)})

        threading.Thread(target=_worker, daemon=True).start()
        return {"started": True, "count": len(targets)}

    def start_speedtest(self) -> dict[str, Any]:
        if self.speedtest_state.get("running"):
            return self.speedtest_state
        self._speedtest_cancel.clear()
        proxy_port = self.core.active_http_port if self.core.status == "connected" else None
        settings = self.db.get_settings()
        test_url = str(settings.get("test_url") or "https://www.gstatic.com/generate_204")

        def _on_upd(st: dict[str, Any]) -> None:
            self.speedtest_state = st
            self.broadcast("speedtest", st)

        def _worker() -> None:
            run_speed_test(proxy_port, self._speedtest_cancel, _on_upd, test_url=test_url)

        threading.Thread(target=_worker, daemon=True).start()
        return {"started": True}

    def stop_speedtest(self) -> dict[str, Any]:
        self._speedtest_cancel.set()
        return {"stopping": True}

    def find_and_connect_fastest(self, ids: list[int] | None = None, auto_connect: bool = True) -> dict[str, Any]:
        """Run ultra-fast concurrent TCP ping, return top ranked servers, and optionally connect to #1."""
        all_cfgs = self.db.list_configs()
        targets = [c for c in all_cfgs if (not ids or c["id"] in ids) and not is_info_placeholder_node(c)]
        if not targets:
            raise ValueError("NO_CONFIGS")

        total = len(targets)
        counter = {"done": 0, "passed": 0}

        def _on_tcp(cid: int, ms: int) -> None:
            self.db.update_ping(cid, tcp_ping=ms)
            counter["done"] += 1
            if ms > 0:
                counter["passed"] += 1
            self.broadcast("ping", {
                "id": cid, "kind": "tcp", "value": ms,
                "done": counter["done"], "total": total, "passed": counter["passed"],
            })

        scores = batch_tcp_ping(targets, timeout=2.5, on_result=_on_tcp, tun_active=self._is_tun_connected())
        valid = [(cid, ms) for cid, ms in scores.items() if ms > 0]
        self.broadcast("ping_done", {"kind": "tcp", "count": total, "passed": len(valid)})
        if not valid:
            return {"found": False, "best": None, "top": []}

        valid.sort(key=lambda x: x[1])
        # Verify real end-to-end proxy delay on top 6 TCP candidates when cores are available
        # so "Find Best" prefers configs that ACTUALLY pass traffic after connecting (not fake open TCP ports)!
        settings = self.db.get_settings()
        xray_path = self.downloader.get_core_path("xray", str(settings.get("custom_xray_path") or ""))
        sb_path = self.downloader.get_core_path("sing-box", str(settings.get("custom_singbox_path") or ""))
        if (xray_path or sb_path) and len(valid) > 1:
            shortlist = [c for c in (self.db.get_config(cid) for cid, _ in valid[:6]) if c]
            if shortlist:
                test_url = str(settings.get("test_url") or "https://www.gstatic.com/generate_204")
                real_scores = batch_real_delay(shortlist, xray_path, sb_path, settings, test_url=test_url, timeout=4.5)
                for cid, rms in real_scores.items():
                    self.db.update_ping(cid, real_delay=rms)
                real_valid = sorted([(cid, rms) for cid, rms in real_scores.items() if rms > 0], key=lambda x: x[1])
                if real_valid:
                    # Put real-verified servers first!
                    real_ids = {cid for cid, _ in real_valid}
                    valid = real_valid + [(cid, ms) for cid, ms in valid if cid not in real_ids]

        top_cfgs = []
        for cid, ms in valid[:5]:
            c = self.db.get_config(cid)
            if c:
                top_cfgs.append(c)

        best_id, best_ms = valid[0]
        best_cfg = top_cfgs[0] if top_cfgs else self.db.get_config(best_id)
        conn_state = None
        if auto_connect and best_cfg:
            conn_state = self.connect_action(config_id=best_id, auto_mode=False)
        return {"found": True, "best": best_cfg, "delay": best_ms, "top": top_cfgs, "state": conn_state}

    def make_qr_data_url(self, text: str) -> str:
        import qrcode  # Lazy import to speed up startup & lower base RAM
        img = qrcode.make(text)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"

    def shutdown(self) -> None:
        self._stop_bg.set()
        self.core.shutdown()
        self.db.close()


# ===========================================================================
# HTTP Handler
# ===========================================================================

def _make_handler(app: HidiRayApp):
    class HidiRayRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            # Keep stdout clean
            return

        def _send_json(self, data: Any, status: int = 200) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8", errors="replace"))

        def _serve_static(self, rel_path: str) -> None:
            rel = rel_path.lstrip("/") or "index.html"
            target = (FRONTEND_DIR / rel).resolve()
            if not str(target).startswith(str(FRONTEND_DIR.resolve())) or not target.is_file():
                target = FRONTEND_DIR / "index.html"
            if not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Frontend asset not found")
                return
            mime, _ = mimetypes.guess_type(str(target))
            if target.suffix == ".js":
                mime = "application/javascript; charset=utf-8"
            elif target.suffix == ".css":
                mime = "text/css; charset=utf-8"
            elif target.suffix == ".html":
                mime = "text/html; charset=utf-8"
            elif not mime:
                mime = "application/octet-stream"
            data = target.read_bytes()
            if target.name == "index.html":
                try:
                    st = app.db.get_settings()
                    lang = "en" if str(st.get("language") or "fa").lower() == "en" else "fa"
                    direction = "ltr" if lang == "en" else "rtl"
                    raw_theme = str(st.get("theme") or "midnight").lower()
                    alias = {
                        "dark": "emerald", "matrix": "emerald", "cyber": "cyber_neon",
                        "ocean": "midnight", "nord": "midnight", "light": "cloud",
                        "sunset": "volcanic", "sunset_vpn": "volcanic",
                    }
                    theme = alias.get(raw_theme, raw_theme)
                    if theme not in ("midnight", "cyber_neon", "volcanic", "venom", "neon", "emerald", "galaxy", "amoled", "cloud"):
                        theme = "midnight"
                    lite_attr = ' class="lite-mode"' if st.get("lite_mode") else ""
                    html_txt = data.decode("utf-8")
                    html_txt = html_txt.replace(
                        '<html lang="fa" dir="rtl" data-theme="dark">',
                        f'<html lang="{lang}" dir="{direction}" data-theme="{theme}"{lite_attr}>',
                        1,
                    )
                    init_js = f'<script>window.__INIT_LANG={json.dumps(lang)};window.__INIT_THEME={json.dumps(theme)};</script>'
                    html_txt = html_txt.replace("</head>", f"  {init_js}\n</head>", 1)
                    data = html_txt.encode("utf-8")
                except Exception:
                    pass
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def _handle_sse(self) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            q = app.subscribe_sse()
            try:
                # Initial hello
                self.wfile.write(b": connected\n\n")
                self.wfile.flush()
                while True:
                    try:
                        chunk = q.get(timeout=15)
                        self.wfile.write(chunk.encode("utf-8"))
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": heartbeat\n\n")
                        self.wfile.flush()
            except Exception:
                pass
            finally:
                app.unsubscribe_sse(q)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                if path == "/api/events":
                    self._handle_sse()
                    return
                if path == "/api/bootstrap":
                    self._send_json(app.get_bootstrap())
                    return
                if path == "/api/state":
                    self._send_json(app.core.get_state())
                    return
                if path == "/api/settings":
                    st = app.db.get_settings()
                    st["start_with_windows"] = get_start_with_windows()
                    self._send_json(st)
                    return
                if path == "/api/subscriptions":
                    self._send_json(app.db.list_subscriptions())
                    return
                if path == "/api/groups":
                    self._send_json(app.db.list_groups())
                    return
                if path == "/pac/proxy.pac":
                    st = app.db.get_settings()
                    rules = app.db.list_routing_rules()
                    http_p = app.core.active_http_port or int(st.get("http_port") or 10809)
                    socks_p = app.core.active_socks_port or int(st.get("socks_port") or 10808)
                    pac_js = generate_pac_script(
                        http_port=http_p,
                        socks_port=socks_p,
                        routing_rules=rules,
                        routing_preset=str(st.get("routing_preset") or "bypass_iran"),
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-ns-proxy-autoconfig; charset=utf-8")
                    self.send_header("Content-Length", str(len(pac_js)))
                    self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
                    self.end_headers()
                    self.wfile.write(pac_js)
                    return
                if path == "/api/pac/info":
                    self._send_json({
                        "pac_url": app.core.active_pac_url or (f"{app.core.pac_base_url}/pac/proxy.pac" if app.core.pac_base_url else ""),
                        "iran_domain_count": len(IRAN_DIRECT_DOMAINS),
                        "active": app.core.status == "connected" and app.core.active_proxy_mode == "pac",
                    })
                    return
                if path == "/api/update/check":
                    self._send_json(app.update_info if app.update_info.get("checked") else app.run_update_check())
                    return
                if path == "/api/update/status":
                    self._send_json(app.update_download_state)
                    return
                if path == "/api/configs":
                    qs = parse_qs(parsed.query)
                    if "group_id" in qs:
                        self._send_json(app.db.list_configs(group_id=int(qs["group_id"][0])))
                    elif "only_single" in qs:
                        self._send_json(app.db.list_configs(only_single=True))
                    elif "sub_id" in qs:
                        self._send_json(app.db.list_configs(sub_id=int(qs["sub_id"][0])))
                    else:
                        self._send_json(app.db.list_configs())
                    return
                m = re.match(r"^/api/configs/(\d+)/qr$", path)
                if m:
                    cfg = app.db.get_config(int(m.group(1)))
                    if not cfg:
                        self._send_json({"error": "Not found"}, 404)
                        return
                    uri = cfg.get("raw_uri") or config_to_uri(cfg)
                    self._send_json({"uri": uri, "qr": app.make_qr_data_url(uri)})
                    return
                m = re.match(r"^/api/subscriptions/(\d+)/qr$", path)
                if m:
                    sub = app.db.get_subscription(int(m.group(1)))
                    if not sub:
                        self._send_json({"error": "Not found"}, 404)
                        return
                    self._send_json({"uri": sub["url"], "qr": app.make_qr_data_url(sub["url"])})
                    return
                if path == "/api/routing":
                    self._send_json(app.db.list_routing_rules())
                    return
                if path == "/api/cores":
                    self._send_json(app.downloader.get_status(app.db.get_settings()))
                    return
                if path == "/api/logs":
                    self._send_json(app.core.get_logs(400))
                    return
                if path == "/api/active-config":
                    self._send_json({"core": app.core.active_core, "config": app.core.active_config_json})
                    return
                if path == "/api/test/ip":
                    port = app.core.active_http_port if app.core.status == "connected" else None
                    self._send_json(check_external_ip(http_port=port))
                    return
                if path == "/api/speedtest/status":
                    self._send_json(app.speedtest_state)
                    return
                if path == "/api/backup/export":
                    self._send_json(app.db.export_backup())
                    return
                if path == "/api/system/clipboard-read":
                    self._send_json({"text": get_clipboard_text()})
                    return
                if path == "/api/system/apps":
                    self._send_json({"apps": list_running_apps()})
                    return
                if not path.startswith("/api/"):
                    self._serve_static(path)
                    return
                self._send_json({"error": "Endpoint not found"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json()

                if path == "/api/connect":
                    state = app.connect_action(
                        config_id=body.get("config_id"),
                        sub_id=body.get("sub_id"),
                        auto_mode=body.get("auto_mode"),
                        builtin_mode=body.get("builtin_mode"),
                        psiphon_region=body.get("psiphon_region"),
                    )
                    self._send_json(state)
                    return

                if path == "/api/disconnect":
                    self._send_json(app.disconnect_action())
                    return

                if path == "/api/mode":
                    mode = str(body.get("proxy_mode") or "system").lower()
                    if mode not in ("system", "pac", "tun", "manual"):
                        self._send_json({"error": "Invalid proxy mode"}, 400)
                        return
                    app.db.update_settings({"proxy_mode": mode})
                    if app.core.status == "connected":
                        state = app.connect_action()
                        self._send_json({"proxy_mode": mode, "state": state})
                    else:
                        app.core.active_proxy_mode = mode
                        self._send_json({"proxy_mode": mode, "state": app.core.get_state()})
                    return

                if path == "/api/subscriptions":
                    self._send_json(app.add_subscription_and_fetch(body), 201)
                    return

                if path == "/api/subscriptions/update-all":
                    results = []
                    for s in app.db.list_subscriptions():
                        try:
                            results.append(app.refresh_subscription(int(s["id"])))
                        except Exception as e:
                            results.append({"id": s["id"], "error": str(e)})
                    self._send_json({"updated": results})
                    return

                m = re.match(r"^/api/subscriptions/(\d+)/update$", path)
                if m:
                    self._send_json(app.refresh_subscription(int(m.group(1))))
                    return

                if path == "/api/update/check":
                    self._send_json(app.run_update_check())
                    return

                if path == "/api/update/download":
                    auto_inst = bool(body.get("auto_install", True))
                    self._send_json(app.start_in_app_update_download(auto_install=auto_inst))
                    return

                if path == "/api/update/install":
                    self._send_json(app.apply_downloaded_update())
                    return

                if path == "/api/groups":
                    grp = app.db.create_group(str(body.get("name") or ""), str(body.get("icon") or "📁"))
                    app.broadcast("refresh", {"scope": "all"})
                    self._send_json(grp, 201)
                    return

                if path == "/api/configs":
                    target_sub = body.get("sub_id")
                    target_sub = int(target_sub) if target_sub not in (None, "", 0, "0") else None
                    target_grp = body.get("group_id")
                    target_grp = int(target_grp) if (target_sub is None and target_grp not in (None, "", 0, "0")) else None
                    created = app.db.add_configs(
                        [body],
                        sub_id=target_sub,
                        is_manual=bool(body.get("is_manual", True)),
                        group_id=target_grp,
                    )
                    app.broadcast("refresh", {"scope": "all" if (target_sub or target_grp) else "configs"})
                    self._send_json(created[0] if created else {}, 201)
                    return

                if path == "/api/configs/import":
                    target_sub = body.get("sub_id")
                    target_sub = int(target_sub) if target_sub not in (None, "", 0, "0") else None
                    target_grp = body.get("group_id")
                    target_grp = int(target_grp) if (target_sub is None and target_grp not in (None, "", 0, "0")) else None
                    res = app.smart_import(
                        str(body.get("text") or ""),
                        sub_id=target_sub,
                        auto_detect_sub=bool(body.get("auto_detect_sub", target_sub is None and target_grp is None)),
                        is_manual=True if (target_sub is not None or target_grp is not None) else None,
                        group_id=target_grp,
                    )
                    self._send_json(res, 201)
                    return

                if path == "/api/configs/import-clipboard":
                    clip = get_clipboard_text()
                    target_sub = body.get("sub_id")
                    target_sub = int(target_sub) if target_sub not in (None, "", 0, "0") else None
                    target_grp = body.get("group_id")
                    target_grp = int(target_grp) if (target_sub is None and target_grp not in (None, "", 0, "0")) else None
                    res = app.smart_import(
                        clip,
                        sub_id=target_sub,
                        auto_detect_sub=bool(body.get("auto_detect_sub", target_sub is None and target_grp is None)),
                        is_manual=True if (target_sub is not None or target_grp is not None) else None,
                        group_id=target_grp,
                    )
                    self._send_json(res, 201)
                    return

                if path == "/api/configs/batch-delete":
                    ids = [int(i) for i in (body.get("ids") or [])]
                    deleted = app.db.delete_configs_batch(ids)
                    app.broadcast("refresh", {"scope": "configs"})
                    self._send_json({"deleted": deleted})
                    return

                if path == "/api/configs/dedup":
                    deleted = app.db.deduplicate_configs(
                        sub_id=body.get("sub_id"),
                        only_single=bool(body.get("only_single", False)),
                        group_id=body.get("group_id"),
                    )
                    app.broadcast("refresh", {"scope": "configs"})
                    self._send_json({"deleted": deleted})
                    return

                if path == "/api/configs/remove-dead":
                    deleted = app.db.remove_dead_configs(
                        sub_id=body.get("sub_id"),
                        only_single=bool(body.get("only_single", False)),
                        group_id=body.get("group_id"),
                    )
                    app.broadcast("refresh", {"scope": "configs"})
                    self._send_json({"deleted": deleted})
                    return

                if path == "/api/configs/export":
                    ids = [int(i) for i in (body.get("ids") or [])]
                    cfgs = [app.db.get_config(i) for i in ids]
                    uris = [c["raw_uri"] or config_to_uri(c) for c in cfgs if c]
                    joined = "\n".join(uris)
                    if body.get("copy"):
                        set_clipboard_text(joined)
                    self._send_json({"count": len(uris), "text": joined})
                    return

                m = re.match(r"^/api/configs/(\d+)/duplicate$", path)
                if m:
                    orig = app.db.get_config(int(m.group(1)))
                    if not orig:
                        self._send_json({"error": "Not found"}, 404)
                        return
                    dup = dict(orig)
                    dup.pop("id", None)
                    dup["name"] = f"{orig['name']} (Copy)"
                    dup["sub_id"] = None  # Duplicates go to Single Configs for editing
                    created = app.db.add_configs([dup], sub_id=None)
                    app.broadcast("refresh", {"scope": "configs"})
                    self._send_json(created[0], 201)
                    return

                m = re.match(r"^/api/configs/(\d+)/pin$", path)
                if m:
                    orig = app.db.get_config(int(m.group(1)))
                    if not orig:
                        self._send_json({"error": "Not found"}, 404)
                        return
                    updated = app.db.update_config(int(m.group(1)), {"is_pinned": not orig["is_pinned"], "keep_raw_uri": True})
                    self._send_json(updated)
                    return

                m = re.match(r"^/api/configs/(\d+)/preview-json$", path)
                if m:
                    cfg = app.db.get_config(int(m.group(1)))
                    if not cfg:
                        self._send_json({"error": "Not found"}, 404)
                        return
                    settings = app.db.get_settings()
                    rules = app.db.list_routing_rules()
                    forced = str(body.get("core") or "")
                    avail = app.downloader.get_status(settings)
                    core = forced if forced in ("xray", "sing-box") else choose_core(cfg, settings, avail, routing_rules=rules)
                    if core == "xray":
                        doc = build_xray_config(cfg, settings, routing_rules=rules)
                    else:
                        doc = build_singbox_config(cfg, settings, routing_rules=rules)
                    self._send_json({"core": core, "config": doc})
                    return

                if path == "/api/test/tcp":
                    ids = [int(i) for i in (body.get("ids") or [])] or None
                    self._send_json(app.start_batch_tcp_test(ids))
                    return

                if path == "/api/test/real":
                    ids = [int(i) for i in (body.get("ids") or [])] or None
                    self._send_json(app.start_batch_real_test(ids))
                    return

                if path == "/api/test/find-best":
                    ids = [int(i) for i in (body.get("ids") or [])] or None
                    res = app.find_and_connect_fastest(ids=ids, auto_connect=bool(body.get("connect", True)))
                    self._send_json(res)
                    return

                if path == "/api/configs/resolve-geo":
                    ids = [int(i) for i in (body.get("ids") or [])] or None
                    self._send_json(app.start_geo_resolve(ids))
                    return

                if path == "/api/speedtest/start":
                    self._send_json(app.start_speedtest())
                    return

                if path == "/api/speedtest/stop":
                    self._send_json(app.stop_speedtest())
                    return

                if path == "/api/test/health":
                    port = app.core.active_http_port if app.core.status == "connected" else None
                    test_url = str(app.db.get_settings().get("test_url") or "https://www.gstatic.com/generate_204")
                    res = check_connection_health(
                        http_port=port,
                        test_url=test_url,
                        tun_active=app._is_tun_connected(),
                    )
                    self._send_json(res)
                    return

                if path == "/api/test/active":
                    target_cfg = app.core.active_config
                    if not target_cfg:
                        sel_id = app.db.get_settings().get("selected_config_id")
                        if sel_id:
                            target_cfg = app.db.get_config(int(sel_id))
                    if not target_cfg:
                        self._send_json({"delay": -1, "error": "No server selected"})
                        return
                    # When connected, ALWAYS measure genuine end-to-end delay through the active tunnel
                    # (never overwrite a valid pre-connect tcp_ping with a broken TUN/auto-node -1!)
                    if app.core.status == "connected" and app.core.active_http_port:
                        test_url = str(app.db.get_settings().get("test_url") or "https://www.gstatic.com/generate_204")
                        real_ms = test_active_delay(app.core.active_http_port, test_url=test_url, timeout=4.5)
                        if real_ms <= 0:
                            time.sleep(0.5)
                            real_ms = test_active_delay(app.core.active_http_port, test_url=test_url, timeout=4.0)
                        cid = int(target_cfg.get("id") or 0)
                        if cid > 0 and real_ms > 0:
                            app.db.update_ping(cid, real_delay=real_ms)
                        self._send_json({"delay": real_ms, "kind": "real", "id": target_cfg.get("id")})
                        return

                    ms = test_tcp_ping(
                        str(target_cfg.get("address", "")),
                        int(target_cfg.get("port") or 443),
                        timeout=2.8,
                        tun_active=False,
                        fallback_ip=str(target_cfg.get("resolved_ip") or ""),
                        sni_hint=str(target_cfg.get("sni") or ""),
                    )
                    cid = int(target_cfg.get("id") or 0)
                    if cid > 0 and ms > 0:
                        app.db.update_ping(cid, tcp_ping=ms)
                    self._send_json({"delay": ms, "kind": "tcp", "id": target_cfg.get("id")})
                    return

                if path == "/api/routing":
                    raw_type = str(body.get("rule_type") or "domain").lower()
                    raw_val = str(body.get("value") or "").strip()
                    norm_type, norm_val = normalize_rule_input(raw_type, raw_val)
                    if not norm_val:
                        self._send_json({"error": "EMPTY_INPUT"}, 400)
                        return
                    payload = dict(body)
                    payload["rule_type"] = norm_type
                    payload["value"] = norm_val
                    if not payload.get("name"):
                        payload["name"] = norm_val.replace("domain:", "").split(",")[0][:32]
                    rule = app.db.create_routing_rule(payload)
                    app.reload_active_if_connected()
                    self._send_json(rule, 201)
                    return

                if path == "/api/system/browse-app":
                    chosen = browse_exe_file("Select Application (.exe)")
                    self._send_json({
                        "path": chosen,
                        "name": Path(chosen).name if chosen else "",
                    })
                    return

                if path == "/api/cores/download":
                    target = str(body.get("target") or "")

                    def _notify():
                        app.broadcast("cores", app.downloader.get_status(app.db.get_settings()))

                    if target in ("xray", "sing-box"):
                        ok = app.downloader.start_download_core(target, on_done=_notify)
                    elif target == "geo":
                        ok = app.downloader.start_download_geo(on_done=_notify)
                    else:
                        self._send_json({"error": "Invalid target"}, 400)
                        return
                    self._send_json({"started": ok, "cores": app.downloader.get_status(app.db.get_settings())})
                    return

                if path == "/api/system/browse-core":
                    core_name = str(body.get("core") or "xray")
                    chosen = browse_exe_file(f"Select {core_name}.exe")
                    if chosen:
                        key = "custom_xray_path" if core_name == "xray" else "custom_singbox_path"
                        app.db.update_settings({key: chosen})
                        app.broadcast("cores", app.downloader.get_status(app.db.get_settings()))
                    self._send_json({"path": chosen, "cores": app.downloader.get_status(app.db.get_settings())})
                    return

                if path == "/api/system/relaunch-admin":
                    # Persist TUN mode before relaunching so the elevated window opens ready for TUN
                    app.db.update_settings({"proxy_mode": "tun"})
                    ok = relaunch_as_admin(["--replace"])
                    self._send_json({"ok": ok})
                    if ok and app._quit_app_cb:
                        # Cleanly close this old non-admin instance so only the new Admin instance stays open!
                        def _delayed_exit():
                            time.sleep(0.35)
                            try:
                                app._quit_app_cb()
                            except Exception:
                                pass
                        threading.Thread(target=_delayed_exit, daemon=True).start()
                    return

                if path == "/api/system/show":
                    if app._show_window_cb:
                        threading.Thread(target=app._show_window_cb, daemon=True).start()
                    self._send_json({"ok": True})
                    return

                if path == "/api/system/quit":
                    self._send_json({"ok": True})
                    if app._quit_app_cb:
                        def _exit_now():
                            time.sleep(0.15)
                            try:
                                app._quit_app_cb()
                            except Exception:
                                pass
                        threading.Thread(target=_exit_now, daemon=True).start()
                    return

                if path == "/api/system/clipboard-copy":
                    ok = set_clipboard_text(str(body.get("text") or ""))
                    self._send_json({"ok": ok})
                    return

                if path == "/api/system/open-url":
                    import webbrowser
                    u = str(body.get("url") or "").strip()
                    if u.startswith(("https://", "http://")):
                        webbrowser.open(u)
                        self._send_json({"ok": True})
                    else:
                        self._send_json({"error": "Invalid URL"}, 400)
                    return

                if path == "/api/backup/import":
                    counts = app.db.import_backup(body)
                    app.broadcast("refresh", {"scope": "all"})
                    self._send_json(counts)
                    return

                self._send_json({"error": "Endpoint not found"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)

        def do_PUT(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json()

                if path == "/api/settings":
                    if "start_with_windows" in body:
                        set_start_with_windows(bool(body["start_with_windows"]))
                    updated = app.db.update_settings(body)
                    updated["start_with_windows"] = get_start_with_windows()
                    app._notify_tray()
                    self._send_json(updated)
                    return

                m = re.match(r"^/api/subscriptions/(\d+)$", path)
                if m:
                    updated = app.db.update_subscription(int(m.group(1)), body)
                    self._send_json(updated or {}, 200 if updated else 404)
                    return

                m = re.match(r"^/api/groups/(\d+)$", path)
                if m:
                    updated = app.db.update_group(int(m.group(1)), body)
                    app.broadcast("refresh", {"scope": "all"})
                    self._send_json(updated or {}, 200 if updated else 404)
                    return

                m = re.match(r"^/api/configs/(\d+)$", path)
                if m:
                    updated = app.db.update_config(int(m.group(1)), body)
                    self._send_json(updated or {}, 200 if updated else 404)
                    return

                m = re.match(r"^/api/routing/(\d+)$", path)
                if m:
                    patch = dict(body)
                    if "value" in patch:
                        norm_type, norm_val = normalize_rule_input(
                            str(patch.get("rule_type") or "domain"),
                            str(patch.get("value") or ""),
                        )
                        patch["rule_type"] = norm_type
                        patch["value"] = norm_val
                    updated = app.db.update_routing_rule(int(m.group(1)), patch)
                    if updated:
                        app.reload_active_if_connected()
                    self._send_json(updated or {}, 200 if updated else 404)
                    return

                self._send_json({"error": "Endpoint not found"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                if path == "/api/logs":
                    app.core.clear_logs()
                    self._send_json({"cleared": True})
                    return

                m = re.match(r"^/api/subscriptions/(\d+)$", path)
                if m:
                    ok = app.db.delete_subscription(int(m.group(1)))
                    app.broadcast("refresh", {"scope": "all"})
                    self._send_json({"deleted": ok})
                    return

                m = re.match(r"^/api/groups/(\d+)$", path)
                if m:
                    ok = app.db.delete_group(int(m.group(1)))
                    app.broadcast("refresh", {"scope": "all"})
                    self._send_json({"deleted": ok})
                    return

                m = re.match(r"^/api/configs/(\d+)$", path)
                if m:
                    ok = app.db.delete_config(int(m.group(1)))
                    app.broadcast("refresh", {"scope": "configs"})
                    self._send_json({"deleted": ok})
                    return

                m = re.match(r"^/api/routing/(\d+)$", path)
                if m:
                    ok = app.db.delete_routing_rule(int(m.group(1)))
                    if ok:
                        app.reload_active_if_connected()
                    self._send_json({"deleted": ok})
                    return

                self._send_json({"error": "Endpoint not found"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 400)

    return HidiRayRequestHandler


def find_free_port(preferred: int = 18890) -> int:
    for port in (preferred, 0):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
        except OSError:
            continue
    return 18891


def start_server(app: HidiRayApp, port: int | None = None) -> tuple[ThreadingHTTPServer, int]:
    actual_port = port or find_free_port(18890)
    server = ThreadingHTTPServer(("127.0.0.1", actual_port), _make_handler(app))
    server.daemon_threads = True
    app.core.pac_base_url = f"http://127.0.0.1:{actual_port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, actual_port
