"""概览页：一屏看清文件规模、分布与最近整理情况。"""
from __future__ import annotations

import threading
import tkinter as tk

from .theme import C, F, S, SIZE_BODY, SIZE_H1, SIZE_H2, SIZE_SMALL, SIZE_TINY
from .widgets import (BarChart, Button, Card, DonutChart, EmptyState,
                      SectionTitle, StatCard)
from .. import scanner


class OverviewPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C.bg)
        self.app = app
        self.db = app.db
        self._built = False

    def on_show(self) -> None:
        self._render()

    def _render(self) -> None:
        for child in self.winfo_children():
            child.destroy()

        wrap = tk.Frame(self, bg=C.bg)
        wrap.pack(fill="both", expand=True, padx=S.xl, pady=S.xl)

        head = tk.Frame(wrap, bg=C.bg)
        head.pack(fill="x")
        SectionTitle(head, "概览", "你的文件都在这儿，一眼看清规模与分布。").pack(side="left")
        Button(head, "重新扫描", self._rescan, kind="ghost").pack(side="right", pady=6)

        stats = self.db.stats()
        roots = self.db.list_roots()
        tasks = self.db.list_tasks(limit=5)
        dups = self.db.duplicate_groups()

        cards = tk.Frame(wrap, bg=C.bg)
        cards.pack(fill="x", pady=(S.lg, 0))
        items = [
            ("文件总数", f"{stats['total']:,}", f"来自 {len(roots)} 个目录", "info"),
            ("占用空间", scanner.human_size(stats["total_size"]), "已索引范围", "success"),
            ("重复文件组", f"{len(dups)}", "内容完全相同", "warning" if dups else "info"),
            ("整理任务", f"{len(tasks)}", "最近 5 条记录", "info"),
        ]
        for i, (label, value, hint, tone) in enumerate(items):
            c = StatCard(cards, label, value, hint, tone)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else S.md, 0))
            cards.grid_columnconfigure(i, weight=1)

        body = tk.Frame(wrap, bg=C.bg)
        body.pack(fill="both", expand=True, pady=(S.lg, 0))
        body.grid_columnconfigure(0, weight=3, uniform="x")
        body.grid_columnconfigure(1, weight=2, uniform="x")
        body.grid_rowconfigure(0, weight=1)

        # 左：分类分布
        left = Card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, S.md))
        tk.Label(left.inner, text="文件类型分布", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(anchor="w")
        tk.Label(left.inner, text="按文件分类统计，帮助你判断整理重点。",
                 bg=C.surface, fg=C.text_muted,
                 font=(F.name(), SIZE_SMALL)).pack(anchor="w", pady=(2, S.md))

        cats = [(c["category"], c["c"]) for c in stats["by_category"]]
        if not cats:
            EmptyState(left.inner,
                       "还没有文件数据",
                       "三步开始你的第一次整理",
                       glyph="▤",
                       steps=["去「设置」添加一个要整理的文件夹",
                              "回到这里点「重新扫描」",
                              "到「AI 整理」用一句话开始整理"]).pack(fill="both", expand=True, pady=S.lg)
        else:
            row = tk.Frame(left.inner, bg=C.surface)
            row.pack(fill="both", expand=True)
            donut = DonutChart(row, size=150)
            donut.pack(side="left", padx=(0, S.lg))
            donut.set_data(cats)
            legend_box = tk.Frame(row, bg=C.surface)
            legend_box.pack(side="left", fill="both", expand=True)
            donut.legend(legend_box).pack(fill="x")

            if stats["by_ext"]:
                tk.Label(left.inner, text="最常见的扩展名", bg=C.surface, fg=C.text_soft,
                         font=(F.name(), SIZE_SMALL, "bold")).pack(anchor="w", pady=(S.md, 4))
                chart = BarChart(left.inner, height=120)
                chart.pack(fill="x")
                self.after(60, lambda: chart.set_data(
                    [(f".{e['ext']}", e["c"]) for e in stats["by_ext"]]))

        # 右：最近任务
        right = Card(body)
        right.grid(row=0, column=1, sticky="nsew")
        tk.Label(right.inner, text="最近整理", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(anchor="w")
        tk.Label(right.inner, text="每条指令与执行结果都会留痕。", bg=C.surface,
                 fg=C.text_muted, font=(F.name(), SIZE_SMALL)).pack(anchor="w", pady=(2, S.md))

        if not tasks:
            EmptyState(right.inner, "还没有整理记录",
                       "去「AI 整理」用一句话开始第一次整理。",
                       glyph="✦",
                       action="开始整理",
                       command=lambda: self.app.show("agent")).pack(fill="both", expand=True)
        else:
            for t in tasks[:4]:
                self._task_row(right.inner, t)
            Button(right.inner, "查看全部记录", lambda: self.app.show("history"),
                   kind="ghost").pack(anchor="w", pady=(S.md, 0))

    def _task_row(self, master, task: dict) -> None:
        row = tk.Frame(master, bg=C.surface)
        row.pack(fill="x", pady=5)
        status_map = {
            "done": ("已完成", "success"), "failed": ("失败", "danger"),
            "executing": ("执行中", "warning"), "pending": ("待确认", "info"),
            "planning": ("规划中", "info"), "cancelled": ("已取消", "neutral"),
        }
        text, tone = status_map.get(task["status"], ("—", "neutral"))
        from .widgets import Badge
        Badge(row, text, tone).pack(side="right")
        instr = task["instruction"] or ""
        tk.Label(row, text=instr[:22] + ("…" if len(instr) > 22 else ""),
                 bg=C.surface, fg=C.text, font=(F.name(), SIZE_SMALL),
                 anchor="w").pack(side="left")
        tk.Label(master, text=task["created_at"], bg=C.surface, fg=C.text_muted,
                 font=(F.name(), SIZE_TINY)).pack(anchor="w", padx=(0, 0))

    # ---------- 扫描 ----------
    def _rescan(self) -> None:
        roots = self.db.list_roots(only_enabled=True)
        if not roots:
            self.app.toast_msg("还没有添加文件夹，先去「设置」里添加。", "warning")
            self.app.show("settings")
            return
        self.app.toast_msg("正在扫描文件…", "neutral")

        def work():
            try:
                result = scanner.rescan(self.db)
                self.db.set_setting("last_scan", result["scanned_at"])
                self.app.root.after(0, lambda: (
                    self.app.toast_msg(f"扫描完成，共 {result['files']} 个文件", "success"),
                    self._render()))
            except Exception as exc:  # noqa: BLE001
                self.app.root.after(0, lambda: self.app.toast_msg(
                    f"扫描失败：{exc}", "danger"))

        threading.Thread(target=work, daemon=True).start()
