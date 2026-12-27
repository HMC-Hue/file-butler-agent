"""整理结果的输出位置：默认原目录，也可选择桌面统一目录。"""
from __future__ import annotations

from pathlib import Path

DESKTOP_FOLDER_NAME = "文件管家整理结果"


def output_dir(db, create: bool = False) -> Path | None:
    """返回当前输出目录；未启用桌面输出时返回第一个授权目录。"""
    if db.get_setting("output_desktop", "0") == "1":
        target = Path.home() / "Desktop" / DESKTOP_FOLDER_NAME
        if create:
            target.mkdir(parents=True, exist_ok=True)
        return target
    roots = db.root_paths()
    return Path(roots[0]) if roots else None


def execution_roots(db) -> list[str]:
    """执行器允许读写的根目录：授权目录 + 可选桌面输出目录。"""
    roots = list(db.root_paths())
    if db.get_setting("output_desktop", "0") == "1":
        target = output_dir(db, create=False)
        if target is not None:
            roots.append(str(target))
    return roots


def output_description(db) -> str:
    target = output_dir(db, create=False)
    if target is None:
        return "尚未设置输出目录"
    return str(target)
