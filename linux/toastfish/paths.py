"""Repo and XDG paths for the Linux app."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
LINUX_DIR = PACKAGE_DIR.parent
REPO_ROOT = LINUX_DIR.parent
RESOURCES_DIR = REPO_ROOT / "Resources"
BUNDLED_DB = RESOURCES_DIR / "inami.db"
CUSTOM_TEMPLATE = RESOURCES_DIR / "自定义模板.xlsx"
ICON_PNG = PACKAGE_DIR / "chika.png"
ICON32_PNG = PACKAGE_DIR / "chika32.png"


def user_data_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))
    path = Path(xdg) / "toastfish"
    path.mkdir(parents=True, exist_ok=True)
    return path


def user_db_path() -> Path:
    dest = user_data_dir() / "inami.db"
    if not dest.exists():
        if not BUNDLED_DB.exists():
            raise FileNotFoundError(f"Bundled database missing: {BUNDLED_DB}")
        shutil.copy2(BUNDLED_DB, dest)
    return dest


def log_dir() -> Path:
    path = user_data_dir() / "Log"
    path.mkdir(parents=True, exist_ok=True)
    return path
