"""操作历史页：每次整理都可追溯，并且能一键撤销。"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from pathlib import Path

from .theme import C, F, S, SIZE_BODY, SIZE_H2, SIZE_SMALL, SIZE_TINY
from .widgets import Badge, Button, Card, EmptyState, SectionTitle
from ..executor import Executor

OP_LABEL = {
    "create_folder": "建立文件夹",
    "move_file": "移动文件",
    "rename_file": "重命名",
    "trash_file": "移入回收站",
}


class HistoryPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C.bg)
        self.app = app
        self.db = app.db
        self.executor = Executor(self.db)
        self._selected: str | None = None
        self._build()

    def on_show(self) -> None:
        self._load_batches()

    def _build(self) -> None:
        wrap = tk.Frame(self, bg=C.bg)
        wrap.pack(fill="both", expand=True, padx=S.xl, pady=S.xl)

        head = tk.Frame(wrap, bg=C.bg)
        head.pack(fill="x")
        SectionTitle(head, "操作历史", "每次整理都留了记录，随时可以撤销。").pack(side="left")
        Button(head, "刷新", self._load_batches, kind="ghost").pack(side="right", pady=6)

        body = tk.Frame(wrap, bg=C.bg)
        body.pack(fill="both", expand=True, pady=(S.lg, 0))
        body.grid_columnconfigure(0, weight=2, uniform="x")
        body.grid_columnconfigure(1, weight=3, uniform="x")
        body.grid_rowconfigure(0, weight=1)

        left = Card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, S.md))
        tk.Label(left.inner, text="整理批次", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(anchor="w")
        tk.Label(left.inner, text="同一句话产生的操作算一批。", bg=C.surface,
                 fg=C.text_muted, font=(F.name(), SIZE_SMALL)).pack(anchor="w", pady=(2, S.sm))
        self.list_box = tk.Frame(left.inner, bg=C.surface)
        self.list_box.pack(fill="both", expand=True)

        right = Card(body)
        right.grid(row=0, column=1, sticky="nsew")
        self.detail_head = tk.Frame(right.inner, bg=C.surface)
        self.detail_head.pack(fill="x")
        self.detail_box = tk.Frame(right.inner, bg=C.surface)
        self.detail_box.pack(fill="both", expand=True, pady=(S.sm, 0))
        self._show_detail_empty()

    # ---------- 批次列表 ----------
    def _load_batches(self) -> None:
        for c in self.list_box.winfo_children():
            c.destroy()
        batches = self.db.recent_batches(limit=30)
        if not batches:
            EmptyState(self.list_box, "还没有整理记录",
                       "去「AI 整理」做第一次整理吧。",
                       glyph="⟲",
                       action="开始整理",
                       command=lambda: self.app.show("agent")).pack(fill="both", expand=True)
            return
        for b in batches:
            self._batch_row(b)

    def _batch_row(self, batch: dict) -> None:
        active = batch["batch_id"] == self._selected
        bg = C.primary_soft if active else C.surface_alt
        row = tk.Frame(self.list_box, bg=bg, cursor="hand2")
        row.pack(fill="x", pady=2)
        left = tk.Frame(row, bg=bg)
        left.pack(side="left", fill="x", expand=True, padx=10, pady=7)
        tk.Label(left, text=batch["created_at"], bg=bg, fg=C.text,
                 font=(F.name(), SIZE_SMALL)).pack(anchor="w")
        tk.Label(left, text=f"{batch['n']} 个操作", bg=bg, fg=C.text_muted,
                 font=(F.name(), SIZE_TINY)).pack(anchor="w")
        for w in (row, left):
            w.bind("<Button-1>", lambda e, bid=batch["batch_id"]: self._select(bid))
        for child in left.winfo_children():
            child.bind("<Button-1>", lambda e, bid=batch["batch_id"]: self._select(bid))

    def _select(self, batch_id: str) -> None:
        self._selected = batch_id
        self._load_batches()
        self._render_detail()

    # ---------- 明细 ----------
    def _show_detail_empty(self) -> None:
        for c in self.detail_box.winfo_children():
            c.destroy()
        EmptyState(self.detail_box, "选择左侧任意一批",
                   "这里会列出每一步具体做了什么。", glyph="▤").pack(fill="both", expand=True)

    def _render_detail(self) -> None:
        for c in self.detail_head.winfo_children():
            c.destroy()
        for c in self.detail_box.winfo_children():
            c.destroy()
        if not self._selected:
            self._show_detail_empty()
            return
        ops = self.db.list_operations(batch_id=self._selected)
        done = [o for o in ops if o["status"] == "done"]
        undone = [o for o in ops if o["status"] == "undone"]

        tk.Label(self.detail_head, text=f"批次 {self._selected}", bg=C.surface,
                 fg=C.text, font=(F.name(), SIZE_H2, "bold")).pack(side="left")
        Badge(self.detail_head, f"{len(done)} 待撤销 / {len(undone)} 已撤销",
              "success" if undone else "info").pack(side="left", padx=S.sm)
        if done:
            Button(self.detail_head, "撤销这一批", self._undo,
                   kind="ghost", height=28).pack(side="right")

        canvas = tk.Canvas(self.detail_box, bg=C.surface, highlightthickness=0, bd=0)
        bar = tk.Scrollbar(self.detail_box, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=C.surface)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw", width=560)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")

        for op in ops:
            row = tk.Frame(inner, bg=C.surface_alt)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=OP_LABEL.get(op["op_type"], op["op_type"]),
                     bg=C.surface_alt, fg=C.primary,
                     font=(F.name(), SIZE_TINY), width=10,
                     anchor="w").pack(side="left", padx=(8, 0), pady=6)
            text = self._rel(op["src"]) or self._rel(op["dst"])
            if op["src"] and op["dst"]:
                text = f"{self._rel(op['src'])} → {self._rel(op['dst'])}"
            tk.Label(row, text=text, bg=C.surface_alt, fg=C.text,
                     font=(F.name(), SIZE_TINY), anchor="w",
                     wraplength=420, justify="left").pack(side="left", fill="x", expand=True)
            if op["status"] == "undone":
                Badge(row, "已撤销", "neutral").pack(side="right", padx=S.sm)

    def _rel(self, path: str) -> str:
        """把绝对路径转成相对授权目录的短路径。"""
        if not path:
            return ""
        for root in self.db.root_paths():
            try:
                return str(Path(path).relative_to(root))
            except ValueError:
                continue
        return path

    def _undo(self) -> None:
        if not self._selected:
            return
        if not messagebox.askyesno("确认撤销",
                                   "会把这一批操作按相反顺序还原，"
                                   "移动过的文件回到原位置。继续吗？"):
            return
        report = self.executor.undo_batch(self._selected)
        self.app.toast_msg(
            f"撤销完成：成功 {report.ok_count} 步，失败 {report.fail_count} 步",
            "success" if report.fail_count == 0 else "warning")
        self._render_detail()
        self._load_batches()
