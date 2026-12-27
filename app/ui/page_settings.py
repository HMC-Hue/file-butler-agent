"""设置页：API 配置、授权目录、回收站与数据位置。"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog

from .theme import C, F, S, SIZE_BODY, SIZE_H1, SIZE_H2, SIZE_SMALL, SIZE_TINY
from .widgets import Button, Card, EmptyState, Input, SectionTitle
from .. import paths, security
from ..ai_client import AIError
from ..output import output_dir


class SettingsPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C.bg)
        self.app = app
        self.db = app.db
        self._build()

    def on_show(self) -> None:
        self._reload()

    def _build(self) -> None:
        canvas = tk.Canvas(self, bg=C.bg, highlightthickness=0, bd=0)
        scroll = tk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.body = tk.Frame(canvas, bg=C.bg)
        self.body.bind("<Configure>",
                       lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win = canvas.create_window((0, 0), window=self.body, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self._canvas = canvas
        self._bind_wheel(canvas)

        wrap = tk.Frame(self.body, bg=C.bg)
        wrap.pack(fill="both", expand=True, padx=S.xl, pady=S.xl)
        SectionTitle(wrap, "设置", "配置 AI 服务与可整理的文件夹。").pack(anchor="w")

        # --- AI 配置 ---
        ai_card = Card(wrap)
        ai_card.pack(fill="x", pady=(S.lg, 0))
        tk.Label(ai_card.inner, text="AI 服务", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(anchor="w")
        tk.Label(ai_card.inner,
                 text="使用 DeepSeek 的对话模型来理解指令、生成整理计划。Key 只保存在本机数据库里。",
                 bg=C.surface, fg=C.text_muted,
                 font=(F.name(), SIZE_SMALL)).pack(anchor="w", pady=(2, S.md))

        tk.Label(ai_card.inner, text="API Key", bg=C.surface, fg=C.text_soft,
                 font=(F.name(), SIZE_TINY)).pack(anchor="w")
        self.key_input = Input(ai_card.inner, "sk-...", width=420, show="•")
        self.key_input.pack(anchor="w", pady=(2, S.sm))

        row = tk.Frame(ai_card.inner, bg=C.surface)
        row.pack(fill="x")
        model_box = tk.Frame(row, bg=C.surface)
        model_box.pack(side="left", padx=(0, S.lg))
        tk.Label(model_box, text="模型", bg=C.surface, fg=C.text_soft,
                 font=(F.name(), SIZE_TINY)).pack(anchor="w")
        self.model_input = Input(model_box, "deepseek-chat", width=200)
        self.model_input.pack(anchor="w")

        base_box = tk.Frame(row, bg=C.surface)
        base_box.pack(side="left")
        tk.Label(base_box, text="接口地址", bg=C.surface, fg=C.text_soft,
                 font=(F.name(), SIZE_TINY)).pack(anchor="w")
        self.base_input = Input(base_box, "https://api.deepseek.com", width=280)
        self.base_input.pack(anchor="w")

        actions = tk.Frame(ai_card.inner, bg=C.surface)
        actions.pack(fill="x", pady=(S.md, 0))
        Button(actions, "保存", self._save_ai, kind="primary").pack(side="left")
        Button(actions, "测试连接", self._test_ai, kind="ghost").pack(side="left", padx=S.sm)
        self.test_label = tk.Label(actions, text="", bg=C.surface, fg=C.text_muted,
                                   font=(F.name(), SIZE_SMALL))
        self.test_label.pack(side="left", padx=S.sm)

        # --- 授权目录 ---
        dir_card = Card(wrap)
        dir_card.pack(fill="x", pady=(S.md, 0))
        head = tk.Frame(dir_card.inner, bg=C.surface)
        head.pack(fill="x")
        tk.Label(head, text="可整理的文件夹", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(side="left")
        Button(head, "添加文件夹", self._add_root, kind="subtle").pack(side="right")
        tk.Label(dir_card.inner,
                 text="只有这些文件夹里的文件允许被移动或删除，其它位置一律拒绝。",
                 bg=C.surface, fg=C.text_muted,
                 font=(F.name(), SIZE_SMALL)).pack(anchor="w", pady=(2, S.sm))

        self.roots_box = tk.Frame(dir_card.inner, bg=C.surface)
        self.roots_box.pack(fill="x")

        # --- 外观 ---
        theme_card = Card(wrap)
        theme_card.pack(fill="x", pady=(S.md, 0))
        tk.Label(theme_card.inner, text="外观", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(anchor="w")
        theme_row = tk.Frame(theme_card.inner, bg=C.surface)
        theme_row.pack(fill="x", pady=(S.sm, 0))
        tk.Label(theme_row, text="深色主题", bg=C.surface, fg=C.text_soft,
                 font=(F.name(), SIZE_BODY)).pack(side="left")
        self.theme_var = tk.BooleanVar(value=self.db.get_setting("dark_theme", "0") == "1")
        theme_chk = tk.Checkbutton(theme_row, text="启用（与左上角按钮同步）",
                                   variable=self.theme_var, bg=C.surface, fg=C.text_muted,
                                   activebackground=C.surface, activeforeground=C.text,
                                   selectcolor=C.surface, font=(F.name(), SIZE_SMALL),
                                   bd=0, highlightthickness=0,
                                   command=self._toggle_theme)
        theme_chk.pack(side="left", padx=S.md)

        # --- 其它 ---
        misc = Card(wrap)
        misc.pack(fill="x", pady=(S.md, S.lg))
        tk.Label(misc.inner, text="其它", bg=C.surface, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(anchor="w")

        output_row = tk.Frame(misc.inner, bg=C.surface)
        output_row.pack(fill="x", pady=(S.sm, 0))
        self.output_var = tk.BooleanVar(value=self.db.get_setting("output_desktop", "0") == "1")
        output_chk = tk.Checkbutton(
            output_row, text="整理结果直接保存到桌面（文件管家整理结果）",
            variable=self.output_var, bg=C.surface, fg=C.text_soft,
            activebackground=C.surface, activeforeground=C.text,
            selectcolor=C.surface, font=(F.name(), SIZE_SMALL),
            bd=0, highlightthickness=0, command=self._toggle_output)
        output_chk.pack(side="left")
        Button(output_row, "打开结果目录", self._open_output, kind="ghost").pack(side="left", padx=S.sm)

        trash_row = tk.Frame(misc.inner, bg=C.surface)
        trash_row.pack(fill="x", pady=(S.sm, 0))
        self.trash_var = tk.BooleanVar(value=self.db.get_setting("trash_enabled", "1") == "1")
        chk = tk.Checkbutton(trash_row, text="删除时移入应用回收站（可恢复）",
                             variable=self.trash_var, bg=C.surface, fg=C.text_soft,
                             activebackground=C.surface, activeforeground=C.text,
                             selectcolor=C.surface, font=(F.name(), SIZE_SMALL),
                             bd=0, highlightthickness=0,
                             command=self._toggle_trash)
        chk.pack(side="left")

        data_row = tk.Frame(misc.inner, bg=C.surface)
        data_row.pack(fill="x", pady=(S.sm, 0))
        tk.Label(data_row, text=f"数据位置：{paths.DATA_DIR}", bg=C.surface,
                 fg=C.text_muted, font=(F.name(), SIZE_TINY)).pack(side="left")
        Button(data_row, "打开", self._open_data, kind="ghost").pack(side="left", padx=S.sm)
        Button(data_row, "载入示例文件夹", self._make_demo, kind="ghost").pack(side="left")

    def _bind_wheel(self, canvas: tk.Canvas) -> None:
        def on_wheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        canvas.bind_all("<MouseWheel>", on_wheel, add="+")

    # ---------- 数据加载 ----------
    def _reload(self) -> None:
        self.key_input.set(self.db.get_setting("api_key", ""))
        self.model_input.set(self.db.get_setting("model", "deepseek-chat"))
        self.base_input.set(self.db.get_setting("api_base", "https://api.deepseek.com"))
        self._render_roots()

    def _render_roots(self) -> None:
        for child in self.roots_box.winfo_children():
            child.destroy()
        roots = self.db.list_roots()
        if not roots:
            EmptyState(self.roots_box, "还没有添加文件夹",
                       "添加一个文件夹后就能开始扫描和整理。",
                       glyph="▤", action="添加文件夹",
                       command=self._add_root).pack(fill="x", pady=S.md)
            return
        for r in roots:
            row = tk.Frame(self.roots_box, bg=C.surface)
            row.pack(fill="x", pady=3)
            tk.Label(row, text="●", bg=C.surface,
                     fg=C.success if r["enabled"] else C.text_muted,
                     font=(F.name(), SIZE_SMALL)).pack(side="left", padx=(0, 8))
            tk.Label(row, text=r["path"], bg=C.surface, fg=C.text,
                     font=(F.name(), SIZE_SMALL), anchor="w").pack(side="left", fill="x",
                                                                  expand=True)
            Button(row, "移除", lambda rid=r["id"]: self._remove_root(rid),
                   kind="ghost", height=26, font_size=SIZE_TINY).pack(side="right")

    # ---------- 动作 ----------
    def _save_ai(self) -> None:
        self.db.set_setting("api_key", self.key_input.get().strip())
        self.db.set_setting("model", self.model_input.get().strip() or "deepseek-chat")
        self.db.set_setting("api_base", self.base_input.get().strip() or "https://api.deepseek.com")
        self.app.refresh_client()
        self.app._paint_status()
        self.app.toast_msg("已保存 AI 配置", "success")

    def _test_ai(self) -> None:
        self._save_ai()
        if not self.app.ai.configured:
            self.test_label.configure(text="请先填写 API Key", fg=C.danger)
            return
        self.test_label.configure(text="正在连接…", fg=C.text_muted)

        def work():
            try:
                self.app.ai.chat([{"role": "user", "content": "回复两个字：正常"}], max_tokens=10)
                self.after(0, lambda: self.test_label.configure(text="连接正常", fg=C.success))
            except AIError as exc:
                self.after(0, lambda e=exc: self.test_label.configure(
                    text=str(e), fg=C.danger))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda e=exc: self.test_label.configure(
                    text=f"失败：{e}", fg=C.danger))

        threading.Thread(target=work, daemon=True).start()

    def _add_root(self) -> None:
        folder = filedialog.askdirectory(title="选择要整理的文件夹")
        if not folder:
            return
        folder = os.path.abspath(folder)
        if security.is_forbidden(folder):
            self.app.toast_msg("这个位置受系统保护，换一个普通文件夹。", "danger")
            return
        self.db.add_root(folder)
        self._render_roots()
        self.app.toast_msg("已添加文件夹", "success")

    def _remove_root(self, root_id: int) -> None:
        self.db.remove_root(root_id)
        self._render_roots()
        self.app.toast_msg("已移除文件夹", "neutral")

    def _toggle_trash(self) -> None:
        self.db.set_setting("trash_enabled", "1" if self.trash_var.get() else "0")

    def _toggle_theme(self) -> None:
        desired = self.theme_var.get()
        current = self.db.get_setting("dark_theme", "0") == "1"
        if desired != current:
            self.app._toggle_theme()

    def _toggle_output(self) -> None:
        enabled = self.output_var.get()
        self.db.set_setting("output_desktop", "1" if enabled else "0")
        if enabled:
            target = output_dir(self.db, create=True)
            self.app.toast_msg(f"以后整理结果保存到：{target}", "success")
        else:
            self.app.toast_msg("以后整理结果保存到原目录", "success")

    def _open_output(self) -> None:
        target = output_dir(self.db, create=True)
        if target is None:
            self.app.toast_msg("还没有设置输出目录", "warning")
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(target))  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", str(target)])  # noqa: S603,S607
        except Exception as exc:  # noqa: BLE001
            self.app.toast_msg(f"结果目录：{target}（{exc}）", "neutral")

    def _open_data(self) -> None:
        try:
            if sys.platform == "win32":
                os.startfile(str(paths.DATA_DIR))  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", str(paths.DATA_DIR)])  # noqa: S603,S607
        except Exception:  # noqa: BLE001
            self.app.toast_msg(f"数据目录：{paths.DATA_DIR}", "neutral")

    def _make_demo(self) -> None:
        from ..demo import create_demo_folder
        try:
            folder = create_demo_folder()
            self.db.add_root(str(folder), "示例文件夹")
            self._render_roots()
            self.app.toast_msg("已创建示例文件夹，可以去「概览」扫描了", "success")
        except Exception as exc:  # noqa: BLE001
            self.app.toast_msg(f"创建失败：{exc}", "danger")
