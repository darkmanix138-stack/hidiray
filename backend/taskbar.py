"""Native Windows Taskbar icon & connected green checkmark overlay badge (ITaskbarList3 + WM_SETICON)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys
import threading
import uuid
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from backend.paths import RUNTIME_DIR, ensure_dirs

APP_USER_MODEL_ID = "HidiRay.ProxyClient.1"

WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x00000010


def set_app_user_model_id(app_id: str = APP_USER_MODEL_ID) -> None:
    """Bind pinned taskbar icon and running window together on Windows 10/11."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def _is_small_taskbar_icons() -> bool:
    """Detect Windows 'Use small taskbar buttons' setting (which hides COM overlay icons)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
            0,
            winreg.KEY_READ,
        ) as key:
            val, _ = winreg.QueryValueEx(key, "TaskbarSmallIcons")
            return bool(val)
    except Exception:
        return False


def _draw_base_logo(size: int = 256, with_checkmark: bool = False) -> Image.Image:
    """Draw a sharp high-DPI HidiRay logo, optionally with a green checkmark badge in bottom-right."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = int(size * 0.05)
    rad = int(size * 0.24)

    # Diagonal emerald-to-cyan gradient fill clipped to rounded square
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((pad, pad, size - pad, size - pad), radius=rad, fill=255)
    grad = Image.new("RGBA", (size, size))
    gpx = grad.load()
    for y in range(size):
        for x in range(size):
            t = min(1.0, max(0.0, (x + y) / (2.0 * size)))
            r = int(16 + (6 - 16) * t)
            g = int(185 + (182 - 185) * t)
            b = int(129 + (212 - 129) * t)
            gpx[x, y] = (r, g, b, 255)
    img.paste(grad, (0, 0), mask)

    # Crisp white 'H' glyph with dark accent center dot
    bar_w = int(size * 0.13)
    margin_x = int(size * 0.23)
    margin_y = int(size * 0.22)
    bar_r = max(2, int(size * 0.04))
    draw.rounded_rectangle((margin_x, margin_y, margin_x + bar_w, size - margin_y), radius=bar_r, fill=(255, 255, 255, 255))
    draw.rounded_rectangle((size - margin_x - bar_w, margin_y, size - margin_x, size - margin_y), radius=bar_r, fill=(255, 255, 255, 255))
    mid_h = int(size * 0.12)
    draw.rounded_rectangle((margin_x, size // 2 - mid_h // 2, size - margin_x, size // 2 + mid_h // 2), radius=bar_r, fill=(255, 255, 255, 255))
    dot_r = int(size * 0.085)
    draw.ellipse((size // 2 - dot_r, size // 2 - dot_r, size // 2 + dot_r, size // 2 + dot_r), fill=(11, 15, 23, 255))

    if with_checkmark:
        # Bold glowing green circle + thick white checkmark in bottom-right corner
        bd = int(size * 0.48)
        bx0 = size - bd - int(size * 0.02)
        by0 = size - bd - int(size * 0.02)
        bx1 = size - int(size * 0.02)
        by1 = size - int(size * 0.02)
        border = max(3, int(size * 0.045))
        draw.ellipse((bx0 - border, by0 - border, bx1 + border, by1 + border), fill=(255, 255, 255, 255))
        draw.ellipse((bx0, by0, bx1, by1), fill=(22, 163, 74, 255))
        cx0 = bx0 + int(bd * 0.24)
        cy0 = by0 + int(bd * 0.52)
        cx1 = bx0 + int(bd * 0.44)
        cy1 = by0 + int(bd * 0.72)
        cx2 = bx0 + int(bd * 0.78)
        cy2 = by0 + int(bd * 0.30)
        lw = max(4, int(bd * 0.17))
        draw.line([(cx0, cy0), (cx1, cy1), (cx2, cy2)], fill=(255, 255, 255, 255), width=lw, joint="curve")

    return img


def _draw_overlay_checkmark(size: int = 128) -> Image.Image:
    """Draw a standalone ultra-crisp green circle with bold white checkmark for Windows Taskbar overlay."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = int(size * 0.04)
    # Outer white ring for crisp contrast against both dark & light Windows taskbars
    draw.ellipse((pad, pad, size - pad, size - pad), fill=(255, 255, 255, 255))
    inner = int(size * 0.11)
    draw.ellipse((inner, inner, size - inner, size - inner), fill=(22, 197, 94, 255))
    # Thick bold white checkmark
    p1 = (int(size * 0.27), int(size * 0.53))
    p2 = (int(size * 0.44), int(size * 0.71))
    p3 = (int(size * 0.75), int(size * 0.31))
    lw = max(6, int(size * 0.15))
    draw.line([p1, p2, p3], fill=(255, 255, 255, 255), width=lw, joint="curve")
    # Round endpoints smoothly
    r = lw // 2
    for px, py in (p1, p2, p3):
        draw.ellipse((px - r, py - r, px + r, py + r), fill=(255, 255, 255, 255))
    return img


def _draw_overlay_connecting(size: int = 128) -> Image.Image:
    """Draw an amber dot overlay while connecting."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = int(size * 0.06)
    draw.ellipse((pad, pad, size - pad, size - pad), fill=(255, 255, 255, 255))
    inner = int(size * 0.13)
    draw.ellipse((inner, inner, size - inner, size - inner), fill=(245, 158, 11, 255))
    r = int(size * 0.09)
    cy = size // 2
    for frac in (0.31, 0.50, 0.69):
        cx = int(size * frac)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255))
    return img


def ensure_taskbar_icons() -> dict[str, Path]:
    """Generate cached multi-resolution .ico assets in runtime dir for taskbar & overlay badges."""
    ensure_dirs()
    paths = {
        "base": RUNTIME_DIR / "tb_base_v2.ico",
        "connected": RUNTIME_DIR / "tb_connected_v2.ico",
        "overlay_connected": RUNTIME_DIR / "tb_overlay_check_v2.ico",
        "overlay_connecting": RUNTIME_DIR / "tb_overlay_conn_v2.ico",
    }
    if not paths["base"].is_file():
        _draw_base_logo(256, with_checkmark=False).save(
            paths["base"], format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)]
        )
    if not paths["connected"].is_file():
        _draw_base_logo(256, with_checkmark=True).save(
            paths["connected"], format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)]
        )
    if not paths["overlay_connected"].is_file():
        _draw_overlay_checkmark(128).save(
            paths["overlay_connected"], format="ICO", sizes=[(16, 16), (20, 20), (24, 24), (32, 32)]
        )
    if not paths["overlay_connecting"].is_file():
        _draw_overlay_connecting(128).save(
            paths["overlay_connecting"], format="ICO", sizes=[(16, 16), (20, 20), (24, 24), (32, 32)]
        )
    return paths


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, s: str) -> "_GUID":
        return cls.from_buffer_copy(uuid.UUID(s).bytes_le)


def _load_hicon(path: Path, size: int) -> int:
    if sys.platform != "win32" or not path.is_file():
        return 0
    try:
        user32 = ctypes.windll.user32
        user32.LoadImageW.argtypes = [
            wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
            ctypes.c_int, ctypes.c_int, wintypes.UINT,
        ]
        user32.LoadImageW.restype = wintypes.HANDLE
        h = user32.LoadImageW(None, str(path), IMAGE_ICON, size, size, LR_LOADFROMFILE)
        return int(h or 0)
    except Exception:
        return 0


def _set_taskbar_overlay_com(hwnd: int, hicon: int, description: str) -> bool:
    """Call ITaskbarList3::SetOverlayIcon safely on an STA COM context."""
    if sys.platform != "win32" or not hwnd:
        return False
    ole32 = ctypes.windll.ole32
    inited = False
    ptr = ctypes.c_void_p()
    try:
        hr_init = ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
        inited = hr_init in (0, 1)  # S_OK or S_FALSE
        clsid = _GUID.from_str("{56FDF344-FD6D-11D0-958A-006097C9A090}")
        iid = _GUID.from_str("{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}")
        hr = ole32.CoCreateInstance(
            ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(ptr)
        )
        if hr != 0 or not ptr.value:
            return False
        vtable_ptr = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value
        vtable = (ctypes.c_void_p * 22).from_address(vtable_ptr)
        hr_tb = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[3])(ptr)
        if hr_tb != 0:
            return False
        set_overlay = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, wintypes.HWND, wintypes.HICON, wintypes.LPCWSTR
        )(vtable[18])
        hr_ov = set_overlay(ptr, wintypes.HWND(hwnd), wintypes.HICON(hicon), description)
        return hr_ov == 0
    except Exception:
        return False
    finally:
        if ptr.value:
            try:
                vtable_ptr = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value
                vtable = (ctypes.c_void_p * 4).from_address(vtable_ptr)
                ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])(ptr)
            except Exception:
                pass
        if inited:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass


class TaskbarController:
    """Manages HidiRay's Windows Taskbar button icon and green checkmark badge on connect."""

    def __init__(self):
        self._lock = threading.Lock()
        self._window: Any = None
        self._hwnd: int = 0
        self._last_status: str = "disconnected"
        self._icons: dict[str, Path] = {}
        self._hicons: dict[str, int] = {}

    def _ensure_loaded(self) -> None:
        if self._icons:
            return
        self._icons = ensure_taskbar_icons()
        if sys.platform == "win32":
            self._hicons = {
                "base_big": _load_hicon(self._icons["base"], 32),
                "base_small": _load_hicon(self._icons["base"], 16),
                "conn_big": _load_hicon(self._icons["connected"], 32),
                "conn_small": _load_hicon(self._icons["connected"], 16),
                "ov_conn": _load_hicon(self._icons["overlay_connected"], 16),
                "ov_busy": _load_hicon(self._icons["overlay_connecting"], 16),
            }

    def attach(self, window: Any) -> None:
        with self._lock:
            self._window = window
        self.refresh_hwnd()

    def refresh_hwnd(self) -> int:
        if sys.platform != "win32":
            return 0
        hwnd = 0
        win = self._window
        if win is not None:
            try:
                native = getattr(win, "native", None)
                if native is not None and hasattr(native, "Handle"):
                    hwnd = int(native.Handle.ToInt64())
            except Exception:
                pass
        if not hwnd:
            try:
                hwnd = int(ctypes.windll.user32.FindWindowW(None, "HidiRay") or 0)
            except Exception:
                hwnd = 0
        if hwnd:
            with self._lock:
                self._hwnd = hwnd
        return hwnd

    def _apply_wm_icon(self, hwnd: int, connected_baked: bool = False) -> None:
        if sys.platform != "win32" or not hwnd:
            return
        try:
            user32 = ctypes.windll.user32
            user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.SendMessageW.restype = ctypes.c_long
            big = self._hicons.get("conn_big" if connected_baked else "base_big", 0)
            small = self._hicons.get("conn_small" if connected_baked else "base_small", 0)
            if big:
                user32.SendMessageW(wintypes.HWND(hwnd), WM_SETICON, ICON_BIG, big)
            if small:
                user32.SendMessageW(wintypes.HWND(hwnd), WM_SETICON, ICON_SMALL, small)
        except Exception:
            pass

    def set_status(self, status: str) -> None:
        """Update Taskbar icon & green checkmark overlay badge asynchronously."""
        with self._lock:
            self._last_status = status

        def _worker() -> None:
            if sys.platform != "win32":
                return
            try:
                self._ensure_loaded()
                hwnd = self.refresh_hwnd()
                if not hwnd:
                    return
                small_tb = _is_small_taskbar_icons()
                if status == "connected":
                    if small_tb:
                        _set_taskbar_overlay_com(hwnd, 0, "")
                        self._apply_wm_icon(hwnd, connected_baked=True)
                    else:
                        self._apply_wm_icon(hwnd, connected_baked=False)
                        ok = _set_taskbar_overlay_com(hwnd, self._hicons.get("ov_conn", 0), "Connected")
                        if not ok:
                            self._apply_wm_icon(hwnd, connected_baked=True)
                elif status == "connecting":
                    self._apply_wm_icon(hwnd, connected_baked=False)
                    _set_taskbar_overlay_com(hwnd, self._hicons.get("ov_busy", 0), "Connecting")
                else:
                    _set_taskbar_overlay_com(hwnd, 0, "")
                    self._apply_wm_icon(hwnd, connected_baked=False)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()
