"""路径安全：所有文件操作都必须落在用户授权的目录内。"""
from __future__ import annotations

import os
from pathlib import Path

# 永远不允许作为整理目标的系统敏感目录
FORBIDDEN_ROOTS = [
    r"C:\Windows",
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    r"C:\ProgramData",
    r"C:\$Recycle.Bin",
    r"C:\System Volume Information",
]

FORBIDDEN_NAMES = {
    "windows", "program files", "program files (x86)", "programdata",
    "$recycle.bin", "system volume information", "system32",
}


class PathDenied(Exception):
    """路径不在授权范围内，或命中保护规则。"""


def normalize(p: str | Path) -> Path:
    """规范化路径：解析相对段、绝对化、统一大小写比较用。"""
    return Path(os.path.abspath(os.path.expandvars(str(p))))


def is_within(child: str | Path, parent: str | Path) -> bool:
    """child 是否等于 parent 或位于其下（大小写不敏感）。"""
    try:
        c = normalize(child)
        p = normalize(parent)
    except Exception:  # noqa: BLE001
        return False
    try:
        c.relative_to(p)
        return True
    except ValueError:
        pass
    # Windows 下用字符串前缀兜底（处理 8.3 短路径等边缘情况）
    cs, ps = str(c).rstrip("\\/").lower(), str(p).rstrip("\\/").lower()
    return cs == ps or cs.startswith(ps + os.sep)


def is_forbidden(path: str | Path) -> bool:
    target = str(normalize(path)).rstrip("\\/").lower()
    if target in {"c:\\", "d:\\", "e:\\"}:
        return True
    for root in FORBIDDEN_ROOTS:
        if target == root.lower() or target.startswith(root.lower() + os.sep):
            return True
    parts = [p.lower() for p in normalize(path).parts]
    return any(part in FORBIDDEN_NAMES for part in parts)


def assert_allowed(path: str | Path, roots: list[str | Path]) -> Path:
    """校验 path 位于任一授权根目录内，且不是系统保护目录。"""
    target = normalize(path)
    if is_forbidden(target):
        raise PathDenied(f"该位置受保护，不能操作：{target}")
    if not roots:
        raise PathDenied("还没有授权任何目录，请先在「设置」里添加要整理的文件夹。")
    for root in roots:
        if is_within(target, root):
            # 防止通过符号链接跳出授权范围
            try:
                real_target = Path(os.path.realpath(target))
                real_root = Path(os.path.realpath(normalize(root)))
                if not is_within(real_target, real_root):
                    raise PathDenied(f"该路径指向授权目录之外：{target}")
            except OSError:
                pass
            return target
    raise PathDenied(f"这个位置不在你授权的整理范围内：{target}")


def unique_path(target: Path) -> Path:
    """目标已存在时追加序号，避免覆盖用户文件。"""
    if not target.exists():
        return target
    stem, suffix = target.stem, target.suffix
    parent = target.parent
    for i in range(1, 1000):
        cand = parent / f"{stem} ({i}){suffix}"
        if not cand.exists():
            return cand
    raise PathDenied(f"无法为 {target.name} 找到可用的新文件名")
