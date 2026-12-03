"""Native Windows System Tray icon and bilingual menu for HidiRay."""
from __future__ import annotations

import threading
from typing import Callable

from PIL import Image, ImageDraw
import pystray

from backend.server import HidiRayApp


def _draw_tray_icon(status: str = "disconnected") -> Image.Image:
    """Render a crisp 64x64 tray icon reflecting connection status."""
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if status == "connected":
        bg = (16, 185, 129, 255)      # Emerald green
        ring = (6, 182, 212, 255)
    elif status == "connecting":
        bg = (245, 158, 11, 255)      # Amber
        ring = (251, 191, 36, 255)
    else:
        bg = (51, 65, 85, 255)        # Slate gray
        ring = (100, 116, 139, 255)

    draw.rounded_rectangle((4, 4, size - 4, size - 4), radius=16, fill=bg, outline=ring, width=3)
    # Draw crisp stylized 'H' glyph
    bar_w = 8
    draw.rounded_rectangle((16, 16, 16 + bar_w, size - 16), radius=3, fill=(255, 255, 255, 255))
    draw.rounded_rectangle((size - 16 - bar_w, 16, size - 16, size - 16), radius=3, fill=(255, 255, 255, 255))
    draw.rounded_rectangle((18, 28, size - 18, 36), radius=3, fill=(255, 255, 255, 255))
    return img


class TrayController:
    """Runs pystray icon in a background thread and stays synced with HidiRayApp."""

    def __init__(
        self,
        app: HidiRayApp,
        on_show: Callable[[], None],
        on_quit: Callable[[], None],
    ):
        self.app = app
        self._on_show = on_show
        self._on_quit = on_quit
        self._icon: pystray.Icon | None = None

    def _lbl(self, fa: str, en: str) -> str:
        lang = self.app.db.get_settings().get("language", "fa")
        return fa if lang == "fa" else en

    def _build_menu(self) -> pystray.Menu:
        st = self.app.core.get_state()
        connected = st["status"] in ("connected", "connecting")
        mode = self.app.db.get_settings().get("proxy_mode", "system")

        def _toggle_conn(icon, item):
            def _run():
                try:
                    if connected:
                        self.app.disconnect_action()
                    else:
                        self.app.connect_action()
                except Exception:
                    pass
            threading.Thread(target=_run, daemon=True).start()

        def _set_mode(new_mode: str):
            def _handler(icon, item):
                def _run():
                    try:
                        self.app.db.update_settings({"proxy_mode": new_mode})
                        if self.app.core.status == "connected":
                            self.app.connect_action()
                        else:
                            self.app.core.active_proxy_mode = new_mode
                            self.app.broadcast("state", self.app.core.get_state())
                        self.refresh()
                    except Exception:
                        pass
                threading.Thread(target=_run, daemon=True).start()
            return _handler

        return pystray.Menu(
            pystray.MenuItem(
                self._lbl("نمایش HidiRay", "Show HidiRay"),
                lambda icon, item: self._on_show(),
                default=True,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                self._lbl("قطع اتصال", "Disconnect") if connected else self._lbl("اتصال", "Connect"),
                _toggle_conn,
            ),
            pystray.MenuItem(
                self._lbl("حالت پروکسی", "Proxy Mode"),
                pystray.Menu(
                    pystray.MenuItem(
                        self._lbl("پروکسی سیستم", "System Proxy"),
                        _set_mode("system"),
                        checked=lambda item: mode == "system",
                        radio=True,
                    ),
                    pystray.MenuItem(
                        self._lbl("PAC (سایت ایرانی مستقیم)", "PAC (Iran Direct)"),
                        _set_mode("pac"),
                        checked=lambda item: mode == "pac",
                        radio=True,
                    ),
                    pystray.MenuItem(
                        "TUN (VPN)",
                        _set_mode("tun"),
                        checked=lambda item: mode == "tun",
                        radio=True,
                    ),
                    pystray.MenuItem(
                        self._lbl("فقط پورت محلی", "Manual Port"),
                        _set_mode("manual"),
                        checked=lambda item: mode == "manual",
                        radio=True,
                    ),
                ),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                self._lbl("خروج کامل", "Quit"),
                lambda icon, item: self._on_quit(),
            ),
        )

    def start(self) -> None:
        st = self.app.core.get_state()["status"]
        self._icon = pystray.Icon(
            "HidiRay",
            _draw_tray_icon(st),
            "HidiRay",
            menu=self._build_menu(),
        )
        threading.Thread(target=self._icon.run, daemon=True).start()

    def refresh(self) -> None:
        if not self._icon:
            return
        try:
            st = self.app.core.get_state()
            self._icon.icon = _draw_tray_icon(st["status"])
            node = st.get("active_config_name") or ""
            self._icon.title = f"HidiRay — {st['status']}" + (f" ({node})" if node and st["status"] == "connected" else "")
            self._icon.menu = self._build_menu()
            self._icon.update_menu()
        except Exception:
            pass

    def stop(self) -> None:
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
