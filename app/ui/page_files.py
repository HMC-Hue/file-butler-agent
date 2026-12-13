"""文件索引页：查看、搜索已索引的文件。"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

from .theme import C, F, S, SIZE_BODY, SIZE_H1, SIZE_SMALL, SIZE_TINY
from .widgets import Button, EmptyState, Input, SectionTitle
from .. import scanner


class FilesPage(tk.Frame):
    COLUMNS = ("name", "category", "size", "modified", "path")

    def __init__(self, master, app):
        super().__init__(master, bg=C.bg)
        self.app = app
        self.db = app.db
        self._rows: list[dict] = []
        self._build()

    def on_show(self) -> None:
        self._load()

    def _build(self) -> None:
        wrap = tk.Frame(self, bg=C.bg)
        wrap.pack(fill="both", expand=True, padx=S.xl, pady=S.xl)

        head = tk.Frame(wrap, bg=C.bg)
        head.pack(fill="x")
        SectionTitle(head, "文件索引", "已扫描的文件都在这里，可搜索、可定位。").pack(side="left")
        Button(head, "重新扫描", self._rescan, kind="ghost").pack(side="right", pady=6)

        bar = tk.Frame(wrap, bg=C.bg)
        bar.pack(fill="x", pady=(S.lg, S.sm))
        self.search = Input(bar, "搜索文件名或路径", width=320)
        self.search.pack(side="left")
        self.search.entry.bind("<KeyRelease>", lambda e: self._filter())
        self.count_label = tk.Label(bar, text="", bg=C.bg, fg=C.text_muted,
                                    font=(F.name(), SIZE_SMALL))
        self.count_label.pack(side="left", padx=S.md)

        table_wrap = tk.Frame(wrap, bg=C.surface, highlightbackground=C.border,
                              highlightthickness=1)
        table_wrap.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(table_wrap, columns=self.COLUMNS, show="headings",
                                 selectmode="browse")
        titles = {"name": "文件名", "category": "分类", "size": "大小",
                  "modified": "修改时间", "path": "所在目录"}
        widths = {"name": 240, "category": 80, "size": 90, "modified": 110, "path": 380}
        for col in self.COLUMNS:
            self.tree.heading(col, text=titles[col])
            self.tree.column(col, width=widths[col],
                             anchor="w" if col in ("name", "path") else "center")
        bar2 = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar2.set)
        self.tree.pack(side="left", fill="both", expand=True)
        bar2.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self._open_location)

        self.empty = EmptyState(table_wrap, "还没有文件数据",
                                "先在「设置」里添加文件夹，再回这里扫描。",
                                glyph="▤")

    def _load(self) -> None:
        self._rows = self.db.list_files(limit=2000)
        self._roots = self.db.root_paths()
        self._filter()

    def _rel_dir(self, path: str) -> str:
        """显示相对授权目录的短路径，例如「下载」「资料\\课件」。"""
        folder = os.path.dirname(path)
        for root in getattr(self, "_roots", []):
            try:
                rel = os.path.relpath(folder, root)
            except ValueError:
                continue
            return "（根目录）" if rel == "." else rel
        return folder

    def _filter(self) -> None:
        keyword = self.search.get().strip().lower()
        rows = self._rows
        if keyword:
            rows = [r for r in rows
                    if keyword in r["name"].lower() or keyword in r["path"].lower()
                    or keyword in (r["category"] or "").lower()]
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            self.tree.insert("", "end", values=(
                r["name"], r["category"], scanner.human_size(r["size"]),
                scanner.time.strftime("%Y-%m-%d %H:%M", scanner.time.localtime(r["mtime"])),
                self._rel_dir(r["path"]),
            ))
        total = len(rows)
        self.count_label.configure(
            text=f"共 {total} 个文件" if not keyword else f"匹配 {total} 个，共 {len(self._rows)} 个")
        if not rows:
            self.tree.pack_forget()
            self.empty.pack(fill="both", expand=True)
            hint = "没有找到相关内容，换个关键词试试。" if keyword else \
                "先在「设置」里添加文件夹，再回这里扫描。"
            self.empty.destroy()
            self.empty = EmptyState(self.tree.master, "没有可显示的文件", hint, glyph="▤")
            self.empty.pack(fill="both", expand=True)
        else:
            self.empty.pack_forget()
            self.tree.pack(side="left", fill="both", expand=True)

    def _open_location(self, _event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        folder = values[4]
        try:
            if sys.platform == "win32":
                os.startfile(folder)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", folder])  # noqa: S603,S607
        except Exception as exc:  # noqa: BLE001
            self.app.toast_msg(f"打不开这个目录：{exc}", "danger")

    def _rescan(self) -> None:
        if not self.db.list_roots(only_enabled=True):
            self.app.toast_msg("还没有添加文件夹。", "warning")
            self.app.show("settings")
            return
        self.app.toast_msg("正在扫描…", "neutral")

        def work():
            try:
                result = scanner.rescan(self.db)
                self.app.root.after(0, lambda: (
                    self.app.toast_msg(f"扫描完成，共 {result['files']} 个文件", "success"),
                    self._load()))
            except Exception as exc:  # noqa: BLE001
                self.app.root.after(0, lambda: self.app.toast_msg(
                    f"扫描失败：{exc}", "danger"))

        threading.Thread(target=work, daemon=True).start()
