"""SQLite 数据层：设置、授权目录、文件索引、任务、计划步骤、操作日志、归档规则。"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from . import paths

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scan_roots (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    path       TEXT NOT NULL UNIQUE,
    label      TEXT NOT NULL DEFAULT '',
    enabled    INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    root_id      INTEGER NOT NULL REFERENCES scan_roots(id) ON DELETE CASCADE,
    path         TEXT NOT NULL UNIQUE,
    name         TEXT NOT NULL,
    ext          TEXT NOT NULL DEFAULT '',
    size         INTEGER NOT NULL DEFAULT 0,
    mtime        REAL NOT NULL DEFAULT 0,
    category     TEXT NOT NULL DEFAULT '',
    content_hash TEXT NOT NULL DEFAULT '',
    indexed_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_files_root ON files(root_id);
CREATE INDEX IF NOT EXISTS idx_files_hash ON files(content_hash);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    instruction TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'draft',
    plan_json   TEXT NOT NULL DEFAULT '[]',
    summary     TEXT NOT NULL DEFAULT '',
    error       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    finished_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS task_steps (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id   INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    seq       INTEGER NOT NULL,
    tool      TEXT NOT NULL,
    args_json TEXT NOT NULL DEFAULT '{}',
    status    TEXT NOT NULL DEFAULT 'pending',
    result    TEXT NOT NULL DEFAULT '',
    error     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_steps_task ON task_steps(task_id);

CREATE TABLE IF NOT EXISTS operations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id   TEXT NOT NULL,
    task_id    INTEGER,
    op_type    TEXT NOT NULL,
    src        TEXT NOT NULL DEFAULT '',
    dst        TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'done',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ops_batch ON operations(batch_id);

CREATE TABLE IF NOT EXISTS archive_rules (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ext      TEXT NOT NULL,
    category TEXT NOT NULL,
    enabled  INTEGER NOT NULL DEFAULT 1,
    UNIQUE(ext)
);

CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL UNIQUE,
    color TEXT NOT NULL DEFAULT '#3B82F6'
);

CREATE TABLE IF NOT EXISTS file_tags (
    file_path TEXT NOT NULL,
    tag_id    INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (file_path, tag_id)
);
CREATE INDEX IF NOT EXISTS idx_file_tags_path ON file_tags(file_path);
CREATE INDEX IF NOT EXISTS idx_file_tags_tag ON file_tags(tag_id);
"""

DEFAULT_SETTINGS = {
    "api_key": "",
    "api_base": "https://api.deepseek.com",
    "model": "deepseek-chat",
    "max_steps": "40",
    "trash_enabled": "1",
    "theme": "light",
    "output_desktop": "0",
    "onboarded": "0",
}

DEFAULT_RULES = [
    ("pdf", "文档"), ("doc", "文档"), ("docx", "文档"), ("txt", "文档"),
    ("md", "文档"), ("ppt", "演示"), ("pptx", "演示"), ("key", "演示"),
    ("xls", "表格"), ("xlsx", "表格"), ("csv", "表格"),
    ("jpg", "图片"), ("jpeg", "图片"), ("png", "图片"), ("gif", "图片"),
    ("bmp", "图片"), ("webp", "图片"), ("svg", "图片"),
    ("mp4", "视频"), ("avi", "视频"), ("mkv", "视频"), ("mov", "视频"),
    ("mp3", "音频"), ("wav", "音频"), ("flac", "音频"), ("m4a", "音频"),
    ("zip", "压缩包"), ("rar", "压缩包"), ("7z", "压缩包"),
    ("py", "代码"), ("js", "代码"), ("html", "代码"), ("css", "代码"),
    ("java", "代码"), ("c", "代码"), ("cpp", "代码"), ("json", "代码"),
    ("exe", "程序"), ("msi", "程序"),
]


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Database:
    """线程安全的 SQLite 封装（pywebview 的 js_api 会在其他线程回调）。"""

    def __init__(self, db_path: Path | None = None) -> None:
        paths.ensure_dirs()
        self.db_path = db_path or paths.DB_PATH
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()
        self._seed()

    # ---------- 内部 ----------
    def _seed(self) -> None:
        with self._lock:
            for key, value in DEFAULT_SETTINGS.items():
                self._conn.execute(
                    "INSERT OR IGNORE INTO settings(key, value, updated_at) VALUES (?,?,?)",
                    (key, value, now()),
                )
            for ext, cat in DEFAULT_RULES:
                self._conn.execute(
                    "INSERT OR IGNORE INTO archive_rules(ext, category, enabled) VALUES (?,?,1)",
                    (ext, cat),
                )
            self._conn.commit()

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            cur = self._conn.execute(sql, params)
            rows = cur.fetchall()
            cur.close()
            return rows

    def execute(self, sql: str, params: tuple = ()) -> int:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            last = cur.lastrowid
            cur.close()
            return int(last or 0)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ---------- 设置 ----------
    def get_setting(self, key: str, default: str = "") -> str:
        rows = self.query("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0]["value"] if rows else default

    def set_setting(self, key: str, value: str) -> None:
        self.execute(
            "INSERT INTO settings(key, value, updated_at) VALUES (?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, value, now()),
        )

    def all_settings(self) -> dict[str, str]:
        return {r["key"]: r["value"] for r in self.query("SELECT key, value FROM settings")}

    # ---------- 授权目录 ----------
    def add_root(self, path: str, label: str = "") -> int:
        return self.execute(
            "INSERT OR IGNORE INTO scan_roots(path, label, enabled, created_at) VALUES (?,?,1,?)",
            (str(path), label, now()),
        )

    def list_roots(self, only_enabled: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM scan_roots"
        if only_enabled:
            sql += " WHERE enabled=1"
        sql += " ORDER BY id"
        return [dict(r) for r in self.query(sql)]

    def set_root_enabled(self, root_id: int, enabled: bool) -> None:
        self.execute("UPDATE scan_roots SET enabled=? WHERE id=?", (1 if enabled else 0, root_id))

    def remove_root(self, root_id: int) -> None:
        self.execute("DELETE FROM files WHERE root_id=?", (root_id,))
        self.execute("DELETE FROM scan_roots WHERE id=?", (root_id,))

    def root_paths(self) -> list[str]:
        return [r["path"] for r in self.list_roots(only_enabled=True)]

    # ---------- 文件索引 ----------
    def upsert_file(self, root_id: int, path: str, name: str, ext: str,
                    size: int, mtime: float, category: str, content_hash: str) -> None:
        self.execute(
            "INSERT INTO files(root_id, path, name, ext, size, mtime, category, content_hash, indexed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(path) DO UPDATE SET name=excluded.name, ext=excluded.ext, size=excluded.size, "
            "mtime=excluded.mtime, category=excluded.category, content_hash=excluded.content_hash, "
            "indexed_at=excluded.indexed_at",
            (root_id, path, name, ext, size, mtime, category, content_hash, now()),
        )

    def clear_files(self, root_id: int | None = None) -> None:
        if root_id is None:
            self.execute("DELETE FROM files")
        else:
            self.execute("DELETE FROM files WHERE root_id=?", (root_id,))

    def list_files(self, root_id: int | None = None, limit: int = 2000) -> list[dict[str, Any]]:
        if root_id is None:
            sql = "SELECT * FROM files ORDER BY mtime DESC LIMIT ?"
            return [dict(r) for r in self.query(sql, (limit,))]
        sql = "SELECT * FROM files WHERE root_id=? ORDER BY mtime DESC LIMIT ?"
        return [dict(r) for r in self.query(sql, (root_id, limit))]

    def file_count(self) -> int:
        rows = self.query("SELECT COUNT(*) AS c FROM files")
        return int(rows[0]["c"]) if rows else 0

    def duplicate_groups(self) -> list[dict[str, Any]]:
        rows = self.query(
            "SELECT content_hash, COUNT(*) AS c FROM files "
            "WHERE content_hash<>'' GROUP BY content_hash HAVING c>1 ORDER BY c DESC"
        )
        out = []
        for r in rows:
            files = self.query(
                "SELECT id, path, name, size, mtime FROM files WHERE content_hash=? ORDER BY mtime DESC",
                (r["content_hash"],),
            )
            out.append({"hash": r["content_hash"], "count": r["c"],
                        "files": [dict(f) for f in files]})
        return out

    def stats(self) -> dict[str, Any]:
        total = self.query("SELECT COUNT(*) AS c, COALESCE(SUM(size),0) AS s FROM files")
        by_cat = self.query(
            "SELECT category, COUNT(*) AS c, COALESCE(SUM(size),0) AS s FROM files "
            "GROUP BY category ORDER BY c DESC"
        )
        by_ext = self.query(
            "SELECT ext, COUNT(*) AS c FROM files WHERE ext<>'' "
            "GROUP BY ext ORDER BY c DESC LIMIT 8"
        )
        return {
            "total": int(total[0]["c"]) if total else 0,
            "total_size": int(total[0]["s"]) if total else 0,
            "by_category": [dict(r) for r in by_cat],
            "by_ext": [dict(r) for r in by_ext],
        }

    # ---------- 任务与步骤 ----------
    def create_task(self, instruction: str, status: str = "planning") -> int:
        return self.execute(
            "INSERT INTO tasks(instruction, status, created_at) VALUES (?,?,?)",
            (instruction, status, now()),
        )

    def update_task(self, task_id: int, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        self.execute(f"UPDATE tasks SET {cols} WHERE id=?", (*fields.values(), task_id))

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        rows = self.query("SELECT * FROM tasks WHERE id=?", (task_id,))
        return dict(rows[0]) if rows else None

    def list_tasks(self, limit: int = 50) -> list[dict[str, Any]]:
        return [dict(r) for r in self.query(
            "SELECT * FROM tasks ORDER BY id DESC LIMIT ?", (limit,))]

    def replace_steps(self, task_id: int, steps: list[dict[str, Any]]) -> None:
        self.execute("DELETE FROM task_steps WHERE task_id=?", (task_id,))
        for i, step in enumerate(steps):
            self.execute(
                "INSERT INTO task_steps(task_id, seq, tool, args_json, status) VALUES (?,?,?,?,?)",
                (task_id, i, step["tool"], json.dumps(step.get("args", {}), ensure_ascii=False), "pending"),
            )

    def list_steps(self, task_id: int) -> list[dict[str, Any]]:
        rows = self.query("SELECT * FROM task_steps WHERE task_id=? ORDER BY seq", (task_id,))
        return [dict(r) for r in rows]

    def set_step_status(self, step_id: int, status: str, result: str = "", error: str = "") -> None:
        self.execute(
            "UPDATE task_steps SET status=?, result=?, error=? WHERE id=?",
            (status, result, error, step_id),
        )

    # ---------- 操作日志（撤销依据） ----------
    def log_operation(self, batch_id: str, task_id: int | None, op_type: str,
                      src: str, dst: str, status: str = "done") -> int:
        return self.execute(
            "INSERT INTO operations(batch_id, task_id, op_type, src, dst, status, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (batch_id, task_id, op_type, src, dst, status, now()),
        )

    def list_operations(self, batch_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        if batch_id:
            rows = self.query(
                "SELECT * FROM operations WHERE batch_id=? ORDER BY id DESC", (batch_id,))
        else:
            rows = self.query("SELECT * FROM operations ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def recent_batches(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.query(
            "SELECT batch_id, MIN(created_at) AS created_at, COUNT(*) AS n, "
            "MIN(task_id) AS task_id FROM operations GROUP BY batch_id "
            "ORDER BY created_at DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def mark_operation(self, op_id: int, status: str) -> None:
        self.execute("UPDATE operations SET status=? WHERE id=?", (status, op_id))

    # ---------- 归档规则 ----------
    def rules_map(self) -> dict[str, str]:
        return {r["ext"]: r["category"] for r in self.query(
            "SELECT ext, category FROM archive_rules WHERE enabled=1")}

    def list_rules(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.query("SELECT * FROM archive_rules ORDER BY category, ext")]

    def set_rule(self, ext: str, category: str) -> None:
        self.execute(
            "INSERT INTO archive_rules(ext, category, enabled) VALUES (?,?,1) "
            "ON CONFLICT(ext) DO UPDATE SET category=excluded.category, enabled=1",
            (ext.lower().lstrip("."), category),
        )

    # ---------- 标签 ----------
    def list_tags(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.query("SELECT * FROM tags ORDER BY name")]

    def add_tag(self, name: str, color: str = "#3B82F6") -> int:
        return self.execute(
            "INSERT OR IGNORE INTO tags(name, color) VALUES (?,?)", (name, color))

    def tag_file(self, file_path: str, tag_id: int) -> None:
        self.execute(
            "INSERT OR IGNORE INTO file_tags(file_path, tag_id) VALUES (?,?)",
            (file_path, tag_id))

    def untag_file(self, file_path: str, tag_id: int) -> None:
        self.execute(
            "DELETE FROM file_tags WHERE file_path=? AND tag_id=?", (file_path, tag_id))

    def file_tags(self, file_path: str) -> list[dict[str, Any]]:
        rows = self.query(
            "SELECT t.* FROM tags t JOIN file_tags ft ON t.id=ft.tag_id WHERE ft.file_path=?",
            (file_path,))
        return [dict(r) for r in rows]

    def files_by_tag(self, tag_id: int) -> list[str]:
        rows = self.query("SELECT file_path FROM file_tags WHERE tag_id=?", (tag_id,))
        return [r["file_path"] for r in rows]

    def seed_default_tags(self) -> None:
        """首次启动时创建几个默认标签。"""
        for name, color in [("重要", "#EF4444"), ("进行中", "#F59E0B"),
                            ("已完成", "#10B981"), ("待整理", "#3B82F6")]:
            self.add_tag(name, color)
