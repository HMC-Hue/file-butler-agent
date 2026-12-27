"""AI 整理页：一句话下指令 → 模型规划 → 人工确认 → 执行 → 结果。"""
from __future__ import annotations

import threading
import tkinter as tk
import os
import sys
from tkinter import messagebox
from pathlib import Path

from .theme import C, F, S, SIZE_BODY, SIZE_H1, SIZE_H2, SIZE_SMALL, SIZE_TINY
from .widgets import Badge, Button, Card, EmptyState, SectionTitle
from ..agent import Plan, Planner, rule_based_plan
from ..ai_client import AIError
from ..executor import Executor
from ..output import output_description, output_dir

EXAMPLES = [
    ("课件按课程归档", "把课件按课程归档，重复的只留最新版"),
    ("按类型分类", "把下载文件夹里的文件按类型分好"),
    ("清理临时文件", "清理没有用的临时文件"),
]

TOOL_LABEL = {
    "create_folder": "建立文件夹",
    "move_file": "移动文件",
    "rename_file": "重命名",
    "trash_file": "移入回收站",
}


class AgentPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C.bg)
        self.app = app
        self.db = app.db
        self.plan: Plan | None = None
        self.task_id: int | None = None
        self._checks: list[tk.BooleanVar] = []
        self._build()

    def on_show(self) -> None:
        self._update_hint()

    # ---------- 构建 ----------
    def _build(self) -> None:
        wrap = tk.Frame(self, bg=C.bg)
        wrap.pack(fill="both", expand=True, padx=S.xl, pady=S.xl)

        head = tk.Frame(wrap, bg=C.bg)
        head.pack(fill="x")
        SectionTitle(head, "AI 整理", "说一句话，AI 先勘察再给方案，你点确认才动文件。").pack(side="left")
        self.model_badge_box = tk.Frame(head, bg=C.bg)
        self.model_badge_box.pack(side="right", pady=8)

        # 指令卡
        cmd_card = Card(wrap)
        cmd_card.pack(fill="x", pady=(S.lg, 0))
        tk.Label(cmd_card.inner, text="你想怎么整理？", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(anchor="w")

        box = tk.Frame(cmd_card.inner, bg=C.border, highlightthickness=1,
                       highlightbackground=C.border)
        box.pack(fill="x", pady=(S.sm, 0))
        self.entry = tk.Text(box, height=3, bd=0, bg=C.surface, fg=C.text,
                             font=(F.name(), SIZE_BODY), wrap="word",
                             insertbackground=C.primary, padx=12, pady=10)
        self.entry.pack(fill="x")
        self.entry.insert("1.0", EXAMPLES[0][1])
        self.entry.bind("<FocusIn>", lambda e: box.configure(highlightbackground=C.primary))
        self.entry.bind("<FocusOut>", lambda e: box.configure(highlightbackground=C.border))

        chips = tk.Frame(cmd_card.inner, bg=C.surface)
        chips.pack(fill="x", pady=(S.sm, 0))
        tk.Label(chips, text="试试：", bg=C.surface, fg=C.text_muted,
                 font=(F.name(), SIZE_TINY)).pack(side="left", padx=(0, 4))
        for label, full in EXAMPLES:
            Button(chips, label, lambda e=full: self._use_example(e),
                   kind="ghost", height=26, font_size=SIZE_TINY).pack(side="left", padx=4)

        actions = tk.Frame(cmd_card.inner, bg=C.surface)
        actions.pack(fill="x", pady=(S.md, 0))
        self.plan_btn = Button(actions, "让 AI 规划", self._start_plan, kind="primary")
        self.plan_btn.pack(side="left")
        self.rule_btn = Button(actions, "离线规则整理", self._start_rule_plan, kind="ghost")
        self.rule_btn.pack(side="left", padx=S.md)
        self.hint = tk.Label(actions, text="", bg=C.surface, fg=C.text_muted,
                             font=(F.name(), SIZE_SMALL))
        self.hint.pack(side="left", padx=S.md)
        self.output_label = tk.Label(cmd_card.inner, text="", bg=C.surface, fg=C.text_muted,
                                     font=(F.name(), SIZE_SMALL))
        self.output_label.pack(anchor="w", pady=(S.xs, 0))

        # 计划区
        self.plan_card = Card(wrap)
        self.plan_card.pack(fill="both", expand=True, pady=(S.md, 0))
        self.plan_body = self.plan_card.inner
        self._show_empty()

    def _update_hint(self) -> None:
        for child in self.model_badge_box.winfo_children():
            child.destroy()
        if self.app.ai.configured:
            Badge(self.model_badge_box, f"模型：{self.db.get_setting('model')}",
                  "info").pack()
        else:
            Badge(self.model_badge_box, "未配置 API Key", "warning").pack()
        self.output_label.configure(text=f"整理结果位置：{output_description(self.db)}")

    def _use_example(self, text: str) -> None:
        self.entry.delete("1.0", "end")
        self.entry.insert("1.0", text)

    def _show_empty(self) -> None:
        for c in self.plan_body.winfo_children():
            c.destroy()
        EmptyState(self.plan_body,
                   "还没有整理方案",
                   "输入一句话后点「让 AI 规划」，方案会先给你确认。",
                   glyph="✦").pack(fill="both", expand=True)

    # ---------- 规划 ----------
    def _start_plan(self) -> None:
        instruction = self.entry.get("1.0", "end").strip()
        if not instruction:
            self.app.toast_msg("先写一句你想怎么整理。", "warning")
            return
        if not self.app.ai.configured:
            self.app.toast_msg("还没配置 API Key，先去「设置」填写。", "warning")
            self.app.show("settings")
            return
        if not self.db.root_paths():
            self.app.toast_msg("还没有添加可整理的文件夹。", "warning")
            self.app.show("settings")
            return
        self._set_busy(True, "AI 正在勘察文件…")
        self._render_loading("正在读取文件情况并思考方案…")
        threading.Thread(target=self._plan_worker, args=(instruction,), daemon=True).start()

    def _plan_worker(self, instruction: str) -> None:
        try:
            planner = Planner(self.db, self.app.ai,
                              on_progress=lambda t: self.after(0, lambda x=t: self._set_busy(True, x)))
            plan = planner.plan(instruction)
            task_id = self.db.create_task(instruction, "pending")
            self.db.update_task(task_id, plan_json=str(len(plan.steps)))
            self.db.replace_steps(task_id, [s.to_dict() for s in plan.steps])
            self.after(0, lambda: self._on_plan_ready(plan, task_id))
        except AIError as exc:
            msg = str(exc)
            self.after(0, lambda: self._on_plan_error(msg))
        except Exception as exc:  # noqa: BLE001
            msg = f"{type(exc).__name__}: {exc}"
            self.after(0, lambda: self._on_plan_error(msg))

    def _start_rule_plan(self) -> None:
        instruction = self.entry.get("1.0", "end").strip() or "按类型归档"
        if not self.db.root_paths():
            self.app.toast_msg("还没有添加可整理的文件夹。", "warning")
            self.app.show("settings")
            return
        plan = rule_based_plan(self.db, instruction)
        task_id = self.db.create_task(instruction + "（规则模式）", "pending")
        self.db.replace_steps(task_id, [s.to_dict() for s in plan.steps])
        self._on_plan_ready(plan, task_id)

    def _on_plan_error(self, message: str) -> None:
        self._set_busy(False, "")
        for c in self.plan_body.winfo_children():
            c.destroy()
        EmptyState(self.plan_body,
                   "没能生成方案",
                   message,
                   glyph="!",
                   action="重试",
                   command=self._start_plan).pack(fill="both", expand=True)
        self.app.toast_msg(message, "danger")

    def _render_loading(self, text: str) -> None:
        for c in self.plan_body.winfo_children():
            c.destroy()
        box = tk.Frame(self.plan_body, bg=C.surface)
        box.pack(expand=True)
        tk.Label(box, text="◌", bg=C.surface, fg=C.primary,
                 font=(F.name(), -26)).pack()
        tk.Label(box, text=text, bg=C.surface, fg=C.text_soft,
                 font=(F.name(), SIZE_SMALL)).pack(pady=(6, 0))

    def _on_plan_ready(self, plan: Plan, task_id: int) -> None:
        self._set_busy(False, "")
        self.plan = plan
        self.task_id = task_id
        self._render_plan()

    # ---------- 计划渲染 ----------
    def _render_plan(self) -> None:
        plan = self.plan
        for c in self.plan_body.winfo_children():
            c.destroy()
        self._checks.clear()
        if plan is None:
            return

        top = tk.Frame(self.plan_body, bg=C.surface)
        top.pack(fill="x")
        tk.Label(top, text="整理方案", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(side="left")
        Badge(top, f"{len(plan.steps)} 步", "info").pack(side="left", padx=S.sm)
        Button(top, "重新规划", self._start_plan, kind="ghost",
               height=36, font_size=SIZE_SMALL).pack(side="right")

        tk.Label(self.plan_body, text=plan.reasoning, bg=C.surface, fg=C.text_soft,
                 font=(F.name(), SIZE_BODY), wraplength=900,
                 justify="left").pack(anchor="w", pady=(S.xs, S.sm))

        if plan.empty:
            EmptyState(self.plan_body, "这份方案没有需要改动的步骤",
                       "文件可能已经整理好了，或者指令还需要更具体。",
                       glyph="✓").pack(fill="both", expand=True)
            return

        list_wrap = tk.Frame(self.plan_body, bg=C.surface)
        list_wrap.pack(fill="both", expand=True)
        canvas = tk.Canvas(list_wrap, bg=C.surface, highlightthickness=0, bd=0)
        bar = tk.Scrollbar(list_wrap, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=C.surface)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw", width=740)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")

        for i, step in enumerate(plan.steps[:200]):
            self._step_row(inner, i, step)

        footer = tk.Frame(self.plan_body, bg=C.surface)
        footer.pack(fill="x", pady=(S.md, 0))
        self.exec_btn = Button(footer, f"执行这 {len(plan.steps)} 步", self._execute,
                               kind="primary")
        self.exec_btn.pack(side="left")
        Button(footer, "取消", self._cancel_plan, kind="ghost").pack(side="left", padx=S.sm)
        tk.Label(footer, text="只会处理勾选的步骤；删除的操作会进入回收站。",
                 bg=C.surface, fg=C.text_muted,
                 font=(F.name(), SIZE_TINY)).pack(side="left", padx=S.md)

    def _step_row(self, master, index: int, step) -> None:
        var = tk.BooleanVar(value=True)
        self._checks.append(var)
        row = tk.Frame(master, bg=C.surface_alt)
        row.pack(fill="x", pady=4)
        cb = tk.Checkbutton(row, variable=var, bg=C.surface_alt,
                            activebackground=C.surface_alt, selectcolor=C.surface,
                            bd=0, highlightthickness=0)
        cb.pack(side="left", padx=(10, 6), pady=10)
        tk.Label(row, text=f"{index + 1:02d}", bg=C.surface_alt, fg=C.text_muted,
                 font=(F.name(), SIZE_SMALL), width=3).pack(side="left")
        tk.Label(row, text=TOOL_LABEL.get(step.tool, step.tool), bg=C.surface_alt,
                 fg=C.primary, font=(F.name(), SIZE_SMALL),
                 width=10, anchor="w").pack(side="left")
        detail = self._step_detail(step)
        tk.Label(row, text=detail, bg=C.surface_alt, fg=C.text,
                 font=(F.name(), SIZE_BODY), anchor="w",
                 wraplength=680, justify="left").pack(side="left", fill="x", expand=True)

    def _rel(self, path: str) -> str:
        """把绝对路径显示成相对授权目录的短路径，避免一行里塞满盘符。"""
        if not path:
            return ""
        for root in self.db.root_paths():
            try:
                return str(Path(path).relative_to(root))
            except ValueError:
                continue
        return path

    def _step_detail(self, step) -> str:
        a = step.args
        if step.tool == "create_folder":
            return self._rel(a.get("path", ""))
        if step.tool == "move_file":
            return f"{self._rel(a.get('src', ''))}  →  {self._rel(a.get('dst_dir', ''))}"
        if step.tool == "rename_file":
            return f"{self._rel(a.get('src', ''))}  →  {a.get('new_name', '')}"
        if step.tool == "trash_file":
            return f"{self._rel(a.get('path', ''))}（移入回收站）"
        return str(a)

    def _cancel_plan(self) -> None:
        if self.task_id:
            self.db.update_task(self.task_id, status="cancelled")
        self.plan = None
        self.task_id = None
        self._show_empty()
        self.app.toast_msg("已取消这份方案", "neutral")

    # ---------- 执行 ----------
    def _execute(self) -> None:
        if not self.plan:
            return
        selected = [s for s, v in zip(self.plan.steps, self._checks) if v.get()]
        if not selected:
            self.app.toast_msg("没有勾选任何步骤。", "warning")
            return
        if not messagebox.askyesno("确认执行",
                                   f"将执行 {len(selected)} 个文件操作。\n"
                                   "删除的操作会移入应用回收站，之后可以撤销。\n\n继续吗？"):
            return
        self._set_busy(True, f"正在执行 {len(selected)} 步…")
        self._render_loading(f"正在执行 {len(selected)} 步…")
        plan = Plan(reasoning=self.plan.reasoning, steps=selected)
        threading.Thread(target=self._exec_worker, args=(plan,), daemon=True).start()

    def _exec_worker(self, plan: Plan) -> None:
        try:
            ex = Executor(self.db)
            report = ex.run(plan, self.task_id)
            if self.task_id:
                self.db.update_task(self.task_id, status="done" if report.fail_count == 0 else "failed",
                                    summary=report.summary_text())
            self.after(0, lambda: self._on_exec_done(report))
        except Exception as exc:  # noqa: BLE001
            msg = f"{type(exc).__name__}: {exc}"
            self.after(0, lambda: self._on_plan_error(msg))

    def _on_exec_done(self, report) -> None:
        self._set_busy(False, "")
        for c in self.plan_body.winfo_children():
            c.destroy()
        tone = "success" if report.fail_count == 0 else "warning"
        head = tk.Frame(self.plan_body, bg=C.surface)
        head.pack(fill="x")
        tk.Label(head, text="整理完成", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(side="left")
        Badge(head, report.summary_text(), tone).pack(side="left", padx=S.sm)

        tk.Label(self.plan_body,
                 text=f"批次号 {report.batch_id}　可到「操作历史」里一键撤销。",
                 bg=C.surface, fg=C.text_muted,
                 font=(F.name(), SIZE_TINY)).pack(anchor="w", pady=(4, S.sm))

        box = tk.Frame(self.plan_body, bg=C.surface)
        box.pack(fill="both", expand=True)
        canvas = tk.Canvas(box, bg=C.surface, highlightthickness=0, bd=0)
        bar = tk.Scrollbar(box, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=C.surface)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw", width=740)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")

        for r in report.results:
            row = tk.Frame(inner, bg=C.surface_alt)
            row.pack(fill="x", pady=4)
            tk.Label(row, text="✓" if r.ok else "✕", bg=C.surface_alt,
                     fg=C.success if r.ok else C.danger,
                     font=(F.name(), SIZE_BODY)).pack(side="left", padx=(12, 10), pady=6)
            tk.Label(row, text=r.message, bg=C.surface_alt, fg=C.text,
                     font=(F.name(), SIZE_BODY), width=16, anchor="w").pack(side="left")
            tk.Label(row, text=self._rel(r.detail)[:80], bg=C.surface_alt, fg=C.text_muted,
                     font=(F.name(), SIZE_SMALL)).pack(side="left", padx=S.sm)

        footer = tk.Frame(self.plan_body, bg=C.surface)
        footer.pack(fill="x", pady=(S.md, 0))
        Button(footer, "再整理一次", self._show_empty, kind="ghost").pack(side="left")
        Button(footer, "去撤销", lambda: self.app.show("history"),
               kind="subtle").pack(side="left", padx=S.sm)
        Button(footer, "重新扫描索引", self._rescan_after, kind="ghost").pack(side="left")
        Button(footer, "打开结果目录", self._open_output, kind="primary").pack(side="left", padx=S.sm)

    def _open_output(self) -> None:
        target = output_dir(self.db, create=True)
        if target is None:
            self.app.toast_msg("还没有设置输出目录", "warning")
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(target))  # noqa: S606
            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(target)])  # noqa: S603,S607
        except Exception as exc:  # noqa: BLE001
            self.app.toast_msg(f"结果目录：{target}（{exc}）", "neutral")

    def _rescan_after(self) -> None:
        from .. import scanner
        try:
            result = scanner.rescan(self.db)
            self.app.toast_msg(f"索引已更新，共 {result['files']} 个文件", "success")
        except Exception as exc:  # noqa: BLE001
            self.app.toast_msg(f"扫描失败：{exc}", "danger")

    def _set_busy(self, busy: bool, text: str) -> None:
        state = "disabled" if busy else "normal"
        self.plan_btn.set_enabled(not busy)
        if text:
            self.hint.configure(text=text, fg=C.primary if busy else C.text_muted)
        self.configure(cursor="watch" if busy else "")
