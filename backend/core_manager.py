"""Core process lifecycle manager for Xray-core & sing-box, live logs & real traffic stats."""
from __future__ import annotations

import atexit
import collections
import ctypes
import datetime
import json
import os
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable

from backend.builtin_tunnel import get_builtin_profile, start_builtin_helper, terminate_proc_tree
from backend.config_builder import (
    build_singbox_config,
    build_xray_config,
    choose_core,
)
from backend.downloader import CoreDownloader
from backend.pac import generate_pac_script
from backend.paths import ASSETS_DIR, CORES_DIR, RUNTIME_DIR, ensure_dirs
from backend.sysproxy import clear_system_proxy, is_admin, set_pac_proxy, set_system_proxy


def _create_kill_on_close_job() -> int | None:
    """Create a Windows Job Object with KILL_ON_JOB_CLOSE so xray/sing-box ALWAYS die if HidiRay exits or is force-killed."""
    if os.name != "nt":
        return None
    try:
        k32 = ctypes.windll.kernel32
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        k32.CreateJobObjectW.restype = ctypes.c_void_p
        k32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        k32.SetInformationJobObject.restype = ctypes.c_int
        k32.CloseHandle.argtypes = [ctypes.c_void_p]

        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None

        class _BasicLimitInfo(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", ctypes.c_uint32),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", ctypes.c_uint32),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", ctypes.c_uint32),
                ("SchedulingClass", ctypes.c_uint32),
            ]

        class _IoCounters(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class _ExtendedLimitInfo(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _BasicLimitInfo),
                ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        info = _ExtendedLimitInfo()
        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
        info.BasicLimitInformation.LimitFlags = 0x2000
        if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            k32.CloseHandle(job)
            return None
        return int(job)
    except Exception:
        return None


def _assign_process_to_job(job_handle: int | None, proc: subprocess.Popen) -> bool:
    if os.name != "nt" or not job_handle:
        return False
    try:
        k32 = ctypes.windll.kernel32
        k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k32.AssignProcessToJobObject.restype = ctypes.c_int
        return bool(k32.AssignProcessToJobObject(ctypes.c_void_p(job_handle), ctypes.c_void_p(int(proc._handle))))
    except Exception:
        return False


def cleanup_orphan_cores(cores_dir: Path | None = None, keep_pid: int | None = None, only_main_cores: bool = False) -> int:
    """Terminate stale xray.exe / sing-box.exe (and optionally builtin helper) processes inside HidiRay's cores folder."""
    if os.name != "nt":
        return 0
    target_dir = (cores_dir or CORES_DIR).resolve()
    target_dir_norm = str(target_dir).lower().rstrip("\\")
    killed = 0
    try:
        k32 = ctypes.windll.kernel32
        TH32CS_SNAPPROCESS = 0x00000002
        PROCESS_TERMINATE = 0x0001
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

        class _PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", ctypes.c_uint32),
                ("cntUsage", ctypes.c_uint32),
                ("th32ProcessID", ctypes.c_uint32),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", ctypes.c_uint32),
                ("cntThreads", ctypes.c_uint32),
                ("th32ParentProcessID", ctypes.c_uint32),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", ctypes.c_uint32),
                ("szExeFile", ctypes.c_wchar * 260),
            ]

        k32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
        k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
        k32.Process32FirstW.restype = ctypes.c_int
        k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
        k32.Process32NextW.restype = ctypes.c_int
        k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        k32.OpenProcess.restype = ctypes.c_void_p
        k32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
        k32.QueryFullProcessImageNameW.restype = ctypes.c_int
        k32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.TerminateProcess.restype = ctypes.c_int
        k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]

        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == ctypes.c_void_p(-1).value:
            return 0
        try:
            pe = _PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(pe)
            ok = k32.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                exe_name = (pe.szExeFile or "").lower()
                pid = int(pe.th32ProcessID)
                target_names = ("xray.exe", "sing-box.exe") if only_main_cores else ("xray.exe", "sing-box.exe", "aether.exe", "psiphon-tunnel-core.exe", "usque.exe", "warp-plus.exe")
                if exe_name in target_names and pid != keep_pid:
                    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_TERMINATE, 0, pid)
                    if h:
                        try:
                            buf = ctypes.create_unicode_buffer(1024)
                            sz = ctypes.c_uint32(1024)
                            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(sz)):
                                proc_path = buf.value.lower()
                                if proc_path.startswith(target_dir_norm + "\\"):
                                    if k32.TerminateProcess(h, 1):
                                        k32.WaitForSingleObject(h, 1200)
                                        killed += 1
                        finally:
                            k32.CloseHandle(h)
                ok = k32.Process32NextW(snap, ctypes.byref(pe))
        finally:
            k32.CloseHandle(snap)
    except Exception:
        pass
    return killed


def _is_port_free(port: int) -> bool:
    """Strict Windows-safe check that 127.0.0.1:port is neither listening nor exclusively bound."""
    if port <= 0 or port > 65535:
        return False
    # 1. Fast connect check: if anything accepts TCP on localhost:port, it's busy!
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.settimeout(0.06)
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return False
    except OSError:
        pass
    # 2. Exclusive bind check (Windows SO_EXCLUSIVEADDRUSE = -5)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(("127.0.0.1", port))
            return True
    except OSError:
        return False


def _pick_free_port(preferred: int, exclude: set[int] | None = None) -> int:
    blocked = exclude or set()
    candidates = [preferred] + [preferred + d for d in range(2, 60, 2)]
    for cand in candidates:
        if cand in blocked or cand <= 0 or cand > 65500:
            continue
        if _is_port_free(cand):
            return cand
    # Last resort: OS ephemeral port
    for _ in range(10):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", 0))
                p = int(s.getsockname()[1])
                if p not in blocked:
                    return p
        except OSError:
            continue
    return preferred


class CoreManager:
    """Manages active proxy core process, Windows System Proxy, live stats, and event broadcasting."""

    def __init__(self, downloader: CoreDownloader):
        ensure_dirs()
        self.downloader = downloader
        self._lock = threading.RLock()
        self._proc: subprocess.Popen | None = None
        self._helper_proc: subprocess.Popen | None = None
        self._job_handle: int | None = _create_kill_on_close_job()
        self._stop_event = threading.Event()
        self._listeners: list[Callable[[str, dict[str, Any]], None]] = []

        self.status: str = "disconnected"  # disconnected | connecting | connected | error
        self.last_error: str = ""
        self.active_core: str = ""
        self.active_builtin_mode: str = ""
        self.active_config: dict[str, Any] | None = None
        self.active_auto_sub_id: int | None = None
        self.active_proxy_mode: str = "system"
        self.active_http_port: int = 10809
        self.active_socks_port: int = 10808
        self.active_api_port: int = 10085
        self.active_clash_port: int = 9090
        self.pac_base_url: str = ""
        self.active_pac_url: str = ""
        self.has_ui_clients_cb: Callable[[], bool] | None = None
        self.active_config_json: dict[str, Any] = {}
        self.connected_at: float = 0.0
        self.selected_auto_node: str = ""

        # Live traffic telemetry
        self.up_speed: int = 0
        self.down_speed: int = 0
        self.total_up: int = 0
        self.total_down: int = 0
        self._prev_xray_up: int = 0
        self._prev_xray_down: int = 0

        # Ring buffer of logs
        self._logs: collections.deque[dict[str, Any]] = collections.deque(maxlen=600)
        self._log_seq: int = 0

        # Auto-reconnect context (recovers automatically if core drops on network switch / sleep)
        self._last_connect_args: dict[str, Any] | None = None
        self._reconnect_attempts: int = 0
        self._connect_cancel: threading.Event = threading.Event()
        self.active_psiphon_region: str = ""

        atexit.register(self.shutdown)

    # ------------------------------------------------------------------
    # Events & Logging
    # ------------------------------------------------------------------

    def add_listener(self, cb: Callable[[str, dict[str, Any]], None]) -> None:
        with self._lock:
            self._listeners.append(cb)

    def remove_listener(self, cb: Callable[[str, dict[str, Any]], None]) -> None:
        with self._lock:
            if cb in self._listeners:
                self._listeners.remove(cb)

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        with self._lock:
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(event_type, payload)
            except Exception:
                pass

    def log(self, level: str, message: str, source: str = "app") -> None:
        now = datetime.datetime.now().strftime("%H:%M:%S")
        with self._lock:
            self._log_seq += 1
            entry = {
                "id": self._log_seq,
                "time": now,
                "level": level.upper(),
                "source": source,
                "message": message.strip(),
            }
            self._logs.append(entry)
        self.emit("log", entry)

    def get_logs(self, limit: int = 300) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._logs)
        return items[-limit:]

    def clear_logs(self) -> None:
        with self._lock:
            self._logs.clear()
        self.emit("logs_cleared", {})

    # ------------------------------------------------------------------
    # State Snapshot
    # ------------------------------------------------------------------

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            uptime = int(time.time() - self.connected_at) if (self.status == "connected" and self.connected_at) else 0
            return {
                "status": self.status,
                "last_error": self.last_error,
                "active_core": self.active_core,
                "active_builtin_mode": self.active_builtin_mode,
                "active_psiphon_region": self.active_psiphon_region,
                "active_config_id": self.active_config.get("id") if self.active_config else None,
                "active_config_name": self.active_config.get("name") if self.active_config else "",
                "active_config_protocol": self.active_config.get("protocol") if self.active_config else "",
                "active_config_address": self.active_config.get("address") if self.active_config else "",
                "active_auto_sub_id": self.active_auto_sub_id,
                "selected_auto_node": self.selected_auto_node,
                "proxy_mode": self.active_proxy_mode,
                "http_port": self.active_http_port,
                "socks_port": self.active_socks_port,
                "uptime": uptime,
                "up_speed": self.up_speed,
                "down_speed": self.down_speed,
                "total_up": self.total_up,
                "total_down": self.total_down,
                "is_admin": is_admin(),
            }

    # ------------------------------------------------------------------
    # Connect / Disconnect
    # ------------------------------------------------------------------

    def _drain_helper_output(self, proc: subprocess.Popen, label: str) -> None:
        try:
            if not proc.stdout:
                return
            for raw in iter(proc.stdout.readline, b""):
                if not raw:
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if line:
                    low = line.lower()
                    lvl = "ERROR" if ("error" in low or "fatal" in low) else ("WARNING" if "warn" in low else "INFO")
                    self.log(lvl, line, source=label)
        except Exception:
            pass
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass

    def connect(
        self,
        config: dict[str, Any] | None,
        settings: dict[str, Any],
        routing_rules: list[dict[str, Any]],
        auto_group: list[dict[str, Any]] | None = None,
        auto_sub_id: int | None = None,
        builtin_mode: str = "",
    ) -> dict[str, Any]:
        b_mode = str(builtin_mode or "").strip().lower()
        b_prof = get_builtin_profile(b_mode) if b_mode else None
        init_cfg = config or ({"id": -1, "name": b_prof["name"], "protocol": "builtin", "address": b_prof["transport"], "port": 443} if b_prof else {})

        cancel_evt = threading.Event()
        ps_region = str(settings.get("psiphon_region") or "").strip().upper()
        with self._lock:
            self._disconnect_locked(emit_event=False)
            self._connect_cancel = cancel_evt
            self.status = "connecting"
            self.last_error = ""
            self.active_builtin_mode = b_mode if b_prof else ""
            self.active_psiphon_region = ps_region if b_mode == "psiphon" else ""
            self.active_config = init_cfg
            self.active_auto_sub_id = auto_sub_id
            self.selected_auto_node = ""
            self.active_proxy_mode = str(settings.get("proxy_mode", "system")).lower()
            self.active_http_port = int(settings.get("http_port", 10809))
            self.active_socks_port = int(settings.get("socks_port", 10808))
            self.up_speed = 0
            self.down_speed = 0
            self.total_up = 0
            self.total_down = 0
            self._prev_xray_up = 0
            self._prev_xray_down = 0
            self.emit("state", self.get_state())

        helper_proc: subprocess.Popen | None = None
        try:
            if self.active_proxy_mode == "tun" and not is_admin():
                raise RuntimeError("TUN_NEEDS_ADMIN")

            # Built-in free configless mode (MASQUE 1 / MASQUE 2 / Gool / Psiphon)
            if b_prof:
                cleanup_orphan_cores(CORES_DIR)
                helper_port = _pick_free_port(10860)
                helper_proc, synthetic_cfg = start_builtin_helper(
                    b_mode,
                    helper_port,
                    assign_job_fn=lambda p: _assign_process_to_job(self._job_handle, p),
                    log_fn=lambda lvl, msg: self.log(lvl, msg, source=b_prof["engine"]),
                    cancel_event=cancel_evt,
                    psiphon_region=ps_region,
                )
                if cancel_evt.is_set():
                    terminate_proc_tree(helper_proc)
                    return self.get_state()
                with self._lock:
                    self._helper_proc = helper_proc
                config = synthetic_cfg
                self.active_config = synthetic_cfg
                auto_group = None
                auto_sub_id = None

            avail = self.downloader.get_status(settings)
            core = choose_core(config, settings, avail, auto_group=auto_group, routing_rules=routing_rules)

            custom_key = "custom_xray_path" if core == "xray" else "custom_singbox_path"
            exe_path = self.downloader.get_core_path(core, str(settings.get(custom_key) or ""))

            # Direct zero-core mode: if user uses free MASQUE 1/2 or Gool without Xray/sing-box installed
            if not exe_path and b_prof and helper_proc is not None and self.active_proxy_mode != "tun":
                helper_port = int(config["port"])
                with self._lock:
                    self._proc = helper_proc
                    self._helper_proc = None
                    self._stop_event.clear()
                    self.active_core = b_prof["engine"]
                    self.active_socks_port = helper_port
                    self.active_http_port = helper_port
                    self.active_config_json = {"builtin_mode": b_mode, "socks_port": helper_port}
                    self.connected_at = time.time()
                    self.status = "connected"
                    self._last_connect_args = {
                        "config": config,
                        "settings": dict(settings),
                        "routing_rules": list(routing_rules or []),
                        "auto_group": None,
                        "auto_sub_id": None,
                        "builtin_mode": b_mode,
                    }
                if self.active_proxy_mode == "pac":
                    self.refresh_pac_proxy(routing_rules, settings)
                else:
                    bypass_str = self._build_system_bypass(str(settings.get("system_proxy_bypass") or ""), routing_rules)
                    set_system_proxy("socks=127.0.0.1", helper_port, bypass=bypass_str)
                    self.log("INFO", f"Windows System Proxy enabled -> socks=127.0.0.1:{helper_port}")
                state = self.get_state()
                self.emit("state", state)
                return state

            if not exe_path:
                raise RuntimeError(f"CORE_NOT_INSTALLED:{core}")

            # 1. Clean up any orphaned xray.exe / sing-box.exe left behind in HidiRay's cores folder
            keep_helper_pid = helper_proc.pid if helper_proc is not None else None
            cleaned = cleanup_orphan_cores(exe_path.parent, keep_pid=keep_helper_pid, only_main_cores=bool(b_prof))
            if cleaned > 0:
                self.log("INFO", f"Cleaned up {cleaned} stale background core process(es).", source="app")
                time.sleep(0.28)

            # 2. Ensure local SOCKS / HTTP ports are truly free
            exclude_helper = {int(config["port"])} if b_prof else set()
            req_socks = int(settings.get("socks_port", 10808))
            req_http = int(settings.get("http_port", 10809))
            self.active_socks_port = _pick_free_port(req_socks, exclude=exclude_helper)
            self.active_http_port = _pick_free_port(req_http, exclude=exclude_helper | {self.active_socks_port})
            if self.active_socks_port != req_socks or self.active_http_port != req_http:
                self.log(
                    "WARNING",
                    f"Ports {req_socks}/{req_http} were busy — switched automatically to {self.active_socks_port}/{self.active_http_port}.",
                    source="app",
                )
            eff_settings = dict(settings)
            eff_settings["socks_port"] = self.active_socks_port
            eff_settings["http_port"] = self.active_http_port

            def _spawn_core(disable_geo: bool = False):
                used_ports = {self.active_socks_port, self.active_http_port}
                if core == "xray":
                    self.active_api_port = _pick_free_port(10085, exclude=used_ports)
                    doc = build_xray_config(
                        config,
                        eff_settings,
                        routing_rules=routing_rules,
                        xray_dir=exe_path.parent,
                        socks_port=self.active_socks_port,
                        http_port=self.active_http_port,
                        api_port=self.active_api_port,
                        disable_geo=disable_geo,
                    )
                    cpath = RUNTIME_DIR / "active_xray.json"
                    command = [str(exe_path), "run", "-c", str(cpath)]
                else:
                    self.active_clash_port = _pick_free_port(9090, exclude=used_ports)
                    doc = build_singbox_config(
                        config,
                        eff_settings,
                        routing_rules=routing_rules,
                        auto_group=auto_group,
                        clash_api_port=self.active_clash_port,
                    )
                    cpath = RUNTIME_DIR / "active_singbox.json"
                    command = [str(exe_path), "run", "-c", str(cpath)]

                cpath.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
                env_map = os.environ.copy()
                env_map["XRAY_LOCATION_ASSET"] = str(ASSETS_DIR)
                self.log("INFO", f"Starting {core} ({exe_path.name}) for [{config.get('name')}] in {self.active_proxy_mode} mode...")
                p = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    cwd=str(exe_path.parent),
                    env=env_map,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                # Bind core process to Job Object so Windows auto-kills it if HidiRay exits/crashes
                _assign_process_to_job(self._job_handle, p)

                dl = time.time() + 4.0
                ready = False
                err_out = ""
                while time.time() < dl:
                    if p.poll() is not None:
                        out_b = p.stdout.read() if p.stdout else b""
                        err_out = out_b.decode("utf-8", errors="replace").strip()
                        break
                    try:
                        with socket.create_connection(("127.0.0.1", self.active_http_port), timeout=0.2):
                            ready = True
                            break
                    except OSError:
                        time.sleep(0.12)
                if ready:
                    # Brief stability verification to catch immediate secondary-inbound bind errors
                    time.sleep(0.15)
                if p.poll() is not None and not err_out:
                    out_b = p.stdout.read() if p.stdout else b""
                    err_out = out_b.decode("utf-8", errors="replace").strip()
                return p, doc, ready, err_out

            proc, cfg_doc, port_ready, err_txt = _spawn_core(disable_geo=False)

            # Ultimate self-healing fallback: if Xray failed due to corrupt/incompatible geoip/geosite.dat (e.g. EOF),
            # automatically retry cleanly without geoip:/geosite: tags using built-in Iran regex/CIDR rules!
            if proc.poll() is not None and core == "xray" and any(k in err_txt.lower() for k in ("geodata", "geosite", "geoip")):
                self.log("WARNING", "Detected corrupt or incompatible geoip/geosite.dat — retrying cleanly with built-in routing rules.", source="app")
                proc, cfg_doc, port_ready, err_txt = _spawn_core(disable_geo=True)

            if proc.poll() is not None:
                last_lines = " | ".join(err_txt.splitlines()[-4:]) if err_txt else f"Exit code {proc.returncode}"
                self.log("ERROR", f"{core} exited prematurely: {last_lines}", source=core)
                raise RuntimeError(f"Core failed to start: {last_lines}")

            with self._lock:
                self._proc = proc
                self._stop_event.clear()
                self.active_core = core
                self.active_config_json = cfg_doc
                self.connected_at = time.time()
                self.status = "connected"
                self._last_connect_args = {
                    "config": config,
                    "settings": dict(settings),
                    "routing_rules": list(routing_rules or []),
                    "auto_group": list(auto_group) if auto_group else None,
                    "auto_sub_id": auto_sub_id,
                    "builtin_mode": b_mode,
                }

            # Apply Windows System Proxy / PAC Mode / Manual / TUN
            if self.active_proxy_mode == "system":
                self.active_pac_url = ""
                bypass_str = self._build_system_bypass(str(settings.get("system_proxy_bypass") or ""), routing_rules)
                ok = set_system_proxy(
                    "127.0.0.1",
                    self.active_http_port,
                    bypass=bypass_str,
                )
                if ok:
                    self.log("INFO", f"Windows System Proxy enabled -> 127.0.0.1:{self.active_http_port}")
                else:
                    self.log("WARNING", "Could not update Windows System Proxy registry.")
            elif self.active_proxy_mode == "pac":
                self.refresh_pac_proxy(routing_rules, eff_settings)
            elif self.active_proxy_mode == "manual":
                self.active_pac_url = ""
                clear_system_proxy()
                self.log("INFO", f"Local proxy ready (Manual mode) -> HTTP:{self.active_http_port} / SOCKS5:{self.active_socks_port}")
            elif self.active_proxy_mode == "tun":
                self.active_pac_url = ""
                clear_system_proxy()
                self.log("INFO", "VPN TUN mode active (HidiRayTun interface).")

            # Background reader + telemetry threads
            threading.Thread(target=self._read_output_loop, args=(proc, core), daemon=True).start()
            if core == "sing-box":
                threading.Thread(target=self._singbox_traffic_loop, args=(proc,), daemon=True).start()
            else:
                threading.Thread(target=self._xray_traffic_loop, args=(proc, exe_path), daemon=True).start()

            state = self.get_state()
            self.emit("state", state)
            return state

        except Exception as exc:
            if helper_proc is not None:
                terminate_proc_tree(helper_proc)
            if cancel_evt.is_set():
                return self.get_state()
            with self._lock:
                self.status = "error"
                self.last_error = str(exc)
                self._proc = None
                self._helper_proc = None
                self.active_builtin_mode = ""
                self.active_psiphon_region = ""
            clear_system_proxy()
            self.log("ERROR", f"Connection error: {exc}")
            state = self.get_state()
            self.emit("state", state)
            raise

    def refresh_pac_proxy(
        self,
        routing_rules: list[dict[str, Any]] | None,
        settings: dict[str, Any] | None = None,
    ) -> bool:
        """Regenerate proxy.pac and update Windows AutoConfigURL with a cache-busting version param."""
        preset = str((settings or {}).get("routing_preset") or "bypass_iran").lower()
        pac_text = generate_pac_script(
            http_port=self.active_http_port,
            socks_port=self.active_socks_port,
            routing_rules=routing_rules,
            routing_preset=preset,
        )
        pac_file = RUNTIME_DIR / "proxy.pac"
        try:
            pac_file.write_text(pac_text, encoding="utf-8")
        except Exception:
            pass
        if self.pac_base_url:
            pac_url = f"{self.pac_base_url}/pac/proxy.pac?v={int(time.time() * 1000)}"
        else:
            pac_url = pac_file.as_uri()
        self.active_pac_url = pac_url
        ok = set_pac_proxy(pac_url)
        if ok:
            self.log("INFO", f"Windows PAC Mode enabled (Iranian sites direct) -> {pac_url}")
        else:
            self.log("WARNING", "Could not update Windows PAC AutoConfigURL registry.")
        return ok

    def _build_system_bypass(self, base_bypass: str, routing_rules: list[dict[str, Any]] | None) -> str:
        """Combine default Windows ProxyOverride with user direct (VPN-bypass) domain/IP rules."""
        from backend.sysproxy import DEFAULT_BYPASS

        raw_parts = [p.strip() for p in (base_bypass.strip() or DEFAULT_BYPASS).split(";") if p.strip()]
        seen = {p.lower() for p in raw_parts}
        for r in (routing_rules or []):
            if not r.get("enabled", True):
                continue
            if str(r.get("action", "")).lower() != "direct":
                continue
            rtype = str(r.get("rule_type", "")).lower()
            if rtype not in ("domain", "ip"):
                continue
            for item in str(r.get("value", "")).split(","):
                it = item.strip()
                if not it or it.startswith(("geosite:", "geoip:", "regexp:", "keyword:")):
                    continue
                if it.startswith("domain:"):
                    dom = it[7:].lstrip(".")
                    for cand in (dom, f"*.{dom}"):
                        if cand and cand.lower() not in seen:
                            seen.add(cand.lower())
                            raw_parts.append(cand)
                elif it.startswith("full:"):
                    dom = it[5:].lstrip(".")
                    if dom and dom.lower() not in seen:
                        seen.add(dom.lower())
                        raw_parts.append(dom)
                elif rtype == "ip" and "/" not in it:
                    if it.lower() not in seen:
                        seen.add(it.lower())
                        raw_parts.append(it)
                elif rtype == "domain" and "." in it:
                    dom = it.lstrip("*.")
                    for cand in (dom, f"*.{dom}"):
                        if cand and cand.lower() not in seen:
                            seen.add(cand.lower())
                            raw_parts.append(cand)
        return ";".join(raw_parts)

    def disconnect(self) -> dict[str, Any]:
        with self._lock:
            self._last_connect_args = None
            self._reconnect_attempts = 0
            self._disconnect_locked(emit_event=True)
            return self.get_state()

    def _disconnect_locked(self, emit_event: bool = True) -> None:
        self._stop_event.set()
        self._connect_cancel.set()
        proc = self._proc
        self._proc = None
        if proc is not None:
            terminate_proc_tree(proc)
            self.log("INFO", f"Stopped {self.active_core or 'core'} process.")

        hproc = self._helper_proc
        self._helper_proc = None
        if hproc is not None:
            terminate_proc_tree(hproc)
            self.log("INFO", "Stopped built-in tunnel engine.")
        self.active_builtin_mode = ""
        self.active_psiphon_region = ""

        if self.active_proxy_mode in ("system", "pac") or self.status == "connected":
            clear_system_proxy()
        self.active_pac_url = ""

        self.status = "disconnected"
        self.connected_at = 0.0
        self.up_speed = 0
        self.down_speed = 0
        self.selected_auto_node = ""
        if emit_event:
            self.emit("state", self.get_state())

    def shutdown(self) -> None:
        with self._lock:
            self._disconnect_locked(emit_event=False)
        clear_system_proxy()

    # ------------------------------------------------------------------
    # Background Log & Telemetry Loops
    # ------------------------------------------------------------------

    def _read_output_loop(self, proc: subprocess.Popen, core_name: str) -> None:
        try:
            if not proc.stdout:
                return
            for raw in iter(proc.stdout.readline, b""):
                if not raw:
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                low = line.lower()
                lvl = "ERROR" if ("error" in low or "fatal" in low) else ("WARNING" if "warn" in low else "INFO")
                self.log(lvl, line, source=core_name)
        except Exception:
            pass
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass
            should_reconnect = False
            saved_args: dict[str, Any] | None = None
            attempt_no = 0
            with self._lock:
                if self._proc is proc and not self._stop_event.is_set():
                    uptime = time.time() - self.connected_at if self.connected_at else 0
                    if uptime > 25:
                        self._reconnect_attempts = 0
                    self.log("WARNING", f"{core_name} stopped unexpectedly (code {proc.returncode}).", source=core_name)
                    self._proc = None
                    saved_args = self._last_connect_args
                    auto_reconn = bool((saved_args or {}).get("settings", {}).get("auto_reconnect", True))
                    if auto_reconn and saved_args and self._reconnect_attempts < 3:
                        self._reconnect_attempts += 1
                        attempt_no = self._reconnect_attempts
                        should_reconnect = True
                        self.status = "connecting"
                        self.emit("state", self.get_state())
                    else:
                        self.status = "disconnected"
                        self.connected_at = 0.0
                        self.up_speed = 0
                        self.down_speed = 0
                        clear_system_proxy()
                        self.emit("state", self.get_state())

            if should_reconnect and saved_args:
                delay = 1.5 * attempt_no
                self.log("INFO", f"Auto-reconnecting in {delay:.1f}s (attempt {attempt_no}/3)...", source="app")
                time.sleep(delay)
                if not self._stop_event.is_set() and self._last_connect_args is not None:
                    try:
                        self.connect(
                            saved_args["config"],
                            saved_args["settings"],
                            saved_args["routing_rules"],
                            auto_group=saved_args.get("auto_group"),
                            auto_sub_id=saved_args.get("auto_sub_id"),
                        )
                    except Exception as exc:
                        self.log("ERROR", f"Auto-reconnect attempt {attempt_no} failed: {exc}", source="app")

    def _singbox_traffic_loop(self, proc: subprocess.Popen) -> None:
        """Stream live up/down speeds from sing-box Clash API (/traffic)."""
        url = f"http://127.0.0.1:{self.active_clash_port}/traffic"
        time.sleep(0.7)
        while not self._stop_event.is_set() and proc.poll() is None:
            try:
                req = urllib.request.Request(url)
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(req, timeout=5) as resp:
                    for raw_line in resp:
                        if self._stop_event.is_set() or proc.poll() is not None:
                            break
                        txt = raw_line.decode("utf-8", errors="replace").strip()
                        if not txt:
                            continue
                        try:
                            data = json.loads(txt)
                            up = int(data.get("up") or 0)
                            down = int(data.get("down") or 0)
                            with self._lock:
                                self.up_speed = up
                                self.down_speed = down
                                self.total_up += up
                                self.total_down += down
                            self.emit("traffic", {
                                "up_speed": up,
                                "down_speed": down,
                                "total_up": self.total_up,
                                "total_down": self.total_down,
                                "uptime": int(time.time() - self.connected_at) if self.connected_at else 0,
                            })
                        except Exception:
                            pass
            except Exception:
                time.sleep(1.5)

    def _xray_traffic_loop(self, proc: subprocess.Popen, xray_path: Path) -> None:
        """Poll Xray-core StatsService API only while UI is open (0 CPU spawn overhead when minimized to tray)."""
        last_ts = time.time()
        while not self._stop_event.is_set() and proc.poll() is None:
            time.sleep(3.0)
            if self._stop_event.is_set() or proc.poll() is not None:
                break
            # Skip spawning xray.exe when no UI SSE client is watching (saves huge CPU & Defender overhead in tray)
            if self.has_ui_clients_cb is not None:
                try:
                    if not self.has_ui_clients_cb():
                        last_ts = time.time()
                        continue
                except Exception:
                    pass
            try:
                out = subprocess.check_output(
                    [str(xray_path), "api", "statsquery", f"--server=127.0.0.1:{self.active_api_port}", "-pattern", "outbound"],
                    stderr=subprocess.DEVNULL,
                    timeout=2,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                ).decode("utf-8", errors="replace")
                data = json.loads(out)
                up_cur = 0
                down_cur = 0
                for item in data.get("stat", []):
                    name = str(item.get("name", ""))
                    val = int(item.get("value") or 0)
                    if ">>>traffic>>>uplink" in name:
                        up_cur += val
                    elif ">>>traffic>>>downlink" in name:
                        down_cur += val
                now = time.time()
                dt = max(0.5, now - last_ts)
                last_ts = now
                with self._lock:
                    du = max(0, up_cur - self._prev_xray_up)
                    dd = max(0, down_cur - self._prev_xray_down)
                    self._prev_xray_up = up_cur
                    self._prev_xray_down = down_cur
                    self.up_speed = int(du / dt)
                    self.down_speed = int(dd / dt)
                    self.total_up = up_cur
                    self.total_down = down_cur
                self.emit("traffic", {
                    "up_speed": self.up_speed,
                    "down_speed": self.down_speed,
                    "total_up": self.total_up,
                    "total_down": self.total_down,
                    "uptime": int(now - self.connected_at) if self.connected_at else 0,
                })
            except Exception:
                # Still emit uptime tick even if stats api hasn't received traffic yet
                now = time.time()
                self.emit("traffic", {
                    "up_speed": 0,
                    "down_speed": 0,
                    "total_up": self.total_up,
                    "total_down": self.total_down,
                    "uptime": int(now - self.connected_at) if self.connected_at else 0,
                })
