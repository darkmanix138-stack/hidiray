"""Windows System Proxy, Administrator Elevation, Thread-Safe Win32 Clipboard & File Dialog."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
from typing import Any

if sys.platform == "win32":
    import winreg

INTERNET_SETTINGS_KEY = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
STARTUP_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_APP_NAME = "HidiRay"
INTERNET_OPTION_SETTINGS_CHANGED = 39
INTERNET_OPTION_REFRESH = 37

DEFAULT_BYPASS = (
    "localhost;127.*;10.*;172.16.*;172.17.*;172.18.*;172.19.*;"
    "172.20.*;172.21.*;172.22.*;172.23.*;172.24.*;172.25.*;172.26.*;"
    "172.27.*;172.28.*;172.29.*;172.30.*;172.31.*;192.168.*;<local>"
)


def _refresh_internet_settings() -> None:
    if sys.platform != "win32":
        return
    try:
        wininet = ctypes.windll.wininet
        wininet.InternetSetOptionW(0, INTERNET_OPTION_SETTINGS_CHANGED, 0, 0)
        wininet.InternetSetOptionW(0, INTERNET_OPTION_REFRESH, 0, 0)
    except Exception:
        pass


def get_system_proxy_state() -> dict[str, Any]:
    if sys.platform != "win32":
        return {"enabled": False, "server": "", "bypass": ""}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INTERNET_SETTINGS_KEY, 0, winreg.KEY_READ) as key:
            try:
                enabled = bool(winreg.QueryValueEx(key, "ProxyEnable")[0])
            except FileNotFoundError:
                enabled = False
            try:
                server = str(winreg.QueryValueEx(key, "ProxyServer")[0])
            except FileNotFoundError:
                server = ""
            try:
                bypass = str(winreg.QueryValueEx(key, "ProxyOverride")[0])
            except FileNotFoundError:
                bypass = ""
            try:
                pac_url = str(winreg.QueryValueEx(key, "AutoConfigURL")[0])
            except FileNotFoundError:
                pac_url = ""
            return {"enabled": enabled, "server": server, "bypass": bypass, "pac_url": pac_url}
    except Exception:
        return {"enabled": False, "server": "", "bypass": "", "pac_url": ""}


def set_pac_proxy(pac_url: str) -> bool:
    """Enable Windows PAC (Proxy Auto-Config) mode via AutoConfigURL and disable global ProxyEnable."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INTERNET_SETTINGS_KEY, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
            winreg.SetValueEx(key, "AutoConfigURL", 0, winreg.REG_SZ, pac_url)
        _refresh_internet_settings()
        return True
    except Exception:
        return False


def set_system_proxy(host: str, http_port: int, bypass: str | None = None) -> bool:
    """Enable Windows System Proxy pointing to host:http_port."""
    if sys.platform != "win32":
        return False
    proxy_server = f"{host}:{http_port}"
    proxy_override = bypass.strip() if bypass and bypass.strip() else DEFAULT_BYPASS
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INTERNET_SETTINGS_KEY, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, proxy_server)
            winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, proxy_override)
            # Clear stale PAC AutoConfigURL if empty or conflicting would block ProxyServer
            try:
                winreg.DeleteValue(key, "AutoConfigURL")
            except FileNotFoundError:
                pass
        _refresh_internet_settings()
        return True
    except Exception:
        return False


def clear_system_proxy() -> bool:
    """Disable Windows System Proxy & PAC AutoConfigURL cleanly."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INTERNET_SETTINGS_KEY, 0, winreg.KEY_WRITE) as key:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
            try:
                winreg.DeleteValue(key, "AutoConfigURL")
            except FileNotFoundError:
                pass
        _refresh_internet_settings()
        return True
    except Exception:
        return False


def trim_process_memory() -> None:
    """Ask Windows to trim idle working-set RAM pages (e.g., when minimized to System Tray)."""
    if sys.platform != "win32":
        return
    try:
        import gc
        gc.collect()
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetProcessWorkingSetSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
        k32.SetProcessWorkingSetSize(k32.GetCurrentProcess(), ctypes.c_size_t(-1).value, ctypes.c_size_t(-1).value)
    except Exception:
        pass


def get_start_with_windows() -> bool:
    """Check whether HidiRay is registered to launch automatically on Windows startup."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_RUN_KEY, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, STARTUP_APP_NAME)
            return bool(str(val).strip())
    except FileNotFoundError:
        return False
    except Exception:
        return False


def set_start_with_windows(enabled: bool) -> bool:
    """Enable or disable launching HidiRay automatically when Windows starts (per-user HKCU Run key)."""
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_RUN_KEY, 0, winreg.KEY_WRITE) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{os.path.abspath(sys.executable)}"'
                else:
                    py_exe = os.path.abspath(sys.executable)
                    pyw = os.path.join(os.path.dirname(py_exe), "pythonw.exe")
                    runner = pyw if os.path.isfile(pyw) else py_exe
                    script = os.path.abspath(sys.argv[0])
                    cmd = f'"{runner}" "{script}"'
                winreg.SetValueEx(key, STARTUP_APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def is_admin() -> bool:
    """Check if the current Windows process has Administrator privileges (needed for TUN)."""
    if sys.platform != "win32":
        return os.geteuid() == 0 if hasattr(os, "geteuid") else False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin(extra_args: list[str] | None = None) -> bool:
    """Request UAC elevation to relaunch HidiRay as Administrator (for TUN mode)."""
    if sys.platform != "win32":
        return False
    try:
        extras = list(extra_args or [])
        if "--replace" not in extras:
            extras.append("--replace")
        if getattr(sys, "frozen", False):
            executable = sys.executable
            raw_args = [a for a in sys.argv[1:] if a != "--replace"] + extras
            params = " ".join(f'"{a}"' for a in raw_args)
        else:
            executable = sys.executable
            script = os.path.abspath(sys.argv[0])
            raw_args = [a for a in sys.argv[1:] if a != "--replace"] + extras
            rest = " ".join(f'"{a}"' for a in raw_args)
            params = f'"{script}" {rest}'.strip()
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", executable, params, None, 1)
        return int(ret) > 32
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Thread-Safe Pure Win32 Clipboard (No Tkinter! Safe on 64-bit Python & Frozen EXE)
# ---------------------------------------------------------------------------

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _user32.OpenClipboard.argtypes = [wintypes.HWND]
    _user32.OpenClipboard.restype = wintypes.BOOL
    _user32.CloseClipboard.argtypes = []
    _user32.CloseClipboard.restype = wintypes.BOOL
    _user32.EmptyClipboard.argtypes = []
    _user32.EmptyClipboard.restype = wintypes.BOOL
    _user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    _user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    _user32.GetClipboardData.argtypes = [wintypes.UINT]
    _user32.GetClipboardData.restype = ctypes.c_void_p
    _user32.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
    _user32.SetClipboardData.restype = ctypes.c_void_p

    _kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    _kernel32.GlobalAlloc.restype = ctypes.c_void_p
    _kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalLock.restype = ctypes.c_void_p
    _kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalUnlock.restype = wintypes.BOOL
    _kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
    _kernel32.GlobalFree.restype = ctypes.c_void_p


def get_clipboard_text() -> str:
    """Read UTF-16LE Unicode text directly from Windows clipboard (thread-safe)."""
    if sys.platform != "win32":
        return ""
    import time

    for _ in range(5):
        if _user32.OpenClipboard(None):
            try:
                if not _user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
                    return ""
                handle = _user32.GetClipboardData(CF_UNICODETEXT)
                if not handle:
                    return ""
                ptr = _kernel32.GlobalLock(handle)
                if not ptr:
                    return ""
                try:
                    return ctypes.wstring_at(ptr)
                finally:
                    _kernel32.GlobalUnlock(handle)
            finally:
                _user32.CloseClipboard()
        time.sleep(0.05)

    # PowerShell fallback if clipboard temporarily locked
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=3,
        )
        return out.decode("utf-8", errors="replace")
    except Exception:
        return ""


def set_clipboard_text(text: str) -> bool:
    """Write Unicode text directly to Windows clipboard (thread-safe)."""
    if sys.platform != "win32":
        return False
    import time

    encoded = (text or "").encode("utf-16-le") + b"\x00\x00"
    for _ in range(5):
        if _user32.OpenClipboard(None):
            try:
                _user32.EmptyClipboard()
                h_mem = _kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
                if not h_mem:
                    return False
                ptr = _kernel32.GlobalLock(h_mem)
                if not ptr:
                    _kernel32.GlobalFree(h_mem)
                    return False
                try:
                    ctypes.memmove(ptr, encoded, len(encoded))
                finally:
                    _kernel32.GlobalUnlock(h_mem)
                if not _user32.SetClipboardData(CF_UNICODETEXT, h_mem):
                    _kernel32.GlobalFree(h_mem)
                    return False
                return True
            finally:
                _user32.CloseClipboard()
        time.sleep(0.05)
    return False


# ---------------------------------------------------------------------------
# Thread-Safe Win32 Native File Open Dialog (No Tkinter!)
# ---------------------------------------------------------------------------

def browse_exe_file(title: str = "Select executable") -> str:
    """Open native Windows file picker for .exe files using comdlg32.GetOpenFileNameW."""
    if sys.platform != "win32":
        return ""
    try:
        class OPENFILENAMEW(ctypes.Structure):
            _fields_ = [
                ("lStructSize", wintypes.DWORD),
                ("hwndOwner", wintypes.HWND),
                ("hInstance", wintypes.HINSTANCE),
                ("lpstrFilter", wintypes.LPCWSTR),
                ("lpstrCustomFilter", wintypes.LPWSTR),
                ("nMaxCustFilter", wintypes.DWORD),
                ("nFilterIndex", wintypes.DWORD),
                ("lpstrFile", wintypes.LPWSTR),
                ("nMaxFile", wintypes.DWORD),
                ("lpstrFileTitle", wintypes.LPWSTR),
                ("nMaxFileTitle", wintypes.DWORD),
                ("lpstrInitialDir", wintypes.LPCWSTR),
                ("lpstrTitle", wintypes.LPCWSTR),
                ("Flags", wintypes.DWORD),
                ("nFileOffset", wintypes.WORD),
                ("nFileExtension", wintypes.WORD),
                ("lpstrDefExt", wintypes.LPCWSTR),
                ("lCustData", ctypes.c_void_p),
                ("lpfnHook", ctypes.c_void_p),
                ("lpTemplateName", wintypes.LPCWSTR),
                ("pvReserved", ctypes.c_void_p),
                ("dwReserved", wintypes.DWORD),
                ("FlagsEx", wintypes.DWORD),
            ]

        comdlg32 = ctypes.WinDLL("comdlg32", use_last_error=True)
        comdlg32.GetOpenFileNameW.argtypes = [ctypes.POINTER(OPENFILENAMEW)]
        comdlg32.GetOpenFileNameW.restype = wintypes.BOOL

        buf = ctypes.create_unicode_buffer(4096)
        ofn = OPENFILENAMEW()
        ofn.lStructSize = ctypes.sizeof(OPENFILENAMEW)
        ofn.lpstrFilter = "Executable (*.exe)\0*.exe\0All Files (*.*)\0*.*\0\0"
        ofn.lpstrFile = ctypes.cast(buf, wintypes.LPWSTR)
        ofn.nMaxFile = 4096
        ofn.lpstrTitle = title
        ofn.Flags = 0x00080000 | 0x00001000 | 0x00000800  # EXPLORER | FILEMUSTEXIST | PATHMUSTEXIST

        if comdlg32.GetOpenFileNameW(ctypes.byref(ofn)):
            return buf.value
        return ""
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Fast Win32 Running User Apps Enumerator (Zero Subprocess Overhead)
# ---------------------------------------------------------------------------

_SYSTEM_PROCESS_SKIP = {
    "system", "system idle process", "registry", "memory compression",
    "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe",
    "svchost.exe", "fontdrvhost.exe", "dwm.exe", "winlogon.exe", "sihost.exe",
    "taskhostw.exe", "ctfmon.exe", "conhost.exe", "runtimebroker.exe",
    "dllhost.exe", "searchhost.exe", "searchindexer.exe", "startmenuexperiencehost.exe",
    "shellexperiencehost.exe", "textinputhost.exe", "applicationframehost.exe",
    "securityhealthservice.exe", "securityhealthsystray.exe", "msmpeng.exe",
    "nissrv.exe", "spoolsv.exe", "audiodg.exe", "dashost.exe", "wudfhost.exe",
    "wmiprvse.exe", "unsecapp.exe", "lsaiso.exe", "backgroundtaskhost.exe",
    "lockapp.exe", "smartscreen.exe", "widgets.exe", "widgetservice.exe",
    "phoneexperiencehost.exe", "msedgewebview2.exe", "webviewhost.exe",
    "explorer.exe", "xray.exe", "sing-box.exe", "hidiray.exe",
    "python.exe", "pythonw.exe", "cmd.exe", "powershell.exe", "pwsh.exe",
    "openconsole.exe", "windowsterminal.exe", "nvcontainer.exe", "nvdisplay.container.exe",
    "igfxcuiservice.exe", "igfxem.exe", "rtkauduservice64.exe", "aggregatorhost.exe",
    "crashpad_handler.exe", "compattelrunner.exe", "moUSOcoreworker.exe".lower(),
    "tiworker.exe", "trustedinstaller.exe", "msiexec.exe", "wuauclt.exe",
}


def list_running_apps() -> list[dict[str, Any]]:
    """Return a deduplicated sorted list of running user-facing Windows .exe processes."""
    if sys.platform != "win32":
        return []
    try:
        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
        k32.Process32FirstW.restype = wintypes.BOOL
        k32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
        k32.Process32NextW.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        k32.CloseHandle.restype = wintypes.BOOL

        snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return []

        found: dict[str, str] = {}
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            ok = k32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                exe = (entry.szExeFile or "").strip()
                low = exe.lower()
                if exe and low.endswith(".exe") and low not in _SYSTEM_PROCESS_SKIP:
                    if low not in found:
                        found[low] = exe
                ok = k32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            k32.CloseHandle(snap)

        return [{"name": name, "running": True} for _, name in sorted(found.items(), key=lambda kv: kv[0])]
    except Exception:
        return []
