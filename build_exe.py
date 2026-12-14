"""Build a TRUE single-file standalone Windows HidiRay.exe (--onefile) + install cores in LocalAppData."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
ICON_PATH = ROOT / "data" / "hidiray.ico"


def generate_icon(path: Path) -> None:
    """Create a multi-size crisp Windows .ico matching the HidiRay brand logo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / (size - 1)
        r = int(16 * (1 - t) + 6 * t)
        g = int(185 * (1 - t) + 182 * t)
        b = int(129 * (1 - t) + 212 * t)
        gdraw.line([(0, y), (size, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (size, size), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle((12, 12, size - 12, size - 12), radius=58, fill=255)
    img.paste(grad, (0, 0), mask)

    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((66, 62, 96, size - 62), radius=14, fill=(255, 255, 255, 255))
    draw.rounded_rectangle((size - 96, 62, size - 66, size - 62), radius=14, fill=(255, 255, 255, 255))
    draw.rounded_rectangle((74, 113, size - 74, 143), radius=14, fill=(255, 255, 255, 255))
    draw.ellipse((110, 110, 146, 146), fill=(10, 14, 23, 255))

    img.save(path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])


def install_cores_to_appdata() -> Path:
    """Install Xray-core, sing-box, geoip.dat, geosite.dat into %LOCALAPPDATA%\\HidiRay\\data so HidiRay.exe works from ANY folder."""
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    app_data = Path(local_app) / "HidiRay" / "data"
    app_cores = app_data / "cores"
    app_assets = app_data / "assets"
    app_cores.mkdir(parents=True, exist_ok=True)
    app_assets.mkdir(parents=True, exist_ok=True)

    app_pt = app_cores / "pt"
    app_pt.mkdir(parents=True, exist_ok=True)
    for src_dir, dst_dir, names in [
        (ROOT / "data" / "cores", app_cores, ("xray.exe", "sing-box.exe", "aether.exe", "geoip.dat", "geosite.dat")),
        (ROOT / "data" / "cores" / "pt", app_pt, ("psiphon-tunnel-core.exe", "psiphon-servers.txt", "servers.dat")),
        (ROOT / "data" / "assets", app_assets, ("geoip.dat", "geosite.dat")),
    ]:
        for name in names:
            src = src_dir / name
            if src.is_file():
                try:
                    shutil.copy2(src, dst_dir / name)
                    print(f"Installed {name} -> {dst_dir}", flush=True)
                except PermissionError:
                    print(f"Skipped locked {name} (already running in {dst_dir})", flush=True)
    return app_data


EXCLUDED_MODULES = (
    "tkinter",
    "_tkinter",
    "unittest",
    "pydoc",
    "doctest",
    "test",
    "setuptools",
    "pip",
    "wheel",
    "xmlrpc",
    "ftplib",
    "imaplib",
    "poplib",
    "smtplib",
    "nntplib",
    "telnetlib",
    "turtle",
    "lib2to3",
)


def _pyinstaller_common_args() -> list[str]:
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        "HidiRay",
        "--icon",
        str(ICON_PATH),
        "--add-data",
        f"{ROOT / 'frontend'};frontend",
        "--add-data",
        f"{ROOT / 'data' / 'assets' / 'psiphon'};psiphon",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
        "--hidden-import",
        "pystray._win32",
    ]
    for mod in EXCLUDED_MODULES:
        args.extend(["--exclude-module", mod])
    return args


def build() -> None:
    generate_icon(ICON_PATH)

    # Clean previous dist\HidiRay-Fast & dist\HidiRay staging folders
    fast_dir = ROOT / "dist" / "HidiRay-Fast"
    onedir_out = ROOT / "dist" / "HidiRay"
    for d in (fast_dir, onedir_out):
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)

    # 1. Build ULTRA-FAST --onedir layout (for HidiRay-Setup.exe: instant boot, zero temp extraction, 1 process!)
    cmd_dir = _pyinstaller_common_args() + ["--onedir", str(ROOT / "main.py")]
    print("Running PyInstaller (--onedir fast install):", " ".join(cmd_dir), flush=True)
    subprocess.check_call(cmd_dir, cwd=str(ROOT))
    onedir_out.rename(fast_dir)
    print(f"Fast onedir build complete -> {fast_dir}", flush=True)

    # 2. Build slim portable single-file HidiRay.exe (--onefile)
    target_exe = ROOT / "dist" / "HidiRay.exe"
    if target_exe.is_file():
        try:
            target_exe.unlink()
        except PermissionError:
            import time as _t
            backup_old = ROOT / "dist" / f"HidiRay.old.{int(_t.time())}.exe"
            target_exe.rename(backup_old)
            print(f"Existing HidiRay.exe is running; moved to {backup_old.name}", flush=True)

    cmd_onefile = _pyinstaller_common_args() + ["--onefile", str(ROOT / "main.py")]
    print("Running PyInstaller (--onefile portable):", " ".join(cmd_onefile), flush=True)
    subprocess.check_call(cmd_onefile, cwd=str(ROOT))

    install_cores_to_appdata()

    exe_path = ROOT / "dist" / "HidiRay.exe"
    print(f"\nBuilds complete!\n - Fast Setup dir: {fast_dir}\n - Portable EXE: {exe_path} ({exe_path.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    build()
