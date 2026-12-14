"""SQLite persistence layer for HidiRay (subscriptions, single configs, rules, settings)."""
from __future__ import annotations

import contextlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Iterator

from backend.parsers import compute_fingerprint, config_to_uri, extract_flag
from backend.paths import DB_PATH, ensure_dirs
from backend.sysproxy import DEFAULT_BYPASS

DEFAULT_SETTINGS: dict[str, Any] = {
    "language": "fa",
    "theme": "dark",
    "proxy_mode": "system",          # system | tun | manual
    "core_engine": "auto",           # auto | xray | sing-box
    "routing_preset": "bypass_iran", # global | bypass_iran | bypass_lan | direct
    "adblock_enabled": True,
    "socks_port": 10808,
    "http_port": 10809,
    "allow_lan": False,
    "system_proxy_bypass": DEFAULT_BYPASS,
    "fragment_enabled": False,
    "fragment_packets": "tlshello",
    "fragment_length": "10-30",
    "fragment_interval": "10-20",
    "mux_enabled": False,
    "mux_concurrency": 8,
    "sniffing_enabled": True,
    "allow_insecure": False,
    "remote_dns": "1.1.1.1",
    "direct_dns": "8.8.8.8",
    "tun_stack": "mixed",
    "tun_mtu": 1400,
    "tun_strict_route": True,
    "test_url": "https://www.gstatic.com/generate_204",
    "log_level": "warning",
    "close_to_tray": True,
    "start_with_windows": False,
    "auto_connect": False,
    "auto_reconnect": True,
    "lite_mode": False,
    "custom_xray_path": "",
    "custom_singbox_path": "",
    "selected_config_id": None,
    "selected_sub_id": None,
    "selected_builtin_mode": "",
    "psiphon_region": "",
    "auto_select_mode": False,
    "window_width": 960,
    "window_height": 640,
    "window_x": None,
    "window_y": None,
}


class Database:
    """Thread-safe SQLite repository."""

    def __init__(self, db_path: Path | None = None):
        ensure_dirs()
        self.db_path = db_path or DB_PATH
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._init_schema()

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            conn = sqlite3.connect(str(self.db_path), timeout=15, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            conn.execute("PRAGMA cache_size = -2000")
            conn.execute("PRAGMA temp_store = MEMORY")
            self._conn = conn
        return self._conn

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = self._get_conn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                except Exception:
                    pass
                try:
                    self._conn.close()
                except Exception:
                    pass
                self._conn = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS subscriptions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL,
                    user_agent TEXT DEFAULT 'HiddifyNext/2.5.7',
                    update_interval_hours INTEGER DEFAULT 6,
                    auto_update INTEGER DEFAULT 1,
                    upload INTEGER DEFAULT 0,
                    download INTEGER DEFAULT 0,
                    total INTEGER DEFAULT 0,
                    expire INTEGER DEFAULT 0,
                    support_url TEXT DEFAULT '',
                    web_page_url TEXT DEFAULT '',
                    last_updated INTEGER DEFAULT 0,
                    enabled INTEGER DEFAULT 1,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS config_groups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    icon TEXT DEFAULT '📁',
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS configs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sub_id INTEGER REFERENCES subscriptions(id) ON DELETE CASCADE,
                    group_id INTEGER REFERENCES config_groups(id) ON DELETE CASCADE,
                    group_name TEXT DEFAULT '',
                    name TEXT NOT NULL,
                    protocol TEXT NOT NULL,
                    address TEXT NOT NULL,
                    port INTEGER NOT NULL DEFAULT 443,
                    uuid TEXT DEFAULT '',
                    password TEXT DEFAULT '',
                    method TEXT DEFAULT '',
                    encryption TEXT DEFAULT '',
                    flow TEXT DEFAULT '',
                    alter_id INTEGER DEFAULT 0,
                    network TEXT DEFAULT 'tcp',
                    header_type TEXT DEFAULT '',
                    host TEXT DEFAULT '',
                    path TEXT DEFAULT '',
                    service_name TEXT DEFAULT '',
                    grpc_mode TEXT DEFAULT 'gun',
                    security TEXT DEFAULT 'none',
                    sni TEXT DEFAULT '',
                    fingerprint TEXT DEFAULT '',
                    alpn TEXT DEFAULT '',
                    allow_insecure INTEGER DEFAULT 0,
                    pbk TEXT DEFAULT '',
                    sid TEXT DEFAULT '',
                    spx TEXT DEFAULT '',
                    extra_json TEXT DEFAULT '{}',
                    raw_uri TEXT DEFAULT '',
                    raw_outbound_json TEXT DEFAULT '',
                    flag TEXT DEFAULT '',
                    country_code TEXT DEFAULT '',
                    resolved_ip TEXT DEFAULT '',
                    dedup_key TEXT DEFAULT '',
                    tcp_ping INTEGER DEFAULT 0,
                    real_delay INTEGER DEFAULT 0,
                    is_pinned INTEGER DEFAULT 0,
                    is_manual INTEGER DEFAULT 0,
                    last_tested INTEGER DEFAULT 0,
                    created_at INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS routing_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL DEFAULT '',
                    rule_type TEXT NOT NULL DEFAULT 'domain',
                    value TEXT NOT NULL,
                    action TEXT NOT NULL DEFAULT 'direct',
                    enabled INTEGER DEFAULT 1,
                    priority INTEGER DEFAULT 100
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL
                );
            """)
            # Seed default settings if absent
            for k, v in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings(key, value_json) VALUES (?, ?)",
                    (k, json.dumps(v, ensure_ascii=False)),
                )
            # Safe schema migrations for existing DBs
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(configs)").fetchall()}
            if "country_code" not in cols:
                conn.execute("ALTER TABLE configs ADD COLUMN country_code TEXT DEFAULT ''")
            if "resolved_ip" not in cols:
                conn.execute("ALTER TABLE configs ADD COLUMN resolved_ip TEXT DEFAULT ''")
            if "is_manual" not in cols:
                conn.execute("ALTER TABLE configs ADD COLUMN is_manual INTEGER DEFAULT 0")
                conn.execute("UPDATE configs SET is_manual = 1 WHERE sub_id IS NULL")
            if "group_id" not in cols:
                conn.execute("ALTER TABLE configs ADD COLUMN group_id INTEGER DEFAULT NULL")
            # Seed helpful starter custom routing rules only on brand-new DB
            count_rules = conn.execute("SELECT COUNT(*) FROM routing_rules").fetchone()[0]
            if count_rules == 0:
                starter_rules = [
                    ("Iranian Banking & Local", "domain", "domain:shaparak.ir,domain:bmi.ir,domain:bankmellat.ir", "direct", 1, 10),
                    ("Telegram & YouTube via Proxy", "domain", "domain:telegram.org,domain:t.me,domain:youtube.com,domain:googlevideo.com", "proxy", 1, 20),
                ]
                conn.executemany(
                    "INSERT INTO routing_rules(name, rule_type, value, action, enabled, priority) VALUES (?,?,?,?,?,?)",
                    starter_rules,
                )

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def get_settings(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
        result = dict(DEFAULT_SETTINGS)
        for r in rows:
            try:
                result[r["key"]] = json.loads(r["value_json"])
            except Exception:
                result[r["key"]] = r["value_json"]
        return result

    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            for k, v in patch.items():
                conn.execute(
                    "INSERT INTO settings(key, value_json) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value_json = excluded.value_json",
                    (k, json.dumps(v, ensure_ascii=False)),
                )
        return self.get_settings()

    # ------------------------------------------------------------------
    # Subscriptions
    # ------------------------------------------------------------------

    def list_subscriptions(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("""
                SELECT s.*,
                       (SELECT COUNT(*) FROM configs c WHERE c.sub_id = s.id) AS node_count,
                       (SELECT COUNT(*) FROM configs c WHERE c.sub_id = s.id AND COALESCE(c.is_manual, 0) = 1) AS manual_count
                FROM subscriptions s
                ORDER BY s.id ASC
            """).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["auto_update"] = bool(d["auto_update"])
            d["enabled"] = bool(d["enabled"])
            out.append(d)
        return out

    def get_subscription(self, sub_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("""
                SELECT s.*,
                       (SELECT COUNT(*) FROM configs c WHERE c.sub_id = s.id) AS node_count,
                       (SELECT COUNT(*) FROM configs c WHERE c.sub_id = s.id AND COALESCE(c.is_manual, 0) = 1) AS manual_count
                FROM subscriptions s WHERE s.id = ?
            """, (sub_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["auto_update"] = bool(d["auto_update"])
        d["enabled"] = bool(d["enabled"])
        return d

    def create_subscription(self, data: dict[str, Any]) -> dict[str, Any]:
        now = int(time.time())
        with self._lock, self._connect() as conn:
            cur = conn.execute("""
                INSERT INTO subscriptions (
                    name, url, user_agent, update_interval_hours, auto_update,
                    upload, download, total, expire, support_url, web_page_url,
                    last_updated, enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get("name") or "Subscription",
                data["url"].strip(),
                data.get("user_agent") or "HiddifyNext/2.5.7",
                int(data.get("update_interval_hours") or 6),
                1 if data.get("auto_update", True) else 0,
                int(data.get("upload") or 0),
                int(data.get("download") or 0),
                int(data.get("total") or 0),
                int(data.get("expire") or 0),
                str(data.get("support_url") or ""),
                str(data.get("web_page_url") or ""),
                int(data.get("last_updated") or 0),
                1,
                now,
            ))
            sid = cur.lastrowid
        return self.get_subscription(int(sid))  # type: ignore

    def update_subscription(self, sub_id: int, patch: dict[str, Any]) -> dict[str, Any] | None:
        allowed = {
            "name", "url", "user_agent", "update_interval_hours", "auto_update",
            "upload", "download", "total", "expire", "support_url", "web_page_url",
            "last_updated", "enabled",
        }
        sets = []
        vals = []
        for k, v in patch.items():
            if k in allowed:
                if k in ("auto_update", "enabled"):
                    v = 1 if v else 0
                sets.append(f"{k} = ?")
                vals.append(v)
        if not sets:
            return self.get_subscription(sub_id)
        vals.append(sub_id)
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE subscriptions SET {', '.join(sets)} WHERE id = ?", vals)
        return self.get_subscription(sub_id)

    def delete_subscription(self, sub_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM subscriptions WHERE id = ?", (sub_id,))
            return cur.rowcount > 0

    def replace_subscription_configs(self, sub_id: int, configs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Replace auto-synced nodes of a subscription while PRESERVING any manually added configs (is_manual=1) inside it."""
        now = int(time.time())
        with self._lock, self._connect() as conn:
            old_rows = conn.execute(
                "SELECT dedup_key, tcp_ping, real_delay, is_pinned FROM configs WHERE sub_id = ? AND COALESCE(is_manual, 0) = 0",
                (sub_id,),
            ).fetchall()
            prev_meta = {r["dedup_key"]: dict(r) for r in old_rows if r["dedup_key"]}
            conn.execute("DELETE FROM configs WHERE sub_id = ? AND COALESCE(is_manual, 0) = 0", (sub_id,))
            for cfg in configs:
                dk = cfg.get("dedup_key") or compute_fingerprint(cfg)
                old = prev_meta.get(dk, {})
                self._insert_config_row(
                    conn, cfg, sub_id=sub_id, now=now,
                    tcp_ping=old.get("tcp_ping", 0),
                    real_delay=old.get("real_delay", 0),
                    is_pinned=old.get("is_pinned", 0),
                    is_manual=0,
                )
        return self.list_configs(sub_id=sub_id)

    # ------------------------------------------------------------------
    # Custom Config Groups (User-created isolated folders in Configs)
    # ------------------------------------------------------------------

    def list_groups(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("""
                SELECT g.*,
                       (SELECT COUNT(*) FROM configs c WHERE c.group_id = g.id AND c.sub_id IS NULL) AS node_count
                FROM config_groups g
                ORDER BY g.id ASC
            """).fetchall()
        return [dict(r) for r in rows]

    def get_group(self, group_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("""
                SELECT g.*,
                       (SELECT COUNT(*) FROM configs c WHERE c.group_id = g.id AND c.sub_id IS NULL) AS node_count
                FROM config_groups g WHERE g.id = ?
            """, (group_id,)).fetchone()
        return dict(row) if row else None

    def create_group(self, name: str, icon: str = "📁") -> dict[str, Any]:
        clean = (name or "").strip()
        if not clean:
            raise ValueError("EMPTY_INPUT")
        now = int(time.time())
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO config_groups(name, icon, created_at) VALUES (?, ?, ?)",
                (clean, (icon or "📁").strip()[:4] or "📁", now),
            )
            gid = int(cur.lastrowid)
        return self.get_group(gid)  # type: ignore

    def update_group(self, group_id: int, patch: dict[str, Any]) -> dict[str, Any] | None:
        sets, vals = [], []
        if "name" in patch and str(patch["name"]).strip():
            sets.append("name = ?")
            vals.append(str(patch["name"]).strip())
        if "icon" in patch and str(patch["icon"]).strip():
            sets.append("icon = ?")
            vals.append(str(patch["icon"]).strip()[:4])
        if not sets:
            return self.get_group(group_id)
        vals.append(group_id)
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE config_groups SET {', '.join(sets)} WHERE id = ?", vals)
        return self.get_group(group_id)

    def delete_group(self, group_id: int) -> bool:
        with self._lock, self._connect() as conn:
            # Also explicitly remove configs belonging to this group (safe for migrated DBs without FK cascade)
            conn.execute("DELETE FROM configs WHERE group_id = ? AND sub_id IS NULL", (group_id,))
            cur = conn.execute("DELETE FROM config_groups WHERE id = ?", (group_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Configs (Single & Subscription Nodes)
    # ------------------------------------------------------------------

    def _row_to_config(self, r: sqlite3.Row) -> dict[str, Any]:
        d = dict(r)
        try:
            d["extra"] = json.loads(d.pop("extra_json") or "{}")
        except Exception:
            d["extra"] = {}
        raw_ob = d.pop("raw_outbound_json", "")
        if raw_ob:
            try:
                d["raw_outbound"] = json.loads(raw_ob)
            except Exception:
                d["raw_outbound"] = None
        else:
            d["raw_outbound"] = None
        d["allow_insecure"] = bool(d["allow_insecure"])
        d["is_pinned"] = bool(d["is_pinned"])
        d["is_manual"] = bool(d.get("is_manual", 0))
        return d

    def _insert_config_row(
        self,
        conn: sqlite3.Connection,
        cfg: dict[str, Any],
        sub_id: int | None,
        now: int,
        tcp_ping: int = 0,
        real_delay: int = 0,
        is_pinned: int = 0,
        is_manual: int | None = None,
        group_id: int | None = None,
    ) -> int:
        extra = cfg.get("extra") if isinstance(cfg.get("extra"), dict) else {}
        raw_ob = cfg.get("raw_outbound")
        name = (cfg.get("name") or f"{cfg.get('protocol', 'node').upper()} {cfg.get('address', '')}").strip()
        flag = cfg.get("flag") or extract_flag(name)
        dedup_key = cfg.get("dedup_key") or compute_fingerprint(cfg)
        raw_uri = cfg.get("raw_uri") or ""
        if not raw_uri:
            try:
                raw_uri = config_to_uri(cfg)
            except Exception:
                raw_uri = ""
        manual_flag = int(is_manual) if is_manual is not None else (1 if (sub_id is None or cfg.get("is_manual")) else 0)
        eff_group_id = group_id if group_id is not None else cfg.get("group_id")
        if sub_id is not None:
            eff_group_id = None
        cur = conn.execute("""
            INSERT INTO configs (
                sub_id, group_id, group_name, name, protocol, address, port,
                uuid, password, method, encryption, flow, alter_id,
                network, header_type, host, path, service_name, grpc_mode,
                security, sni, fingerprint, alpn, allow_insecure,
                pbk, sid, spx, extra_json, raw_uri, raw_outbound_json,
                flag, country_code, resolved_ip, dedup_key, tcp_ping, real_delay, is_pinned, is_manual, last_tested, created_at
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
        """, (
            sub_id,
            eff_group_id,
            str(cfg.get("group_name") or ""),
            name,
            str(cfg.get("protocol", "vless")).lower(),
            str(cfg.get("address", "")),
            int(cfg.get("port") or 443),
            str(cfg.get("uuid") or ""),
            str(cfg.get("password") or ""),
            str(cfg.get("method") or ""),
            str(cfg.get("encryption") or ""),
            str(cfg.get("flow") or ""),
            int(cfg.get("alter_id") or 0),
            str(cfg.get("network") or "tcp").lower(),
            str(cfg.get("header_type") or ""),
            str(cfg.get("host") or ""),
            str(cfg.get("path") or ""),
            str(cfg.get("service_name") or ""),
            str(cfg.get("grpc_mode") or "gun"),
            str(cfg.get("security") or "none").lower(),
            str(cfg.get("sni") or ""),
            str(cfg.get("fingerprint") or ""),
            str(cfg.get("alpn") or ""),
            1 if cfg.get("allow_insecure") else 0,
            str(cfg.get("pbk") or ""),
            str(cfg.get("sid") or ""),
            str(cfg.get("spx") or ""),
            json.dumps(extra, ensure_ascii=False),
            raw_uri,
            json.dumps(raw_ob, ensure_ascii=False) if raw_ob else "",
            flag,
            str(cfg.get("country_code") or "").upper(),
            str(cfg.get("resolved_ip") or ""),
            dedup_key,
            int(tcp_ping),
            int(real_delay),
            int(is_pinned),
            manual_flag,
            0,
            now,
        ))
        return int(cur.lastrowid)

    def list_configs(
        self,
        sub_id: int | None = None,
        only_single: bool = False,
        group_id: int | None = None,
    ) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if group_id is not None:
                rows = conn.execute(
                    "SELECT * FROM configs WHERE sub_id IS NULL AND group_id = ? ORDER BY is_pinned DESC, id DESC",
                    (group_id,),
                ).fetchall()
            elif only_single:
                rows = conn.execute(
                    "SELECT * FROM configs WHERE sub_id IS NULL AND group_id IS NULL ORDER BY is_pinned DESC, id DESC"
                ).fetchall()
            elif sub_id is not None:
                rows = conn.execute(
                    "SELECT * FROM configs WHERE sub_id = ? ORDER BY is_pinned DESC, is_manual DESC, id ASC",
                    (sub_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM configs ORDER BY is_pinned DESC, id ASC"
                ).fetchall()
        return [self._row_to_config(r) for r in rows]

    def get_config(self, config_id: int) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM configs WHERE id = ?", (config_id,)).fetchone()
        return self._row_to_config(row) if row else None

    def add_configs(
        self,
        configs: list[dict[str, Any]],
        sub_id: int | None = None,
        is_manual: bool | None = None,
        group_id: int | None = None,
    ) -> list[dict[str, Any]]:
        now = int(time.time())
        created_ids: list[int] = []
        manual_int = (1 if is_manual else 0) if is_manual is not None else None
        with self._lock, self._connect() as conn:
            for cfg in configs:
                cid = self._insert_config_row(
                    conn, cfg, sub_id=sub_id, now=now, is_manual=manual_int, group_id=group_id
                )
                created_ids.append(cid)
        return [c for cid in created_ids if (c := self.get_config(cid)) is not None]

    def update_config(self, config_id: int, patch: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_config(config_id)
        if not existing:
            return None
        merged = dict(existing)
        merged.update(patch)
        merged["flag"] = extract_flag(merged.get("name", ""))
        merged["dedup_key"] = compute_fingerprint(merged)
        # Re-generate share URI unless user specifically edited raw_uri only
        if not patch.get("keep_raw_uri"):
            try:
                merged["raw_uri"] = config_to_uri(merged)
            except Exception:
                pass

        extra_json = json.dumps(merged.get("extra") or {}, ensure_ascii=False)
        raw_ob = merged.get("raw_outbound")
        raw_ob_json = json.dumps(raw_ob, ensure_ascii=False) if raw_ob else ""

        with self._lock, self._connect() as conn:
            conn.execute("""
                UPDATE configs SET
                    sub_id=?, group_id=?, group_name=?, name=?, protocol=?, address=?, port=?,
                    uuid=?, password=?, method=?, encryption=?, flow=?, alter_id=?,
                    network=?, header_type=?, host=?, path=?, service_name=?, grpc_mode=?,
                    security=?, sni=?, fingerprint=?, alpn=?, allow_insecure=?,
                    pbk=?, sid=?, spx=?, extra_json=?, raw_uri=?, raw_outbound_json=?,
                    flag=?, dedup_key=?, is_pinned=?
                WHERE id = ?
            """, (
                merged.get("sub_id"),
                merged.get("group_id") if not merged.get("sub_id") else None,
                str(merged.get("group_name") or ""),
                str(merged.get("name") or ""),
                str(merged.get("protocol") or "vless").lower(),
                str(merged.get("address") or ""),
                int(merged.get("port") or 443),
                str(merged.get("uuid") or ""),
                str(merged.get("password") or ""),
                str(merged.get("method") or ""),
                str(merged.get("encryption") or ""),
                str(merged.get("flow") or ""),
                int(merged.get("alter_id") or 0),
                str(merged.get("network") or "tcp").lower(),
                str(merged.get("header_type") or ""),
                str(merged.get("host") or ""),
                str(merged.get("path") or ""),
                str(merged.get("service_name") or ""),
                str(merged.get("grpc_mode") or "gun"),
                str(merged.get("security") or "none").lower(),
                str(merged.get("sni") or ""),
                str(merged.get("fingerprint") or ""),
                str(merged.get("alpn") or ""),
                1 if merged.get("allow_insecure") else 0,
                str(merged.get("pbk") or ""),
                str(merged.get("sid") or ""),
                str(merged.get("spx") or ""),
                extra_json,
                str(merged.get("raw_uri") or ""),
                raw_ob_json,
                str(merged.get("flag") or ""),
                str(merged.get("dedup_key") or ""),
                1 if merged.get("is_pinned") else 0,
                config_id,
            ))
        return self.get_config(config_id)

    def update_ping(self, config_id: int, tcp_ping: int | None = None, real_delay: int | None = None) -> None:
        now = int(time.time())
        with self._lock, self._connect() as conn:
            if tcp_ping is not None and real_delay is not None:
                conn.execute(
                    "UPDATE configs SET tcp_ping=?, real_delay=?, last_tested=? WHERE id=?",
                    (tcp_ping, real_delay, now, config_id),
                )
            elif tcp_ping is not None:
                conn.execute(
                    "UPDATE configs SET tcp_ping=?, last_tested=? WHERE id=?",
                    (tcp_ping, now, config_id),
                )
            elif real_delay is not None:
                conn.execute(
                    "UPDATE configs SET real_delay=?, last_tested=? WHERE id=?",
                    (real_delay, now, config_id),
                )

    def update_geo(self, config_id: int, country_code: str, resolved_ip: str = "") -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE configs SET country_code=?, resolved_ip=? WHERE id=?",
                (str(country_code or "").upper()[:4], str(resolved_ip or ""), config_id),
            )

    def delete_config(self, config_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM configs WHERE id = ?", (config_id,))
            return cur.rowcount > 0

    def delete_configs_batch(self, ids: list[int]) -> int:
        if not ids:
            return 0
        placeholders = ",".join("?" for _ in ids)
        with self._lock, self._connect() as conn:
            cur = conn.execute(f"DELETE FROM configs WHERE id IN ({placeholders})", ids)
            return cur.rowcount

    def deduplicate_configs(
        self,
        sub_id: int | None = None,
        only_single: bool = False,
        group_id: int | None = None,
    ) -> int:
        configs = self.list_configs(sub_id=sub_id, only_single=only_single, group_id=group_id)
        seen: set[str] = set()
        to_delete: list[int] = []
        for c in configs:
            dk = c.get("dedup_key") or compute_fingerprint(c)
            if dk in seen:
                to_delete.append(int(c["id"]))
            else:
                seen.add(dk)
        return self.delete_configs_batch(to_delete)

    def remove_dead_configs(
        self,
        sub_id: int | None = None,
        only_single: bool = False,
        group_id: int | None = None,
    ) -> int:
        configs = self.list_configs(sub_id=sub_id, only_single=only_single, group_id=group_id)
        to_delete = [
            int(c["id"]) for c in configs
            if (c.get("tcp_ping") == -1 or c.get("real_delay") == -1)
        ]
        return self.delete_configs_batch(to_delete)

    # ------------------------------------------------------------------
    # Routing Rules
    # ------------------------------------------------------------------

    def list_routing_rules(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM routing_rules ORDER BY priority ASC, id ASC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["enabled"] = bool(d["enabled"])
            out.append(d)
        return out

    def create_routing_rule(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO routing_rules(name, rule_type, value, action, enabled, priority) VALUES (?,?,?,?,?,?)",
                (
                    str(data.get("name") or ""),
                    str(data.get("rule_type") or "domain"),
                    str(data.get("value") or "").strip(),
                    str(data.get("action") or "direct"),
                    1 if data.get("enabled", True) else 0,
                    int(data.get("priority") or 100),
                ),
            )
            rid = cur.lastrowid
            row = conn.execute("SELECT * FROM routing_rules WHERE id = ?", (rid,)).fetchone()
        d = dict(row)
        d["enabled"] = bool(d["enabled"])
        return d

    def update_routing_rule(self, rule_id: int, patch: dict[str, Any]) -> dict[str, Any] | None:
        allowed = {"name", "rule_type", "value", "action", "enabled", "priority"}
        sets, vals = [], []
        for k, v in patch.items():
            if k in allowed:
                if k == "enabled":
                    v = 1 if v else 0
                sets.append(f"{k} = ?")
                vals.append(v)
        if not sets:
            return None
        vals.append(rule_id)
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE routing_rules SET {', '.join(sets)} WHERE id = ?", vals)
            row = conn.execute("SELECT * FROM routing_rules WHERE id = ?", (rule_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["enabled"] = bool(d["enabled"])
        return d

    def delete_routing_rule(self, rule_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM routing_rules WHERE id = ?", (rule_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Full Backup & Restore
    # ------------------------------------------------------------------

    def export_backup(self) -> dict[str, Any]:
        return {
            "app": "HidiRay",
            "version": 1,
            "exported_at": int(time.time()),
            "settings": self.get_settings(),
            "subscriptions": self.list_subscriptions(),
            "single_configs": self.list_configs(only_single=True),
            "routing_rules": self.list_routing_rules(),
        }

    def import_backup(self, data: dict[str, Any]) -> dict[str, int]:
        counts = {"subscriptions": 0, "configs": 0, "rules": 0}
        if isinstance(data.get("settings"), dict):
            self.update_settings(data["settings"])
        if isinstance(data.get("subscriptions"), list):
            existing_urls = {s["url"] for s in self.list_subscriptions()}
            for s in data["subscriptions"]:
                if isinstance(s, dict) and s.get("url") and s["url"] not in existing_urls:
                    self.create_subscription(s)
                    counts["subscriptions"] += 1
        if isinstance(data.get("single_configs"), list):
            added = self.add_configs([c for c in data["single_configs"] if isinstance(c, dict)], sub_id=None)
            counts["configs"] = len(added)
        if isinstance(data.get("routing_rules"), list):
            for r in data["routing_rules"]:
                if isinstance(r, dict) and r.get("value"):
                    self.create_routing_rule(r)
                    counts["rules"] += 1
        return counts
