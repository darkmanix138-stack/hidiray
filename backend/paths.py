"""Path management for HidiRay (source, portable, and single-file frozen .exe compatible)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def get_base_dir() -> Path:
    """Return application root directory (works in source mode and frozen exe)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_dir() -> Path:
    """Return directory containing bundled frontend resources."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return get_base_dir()


def get_data_dir() -> Path:
    """Return persistent data directory.

    - In source mode: <repo>/data
    - In frozen .exe mode:
        * If a portable 'data/cores' folder sits next to HidiRay.exe, use '<exe_dir>/data'
        * Otherwise (single-file HidiRay.exe moved anywhere like Desktop), use '%LOCALAPPDATA%/HidiRay/data'
          so Desktop stays clean and bundled cores in LocalAppData are always found!
    """
    if getattr(sys, "frozen", False):
        portable = get_base_dir() / "data"
        if (portable / "cores").is_dir():
            return portable
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app) / "HidiRay" / "data"
    return get_base_dir() / "data"


BASE_DIR = get_base_dir()
RESOURCE_DIR = get_resource_dir()
FRONTEND_DIR = RESOURCE_DIR / "frontend"

DATA_DIR = get_data_dir()
CORES_DIR = DATA_DIR / "cores"
ASSETS_DIR = DATA_DIR / "assets"
RUNTIME_DIR = DATA_DIR / "runtime"
LOGS_DIR = DATA_DIR / "logs"
DB_PATH = DATA_DIR / "hidiray.db"


def ensure_dirs() -> None:
    """Create all required runtime directories."""
    for d in (DATA_DIR, CORES_DIR, ASSETS_DIR, RUNTIME_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)
