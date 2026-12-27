"""应用外壳：窗口、侧边导航、页面切换、全局状态。"""
from __future__ import annotations

import ctypes
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Any, Callable

from .theme import (C, F, S, SIZE_BODY, SIZE_H1, SIZE_H2, SIZE_SMALL, SIZE_TINY)
from .widgets import (Badge, Button, Card, EmptyState, IconButton, Input,
                      SectionTitle, Toast, setup_ttk_styles)
from ..db import Database
from .. import paths, scanner
from ..ai_client import AIClient


NAV_GROUPS = [
    ("整理", [
        ("overview", "概览", "◈"),
        ("agent", "AI 整理", "✦"),
    ]),
    ("数据", [
        ("files", "文件索引", "▤"),
        ("history", "操作历史", "⟲"),
    ]),
    ("系统", [
        ("settings", "设置", "⚙"),
    ]),
]

# 扁平化列表，供快速查找
NAV_ITEMS = [item for _group, items in NAV_GROUPS for item in items]


def enable_dpi_awareness() -> None:
    """让界面在高分屏上保持清晰。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


class NavItem(tk.Frame):
    def __init__(self, master, key: str, label: str, glyph: str, command: Callable):
        super().__init__(master, bg=C.sidebar, cursor="hand2")
        self.key = key
        self._command = command
        self._active = False
        self._bar = tk.Frame(self, bg=C.sidebar, width=4)
        self._bar.pack(side="left", fill="y")
        self._glyph = tk.Label(self, text=glyph, bg=C.sidebar, fg=C.text_muted,
                               font=(F.name(), SIZE_H2), width=3)
        self._glyph.pack(side="left", pady=16)
        self._label = tk.Label(self, text=label, bg=C.sidebar, fg=C.text_soft,
                               font=(F.name(), SIZE_BODY), anchor="w")
        self._label.pack(side="left", fill="x", expand=True, pady=16)
        for widget in (self, self._glyph, self._label, self._bar):
            widget.bind("<Button-1>", lambda e: self._command(self.key))
            widget.bind("<Enter>", self._hover_on)
            widget.bind("<Leave>", self._hover_off)

    def _hover_on(self, _e=None):
        if not self._active:
            for w in (self, self._glyph, self._label):
                w.configure(bg=C.hover)

    def _hover_off(self, _e=None):
        if not self._active:
            for w in (self, self._glyph, self._label):
                w.configure(bg=C.sidebar)

    def set_active(self, active: bool) -> None:
        self._active = active
        bg = C.sidebar_active if active else C.sidebar
        fg = C.primary if active else C.text_soft
        for w in (self, self._glyph, self._label):
            w.configure(bg=bg)
        self._label.configure(fg=fg)
        self._glyph.configure(fg=C.primary if active else C.text_muted)
        self._bar.configure(bg=C.primary if active else bg)


class App:
    """应用主控：持有数据库、AI 客户端与页面实例。"""

    def __init__(self) -> None:
        enable_dpi_awareness()
        self.db = Database()
        # 先应用主题，再创建窗口和 ttk 样式，保证首屏颜色一致。
        from .theme import C as ThemeColors
        ThemeColors.apply_theme(dark=self.db.get_setting("dark_theme", "0") == "1")
        self.root = tk.Tk()
        self.root.title("文件管家 · 桌面文件整理助手")
        # 启动即最大化，占满屏幕，像 DeepSeek Harness 那样大气
        try:
            self.root.state("zoomed")
        except tk.TclError:
            # 非 Windows 平台用属性方式最大化
            self.root.attributes("-zoomed", True)
        self.root.minsize(1280, 800)
        self.root.configure(bg=C.bg)

        setup_ttk_styles(self.root)
        self.ai = self._make_client()

        self._pages: dict[str, tk.Frame] = {}
        self._nav: dict[str, NavItem] = {}
        self._current: str | None = None
        self._busy = threading.Event()

        self._build()
        self.show("overview")
        self._post_start()

    # ---------- 构建 ----------
    def _make_client(self) -> AIClient:
        return AIClient(
            api_key=self.db.get_setting("api_key"),
            base_url=self.db.get_setting("api_base", "https://api.deepseek.com"),
            model=self.db.get_setting("model", "deepseek-chat"),
        )

    def refresh_client(self) -> None:
        self.ai = self._make_client()

    def _build(self) -> None:
        shell = tk.Frame(self.root, bg=C.bg)
        shell.pack(fill="both", expand=True)

        # 侧边栏
        side = tk.Frame(shell, bg=C.sidebar, width=230)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(shell, bg=C.border, width=1).pack(side="left", fill="y")

        brand = tk.Frame(side, bg=C.sidebar)
        brand.pack(fill="x", pady=(18, 22), padx=16)
        mark = tk.Canvas(brand, width=30, height=30, bg=C.sidebar,
                         highlightthickness=0, bd=0)
        mark.pack(side="left")
        mark.create_oval(0, 0, 30, 30, fill=C.primary, outline="")
        mark.create_text(15, 15, text="整", fill=C.text_inverse,
                         font=(F.name(), SIZE_SMALL, "bold"))
        tk.Label(brand, text="文件管家", bg=C.sidebar, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(side="left", padx=(10, 0))

        # 主题切换按钮（右上角，月亮/太阳图标）
        self.theme_btn = tk.Canvas(brand, width=32, height=32, bg=C.sidebar,
                                   highlightthickness=0, bd=0, cursor="hand2")
        self.theme_btn.pack(side="right")
        self._paint_theme_btn()
        self.theme_btn.bind("<Button-1>", lambda e: self._toggle_theme())
        self.theme_btn.bind("<Enter>", lambda e: self.theme_btn.configure(bg=C.hover))
        self.theme_btn.bind("<Leave>", lambda e: self.theme_btn.configure(bg=C.sidebar))

        for group_name, items in NAV_GROUPS:
            # 分组标题
            tk.Label(side, text=group_name, bg=C.sidebar, fg=C.text_muted,
                     font=(F.name(), SIZE_TINY), anchor="w").pack(fill="x", padx=20,
                                                                  pady=(14, 4))
            for key, label, glyph in items:
                item = NavItem(side, key, label, glyph, self.show)
                item.pack(fill="x")
                self._nav[key] = item

        # 底部 AI 状态
        status = tk.Frame(side, bg=C.sidebar)
        status.pack(side="bottom", fill="x", padx=16, pady=16)
        self.status_dot = tk.Canvas(status, width=8, height=8, bg=C.sidebar,
                                    highlightthickness=0, bd=0)
        self.status_dot.pack(side="left")
        self.status_label = tk.Label(status, text="", bg=C.sidebar, fg=C.text_muted,
                                     font=(F.name(), SIZE_TINY))
        self.status_label.pack(side="left", padx=(6, 0))
        self._paint_status()

        # 内容区
        self.content = tk.Frame(shell, bg=C.bg)
        self.content.pack(side="left", fill="both", expand=True)

        self.toast = Toast(self.root)

    def _paint_status(self) -> None:
        ok = self.ai.configured
        color = C.success if ok else C.text_muted
        self.status_dot.delete("all")
        self.status_dot.create_oval(0, 0, 8, 8, fill=color, outline="")
        self.status_label.configure(text="AI 已连接" if ok else "未配置 API Key")

    def _paint_theme_btn(self) -> None:
        """画主题切换按钮：深色显示太阳，浅色显示月亮。"""
        self.theme_btn.delete("all")
        dark = self.db.get_setting("dark_theme", "0") == "1"
        glyph = "☀" if dark else "☾"
        self.theme_btn.create_text(16, 16, text=glyph, fill=C.text_soft,
                                   font=(F.name(), SIZE_H2))

    def _toggle_theme(self) -> None:
        """立即切换主题，不用重启。"""
        from .theme import C as ThemeColors
        dark = self.db.get_setting("dark_theme", "0") == "1"
        new_dark = not dark
        self.db.set_setting("dark_theme", "1" if new_dark else "0")
        ThemeColors.apply_theme(dark=new_dark)
        current = self._current or "overview"
        # 保留尚未提交的指令草稿，避免切换主题时丢失用户输入。
        draft = None
        old_page = self._pages.get(current)
        if old_page is not None and hasattr(old_page, "entry"):
            try:
                draft = old_page.entry.get("1.0", "end").strip()
            except Exception:  # noqa: BLE001
                draft = None

        # tkinter 控件在创建时读取颜色。重建界面比递归改背景更可靠，
        # 不会把侧边栏、次级文字、输入框和图表留在旧主题里。
        for child in self.root.winfo_children():
            child.destroy()
        self._pages.clear()
        self._nav.clear()
        self._current = None
        self.root.configure(bg=C.bg)
        setup_ttk_styles(self.root)
        self._build()
        self.show(current)
        if draft and current == "agent":
            page = self._pages.get(current)
            if page is not None and hasattr(page, "entry"):
                page.entry.delete("1.0", "end")
                page.entry.insert("1.0", draft)
        self.toast_msg("已切换到深色" if new_dark else "已切换到浅色", "success")

    def _post_start(self) -> None:
        if self.db.get_setting("onboarded", "0") != "1":
            self.root.after(400, self._welcome)

    def _welcome(self) -> None:
        messagebox.showinfo(
            "欢迎使用文件管家",
            "这个工具用 AI 帮你把乱掉的文件整理清楚。\n\n"
            "开始前需要两步：\n"
            "1. 在「设置」里填入 DeepSeek API Key\n"
            "2. 添加一个要整理的文件夹（建议先用示例文件夹试）\n\n"
            "随后在「AI 整理」里用一句话下指令，例如：\n"
            "「把上周的课件按课程归档，重复的只留最新版」",
        )
        self.db.set_setting("onboarded", "1")

    # ---------- 页面切换 ----------
    def show(self, key: str) -> None:
        if self._current == key:
            return
        for name, item in self._nav.items():
            item.set_active(name == key)
        for frame in self._pages.values():
            frame.pack_forget()
        page = self._pages.get(key)
        if page is None:
            page = self._create_page(key)
            self._pages[key] = page
        page.pack(fill="both", expand=True)
        self._current = key
        if hasattr(page, "on_show"):
            page.on_show()

    def _create_page(self, key: str) -> tk.Frame:
        if key == "overview":
            from .page_overview import OverviewPage
            return OverviewPage(self.content, self)
        if key == "agent":
            from .page_agent import AgentPage
            return AgentPage(self.content, self)
        if key == "files":
            from .page_files import FilesPage
            return FilesPage(self.content, self)
        if key == "history":
            from .page_history import HistoryPage
            return HistoryPage(self.content, self)
        from .page_settings import SettingsPage
        return SettingsPage(self.content, self)

    def toast_msg(self, text: str, tone: str = "neutral") -> None:
        self.toast.show(text, tone)

    def run(self) -> None:
        self.root.mainloop()
