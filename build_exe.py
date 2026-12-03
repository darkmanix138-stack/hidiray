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

    for src_dir, dst_dir, names in [
        (ROOT / "data" / "cores", app_cores, ("xray.exe", "sing-box.exe", "geoip.dat", "geosite.dat")),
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


def build() -> None:
    generate_icon(ICON_PATH)

    # Remove old onedir folder if present so dist\HidiRay.exe is unambiguous
    old_dir = ROOT / "dist" / "HidiRay"
    if old_dir.is_dir():
        shutil.rmtree(old_dir, ignore_errors=True)

    # If HidiRay.exe is currently running, rename it out of the way cleanly (safe on Windows NTFS)
    target_exe = ROOT / "dist" / "HidiRay.exe"
    if target_exe.is_file():
        try:
            target_exe.unlink()
        except PermissionError:
            import time as _t
            backup_old = ROOT / "dist" / f"HidiRay.old.{int(_t.time())}.exe"
            target_exe.rename(backup_old)
            print(f"Existing HidiRay.exe is running; moved to {backup_old.name}", flush=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "HidiRay",
        "--icon",
        str(ICON_PATH),
        "--add-data",
        f"{ROOT / 'frontend'};frontend",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
        "--hidden-import",
        "pystray._win32",
        "--hidden-import",
        "PIL._tkinter_finder",
        str(ROOT / "main.py"),
    ]
    print("Running PyInstaller (--onefile):", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=str(ROOT))

    install_cores_to_appdata()

    exe_path = ROOT / "dist" / "HidiRay.exe"
    print(f"\nSingle-file build complete! Executable: {exe_path} ({exe_path.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    build()
