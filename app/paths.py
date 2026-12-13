"""应用路径与应用数据目录。

数据目录优先放在 %LOCALAPPDATA%\\FileButler；若不可写（受限环境），
退回项目内的 data/ 目录，保证程序在任何情况下都能启动。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "FileButler"
APP_DIR = Path(__file__).resolve().parent.parent
UI_DIR = APP_DIR / "ui"


def _is_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except Exception:  # noqa: BLE001
        return False


def _resolve_data_dir() -> Path:
    candidates = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / APP_NAME)
    candidates.append(APP_DIR / "data")
    for cand in candidates:
        if _is_writable(cand):
            return cand
    return APP_DIR / "data"


DATA_DIR = _resolve_data_dir()
DB_PATH = DATA_DIR / "filebutler.db"
TRASH_DIR = DATA_DIR / "trash"
LOG_DIR = DATA_DIR / "logs"


def ensure_dirs() -> None:
    for d in (DATA_DIR, TRASH_DIR, LOG_DIR):
        d.mkdir(parents=True, exist_ok=True)


def resource_path(relative: str) -> Path:
    """兼容 PyInstaller 打包后的资源路径。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative
    return APP_DIR / relative
