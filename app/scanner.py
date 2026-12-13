"""目录扫描与文件索引：把授权目录里的文件整理成可分析的清单。"""
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path
from typing import Any

from .db import Database
from . import security

# 扫描上限，避免用户选了一个巨大的目录时卡死
MAX_FILES = 3000
MAX_DEPTH = 6
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "$recycle.bin",
             "system volume information", ".idea", ".vscode", "dist", "build"}
SKIP_EXTS = {"tmp", "log", "crdownload", "part", "lnk"}

TEXT_EXTS = {"txt", "md", "py", "js", "ts", "html", "css", "json", "csv",
             "xml", "yml", "yaml", "ini", "cfg", "log", "java", "c", "cpp", "h"}


def file_category(ext: str, rules: dict[str, str]) -> str:
    ext = ext.lower().lstrip(".")
    if ext in rules:
        return rules[ext]
    return "其他"


def quick_hash(path: Path, chunk: int = 1 << 20) -> str:
    """大小 + 头尾采样哈希，足够识别重复文件且比全量快得多。"""
    try:
        size = path.stat().st_size
        h = hashlib.sha1()
        h.update(str(size).encode())
        with open(path, "rb") as f:
            h.update(f.read(min(chunk, size)))
            if size > chunk * 2:
                f.seek(-chunk, os.SEEK_END)
                h.update(f.read(chunk))
        return h.hexdigest()[:16]
    except OSError:
        return ""


def text_preview(path: Path, limit: int = 400) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return " ".join(f.read(limit).split())
    except OSError:
        return ""


def scan_root(root: str, rules: dict[str, str], progress=None) -> list[dict[str, Any]]:
    """扫描一个目录，返回文件记录列表。"""
    base = Path(root)
    out: list[dict[str, Any]] = []
    if not base.exists():
        return out
    count = 0
    for dirpath, dirnames, filenames in os.walk(base):
        depth = len(Path(dirpath).relative_to(base).parts)
        dirnames[:] = [d for d in dirnames
                       if d.lower() not in SKIP_DIRS and not d.startswith(".")]
        if depth >= MAX_DEPTH:
            dirnames[:] = []
        for fn in filenames:
            if count >= MAX_FILES:
                return out
            p = Path(dirpath) / fn
            ext = p.suffix.lower().lstrip(".")
            if ext in SKIP_EXTS:
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            out.append({
                "path": str(p),
                "name": fn,
                "ext": ext,
                "size": st.st_size,
                "mtime": st.st_mtime,
                "category": file_category(ext, rules),
                "content_hash": quick_hash(p),
            })
            count += 1
            if progress and count % 200 == 0:
                progress(count)
    return out


def rescan(db: Database, root_id: int | None = None, progress=None) -> dict[str, Any]:
    """重新扫描并写入索引。"""
    rules = db.rules_map()
    roots = [r for r in db.list_roots(only_enabled=True)
             if root_id is None or r["id"] == root_id]
    total = 0
    for r in roots:
        db.clear_files(r["id"])
        records = scan_root(r["path"], rules, progress)
        for rec in records:
            db.upsert_file(r["id"], rec["path"], rec["name"], rec["ext"],
                           rec["size"], rec["mtime"], rec["category"], rec["content_hash"])
        total += len(records)
    return {"roots": len(roots), "files": total, "scanned_at": time.strftime("%Y-%m-%d %H:%M:%S")}


def human_size(num: int) -> str:
    val = float(num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024 or unit == "TB":
            return f"{val:.0f} {unit}" if unit == "B" else f"{val:.1f} {unit}"
        val /= 1024
    return f"{val:.1f} TB"


def build_inventory(db: Database, max_files: int = 400) -> str:
    """生成给模型看的文件清单文本，控制在合理长度内。"""
    files = db.list_files(limit=max_files)
    if not files:
        return "（索引为空：还没有扫描到任何文件）"
    lines = []
    for f in files:
        ts = time.strftime("%Y-%m-%d", time.localtime(f["mtime"]))
        try:
            rel = str(Path(f["path"]).parent)
        except Exception:  # noqa: BLE001
            rel = ""
        lines.append(f"- {f['name']} | {human_size(f['size'])} | {ts} | {f['category']} | 目录: {rel}")
    dup = db.duplicate_groups()
    dup_txt = ""
    if dup:
        dup_txt = "\n\n内容完全相同的文件组（哈希一致，可考虑只保留最新版）：\n"
        for g in dup[:10]:
            names = "、".join(f"{x['name']}（{time.strftime('%Y-%m-%d', time.localtime(x['mtime']))}）"
                             for x in g["files"])
            dup_txt += f"- {names}\n"
    return "\n".join(lines) + dup_txt


def resolve_in_root(name_or_path: str, roots: list[str]) -> Path | None:
    """把模型给出的文件名解析成授权目录内的真实路径。"""
    candidate = Path(name_or_path)
    if candidate.is_absolute() and candidate.exists():
        try:
            return security.assert_allowed(candidate, roots)
        except security.PathDenied:
            return None
    # 在授权目录里按文件名查找
    stem = candidate.name
    for root in roots:
        for dirpath, _dirnames, filenames in os.walk(root):
            if stem in filenames:
                return Path(dirpath) / stem
    return None
