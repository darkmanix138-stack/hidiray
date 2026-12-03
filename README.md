# HidiRay — Modern Dual-Core Windows Proxy Client

<div align="center">

**کلاینت پروکسی مدرن ویندوز — ترکیب سادگی و مدیریت اشتراک Hiddify با قدرت تک‌کانفیگ v2rayN**

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20(x64)-0078D6?style=for-the-badge&logo=windows)](#دانلود-و-اجرای-سریع-download)
[![Cores](https://img.shields.io/badge/Cores-Xray--core%20%2B%20sing--box-10b981?style=for-the-badge)](#ویژگیهای-کلیدی)
[![Languages](https://img.shields.io/badge/UI-فارسی%20(RTL)%20%7C%20English%20(LTR)-6366f1?style=for-the-badge)](#ویژگیهای-کلیدی)

### ⬇️ [دانلود مستقیم نسخه اجرایی ویندوز (HidiRay.exe — Releases)](https://github.com/darkmanix138-stack/hidiray/releases/latest)

</div>

---

## معرفی (Overview)

**HidiRay** یک کلاینت دسکتاپ متن‌باز و پرسرعت برای ویندوز است که با هدف ترکیب بهترین ویژگی‌های **Hiddify** (رابط کاربری مدرن، مدیریت هوشمند اشتراک‌ها، نمایش حجم و تاریخ انقضا، انتخاب خودکار سریع‌ترین سرور) و **v2rayN** (مدیریت دقیق تک‌کانفیگ‌ها، ویرایشگر کامل فرم و JSON خام، تست پینگ سریع TCP، مسیریابی پیشرفته) ساخته شده است.

---

## ویژگی‌های کلیدی

- **موتور دوگانه هوشمند (Dual-Core):** پشتیبانی همزمان از **Xray-core** و **sing-box** با تشخیص خودکار بهترین هسته برای هر پروتکل و حالت اتصال + دانلود خودکار هسته‌ها و فایل‌های `geoip.dat` / `geosite.dat` ایران.
- **۳ حالت اتصال:**
  - **System Proxy:** تنظیم خودکار پروکسی سیستم ویندوز.
  - **TUN (VPN):** تونل سراسری تمام ترافیک سیستم و برنامه‌ها (با اجرای خودکار به عنوان Administrator و بسته شدن خودکار پنجره قبلی).
  - **Manual Port:** فقط باز کردن پورت‌های محلی HTTP / SOCKS5 (با قابلیت اشتراک‌گذاری روی LAN / Wi-Fi).
- **پایداری و سرعت بالا:**
  - تنظیم خودکار `TCP Keep-Alive`، `tcpNoDelay`، Keep-Alive روی `gRPC` و `WebSocket`، کش DNS، بهینه‌سازی `TUN MTU (1400)` و رد کردن `QUIC` در حالت TUN برای جلوگیری از گیر کردن سایت‌ها.
  - **اتصال مجدد خودکار (Auto-Reconnect)** در صورت افت ناگهانی هسته یا تغییر شبکه.
  - پشتیبانی از **TLS Fragment** ضد فیلترینگ (Anti-DPI) و **Mux**.
- **جداسازی کامل اشتراک‌ها، کانفیگ‌های دستی و گروه‌های اختصاصی:**
  - **کانفیگ‌های دستی** در تب جداگانه نگهداری می‌شوند و با اشتراک‌ها ترکیب نمی‌شوند.
  - امکان **ساخت گروه‌های اختصاصی دلخواه** (با نام و آیکون دلخواه مثل «گیمینگ»، «سرورهای شخصی» و...) دقیقاً مشابه بخش کانفیگ‌های دستی.
  - هر **اشتراک** بخش و لیست سرورهای مستقل خودش را دارد + امکان افزودن کانفیگ دستی داخل هر اشتراک (که با آپدیت ساب پاک نمی‌شود).
- **پشتیبانی گسترده از لینک‌های اشتراک و پروژه‌های دیگر:**
  - پشتیبانی از `Hiddify`، `Happ (happ://)`، `V2Box (v2box://)`، `Shadowrocket (shadowrocket:// / sub://)`، `Outline (ssconf://)`، `v2rayNG / v2rayN`، `NekoBox / Karing / Clash / Mihomo / FlClash`، `BPB Panel`، `SIP008`، `sing-box / Xray JSON` و تبدیل خودکار لینک‌های `GitHub blob` به `raw`.
- **بررسی خودکار بروزرسانی (Check for Updates):**
  - بررسی خودکار نسخه‌های جدید گیت‌هاب با **بنر اطلاع‌رسانی در بالای برنامه** + دکمه بررسی دستی در تنظیمات.
- **بخش اختصاصی «بلاک و استثنا» (Bypass & Block):**
  - افزودن **لینک، سایت یا IP** برای عبور مستقیم (بدون VPN) یا مسدودسازی کامل (Block).
  - افزودن **برنامه‌های ویندوز (`.exe`)** از طریق انتخاب فایل یا لیست زنده برنامه‌های در حال اجرا تا ترافیک برنامه از VPN رد نشود یا بلاک شود.
- **پینگ TCP دقیق (حتی در حالت TUN) + انتخاب بهترین سرور + تست سرعت:**
  - تست همزمان پینگ TCP با دور زدن مجازی TUN از طریق کارت شبکه فیزیکی ویندوز (`IP_UNICAST_IF`) برای نمایش پینگ واقعی.
  - تست سرعت واقعی **دانلود و آپلود** و بررسی **IP خارجی به همراه پرچم کشور**.
- **رابط کاربری مدرن با ۱۰ تم سه‌بعدی (3D) و هاله متحرک اتصال:**
  - پشتیبانی کامل از **فارسی (RTL)** و **انگلیسی (LTR)**.
  - ۱۰ تم سه‌بعدی متحرک شامل **ونوم ۳D (`Venom 3D`)**، `زمردی ۳D`، `نئون سایبری`، `ماتریکس ۳D`، `کهکشان ۳D`، `اقیانوس ۳D`، `شفق نوردیک`، `غروب آتشین`، `فضایی OLED` و `روشن شیشه‌ای`.
  - دکمه اتصال با **هاله درخشان و متحرک** هنگام متصل بودن، تیک سبز اتصال روی آیکون **Taskbar ویندوز**، و گزینه اجرای خودکار با روشن شدن ویندوز.

---

## پروتکل‌های پشتیبانی‌شده

| پروتکل | لینک اشتراک‌گذاری | Xray-core | sing-box |
| :--- | :--- | :---: | :---: |
| **VLESS** (Vision / REALITY / TLS / WS / gRPC / XHTTP / HTTPUpgrade) | `vless://` | ✅ | ✅ |
| **VMess** (TCP / WS / gRPC / H2 / TLS) | `vmess://` | ✅ | ✅ |
| **Trojan** (TCP / WS / gRPC / TLS / REALITY) | `trojan://` | ✅ | ✅ |
| **Shadowsocks** (AEAD / 2022) | `ss://` | ✅ | ✅ |
| **Hysteria2** (Obfs Salamander) | `hy2://` / `hysteria2://` | — | ✅ |
| **TUIC v5** | `tuic://` | — | ✅ |
| **AnyTLS** | `anytls://` | — | ✅ |
| **WireGuard / WARP** | `wg://` / `wireguard://` / `warp://` | ✅ | ✅ |
| **SOCKS5 / SOCKS4** | `socks://` / `socks4://` | ✅ | ✅ |

همچنین از ورودی‌های **Base64**، **Clash YAML**، **لینک‌های اشتراک (Subscription URL)** و **JSON خام Outbound** پشتیبانی می‌کند.

---

## دانلود و اجرای سریع (Download)

### روش ۱: اجرای مستقیم فایل EXE (پیشنهادی)
1. فایل تک‌نسخه‌ای **[HidiRay.exe](https://github.com/darkmanix138-stack/hidiray/releases/latest)** را از بخش **Releases** دانلود و اجرا کنید (نیازی به نصب Python ندارد).
2. در اولین اجرا، اگر هسته‌های `xray.exe` یا `sing-box.exe` نصب نبودند، از تب **«هسته‌ها و ابزار»** با یک کلیک دانلود می‌شوند.

### روش ۲: اجرا از سورس کد (Python 3.11+)
```powershell
git clone https://github.com/darkmanix138-stack/hidiray.git
cd hidiray
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

### ساخت فایل اجرایی تک‌فایل (`HidiRay.exe`)
```powershell
python build_exe.py
```
فایل نهایی در `dist/HidiRay.exe` ساخته می‌شود.

### اجرای تست‌های خودکار
```powershell
python tests/test_suite.py
```

---

## ساختار پروژه (Project Structure)

```text
hidiray/
├── main.py                  # نقطه ورود دسکتاپ (pywebview + System Tray + Single-Instance)
├── build_exe.py             # اسکریپت ساخت تک‌فایل PyInstaller (--onefile)
├── requirements.txt         # وابستگی‌های پایتون
├── dist/
│   └── HidiRay.exe          # فایل اجرایی آماده ویندوز (64-bit)
├── backend/
│   ├── config_builder.py    # سازنده کانفیگ Xray-core و sing-box + بهینه‌سازی پایداری
│   ├── core_manager.py      # مدیریت فرآیند هسته، ترافیک زنده و Auto-Reconnect
│   ├── database.py          # لایه دیتابیس SQLite (اشتراک‌ها، کانفیگ‌ها، قوانین، تنظیمات)
│   ├── downloader.py        # دانلود خودکار Xray، sing-box و فایل‌های Geo
│   ├── parsers.py           # پارسر پروتکل‌ها، Base64 و Clash YAML
│   ├── server.py            # سرور محلی REST API + SSE زنده
│   ├── subscriptions.py     # دریافت و بروزرسانی اشتراک‌ها و هدرهای حجم/انقضا
│   ├── sysproxy.py          # پروکسی سیستم ویندوز، ادمین UAC، کلیپ‌بورد و لیست برنامه‌ها
│   ├── tester.py            # تست پینگ TCP، تست سرعت دانلود/آپلود و تشخیص پرچم IP
│   └── tray.py              # آیکون و منوی System Tray ویندوز
├── frontend/
│   ├── index.html           # ساختار اصلی رابط کاربری
│   ├── styles/app.css       # استایل‌ها و ۹ تم سه‌بعدی
│   └── js/                  # کنترلر UI، موتور پس‌زمینه 3D، نمودار ترافیک، پرچم‌ها و دوزبانه
└── tests/
    └── test_suite.py        # تست‌های واحد و یکپارچه‌سازی
```
