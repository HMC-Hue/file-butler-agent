"""自定义控件：圆角卡片、按钮、输入框、空状态、图表等，统一视觉规范。"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable

from .theme import (C, F, S, SIZE_BODY, SIZE_GLYPH, SIZE_H1, SIZE_H2, SIZE_SMALL,
                    SIZE_TINY, mix)


def measure_text(text: str, size: int, weight: str = "normal") -> int:
    """用真实字体测量文本宽度（负数字号即像素）。"""
    try:
        font = tkfont.Font(family=F.name(), size=size, weight=weight)
        return font.measure(text)
    except Exception:  # noqa: BLE001
        return int(len(text) * abs(size) * 0.95)


def tkfont_measure(text: str, size: int, family: str) -> int:  # 兼容旧调用
    return measure_text(text, size)


def round_rect_points(x1, y1, x2, y2, r):
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    return [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]


class Card(tk.Frame):
    """白底卡片容器。内容放在 self.body / self.inner。

    说明：tkinter 控件本身不支持圆角，用 Canvas 叠层会带来层级与重绘问题，
    这里采用「白底 + 1px 细边框」的克制做法，视觉上同样干净统一。
    """

    def __init__(self, master, padding: int = S.card_pad, **kw):
        super().__init__(master, bg=C.surface,
                         highlightbackground=C.border, highlightthickness=1, **kw)
        self.body = self
        self._inner = tk.Frame(self, bg=C.surface)
        self._inner.pack(fill="both", expand=True, padx=padding, pady=padding)

    @property
    def inner(self) -> tk.Frame:
        return self._inner


class Button(tk.Canvas):
    """圆角按钮，支持 primary / ghost / danger / subtle 四种风格。"""

    @staticmethod
    def _style(kind: str) -> tuple[str, str, str]:
        """按当前主题取色，避免把浅色值缓存到类定义里。"""
        return {
            "primary": (C.primary, C.text_inverse, C.primary_hover),
            "ghost": (C.surface, C.text_soft, C.hover),
            "danger": (C.danger, C.text_inverse, mix(C.danger, "#000000", 0.12)),
            "subtle": (C.primary_soft, C.primary, mix(C.primary_soft, C.primary, 0.12)),
        }[kind]

    def __init__(self, master, text: str, command: Callable | None = None,
                 kind: str = "primary", width: int | None = None, height: int = 48,
                 font_size: int = SIZE_BODY, bg: str | None = None):
        bg = C.surface if bg is None else bg
        self._kind = kind
        self._fill, self._fg, self._hover_fill = self._style(kind)
        fam = F.name()
        weight = "bold" if kind == "primary" else "normal"
        probe = measure_text(text, font_size, weight)
        w = width or max(probe + 40, 88)
        super().__init__(master, width=w, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._text = text
        self._command = command
        self._font = (fam, font_size, weight)
        self.bind("<Button-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Enter>", lambda e: self._paint(self._hover_fill))
        self.bind("<Leave>", lambda e: self._paint(self._fill))
        self._paint(self._fill)

    def _paint(self, fill: str) -> None:
        self.delete("all")
        w, h = int(self["width"]), int(self["height"])
        outline = C.border if self._kind in ("ghost", "subtle") else fill
        self.create_polygon(round_rect_points(1, 1, w - 1, h - 1, S.radius_sm),
                            smooth=True, fill=fill, outline=outline, width=1)
        self.create_text(w / 2, h / 2, text=self._text, fill=self._fg, font=self._font)

    def _press(self, _e) -> None:
        self._paint(mix(self._fill, "#000000", 0.10))

    def _release(self, _e) -> None:
        self._paint(self._hover_fill)
        if self._command:
            self._command()

    def set_text(self, text: str) -> None:
        self._text = text
        self._paint(self._fill)

    def set_enabled(self, enabled: bool) -> None:
        self.configure(cursor="hand2" if enabled else "arrow")
        self._fill = self._style(self._kind)[0] if enabled else C.border_strong
        self._paint(self._fill)
        self._command = self._command if enabled else None


def tkfont_measure(text: str, size: int, family: str) -> int:
    """估算文本像素宽度（避免为测量创建临时控件）。"""
    width = 0
    for ch in text:
        width += size + 4 if ord(ch) > 0x2E80 else int(size * 0.62)
    return max(width, 10)


class IconButton(tk.Canvas):
    """只显示图标的方形按钮。"""

    def __init__(self, master, glyph: str, command: Callable | None = None,
                 size: int = 28, bg: str | None = None, fg: str | None = None):
        bg = C.surface if bg is None else bg
        fg = C.text_muted if fg is None else fg
        super().__init__(master, width=size, height=size, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._glyph, self._command, self._fg = glyph, command, fg
        self._bg = bg
        self._size = size
        self._draw(C.text_soft)
        self.bind("<Enter>", lambda e: self._draw(C.text))
        self.bind("<Leave>", lambda e: self._draw(C.text_muted))
        self.bind("<Button-1>", lambda e: command and command())

    def _draw(self, color: str) -> None:
        self.delete("all")
        self.create_text(self._size / 2, self._size / 2, text=self._glyph,
                         fill=color, font=(F.name(), SIZE_BODY))


class Input(tk.Frame):
    """带圆角边框与占位提示的单行输入框。"""

    def __init__(self, master, placeholder: str = "", width: int = 240,
                 show: str | None = None, bg: str | None = None, font_size: int = SIZE_BODY):
        bg = C.surface if bg is None else bg
        super().__init__(master, bg=bg)
        self._show = show or ""
        self._canvas = tk.Canvas(self, height=48, width=width, bg=bg,
                                 highlightthickness=0, bd=0)
        self._canvas.pack(fill="x", expand=True)
        self.var = tk.StringVar()
        self.entry = tk.Entry(self._canvas, textvariable=self.var, bd=0,
                              bg=C.surface, fg=C.text, font=(F.name(), font_size),
                              insertbackground=C.primary, show=self._show)
        self._win = self._canvas.create_window(14, 24, anchor="w", window=self.entry,
                                               width=width - 28, height=28)
        self._placeholder = placeholder
        self._show_placeholder = False
        self._canvas.bind("<Configure>", self._redraw)
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self._apply_placeholder()
        self._redraw()

    def _apply_placeholder(self) -> None:
        """无内容时显示灰色提示文本，并临时关闭密码掩码。"""
        if self._placeholder and not self.entry.get():
            self._show_placeholder = True
            self.entry.configure(fg=C.text_muted, show="")
            self.entry.insert(0, self._placeholder)

    def _on_focus_in(self, _e=None) -> None:
        if self._show_placeholder:
            self._show_placeholder = False
            self.entry.delete(0, "end")
            self.entry.configure(fg=C.text, show=self._show)
        self._redraw(focused=True)

    def _on_focus_out(self, _e=None) -> None:
        if not self.entry.get().strip():
            self.entry.delete(0, "end")
            self._apply_placeholder()
        self._redraw(focused=False)

    def _redraw(self, focused: bool = False, _evt=None) -> None:
        w = self._canvas.winfo_width() or int(self._canvas["width"])
        h = 48
        self._canvas.delete("deco")
        outline = C.primary if focused else C.border
        self._canvas.create_polygon(round_rect_points(0, 0, w, h, S.radius_sm),
                                    smooth=True, fill=C.surface, outline=outline,
                                    width=1.5 if focused else 1, tags="deco")
        self._canvas.coords(self._win, 14, 24)
        self._canvas.itemconfigure(self._win, width=max(w - 28, 20))
        self._canvas.tag_lower("deco")

    def get(self) -> str:
        return "" if self._show_placeholder else self.entry.get()

    def set(self, value: str) -> None:
        self._show_placeholder = False
        self.entry.delete(0, "end")
        self.entry.configure(fg=C.text, show=self._show)
        if value:
            self.entry.insert(0, value)
        else:
            self._apply_placeholder()


class SearchBox(Input):
    """带放大镜前缀的搜索框。"""


class SectionTitle(tk.Frame):
    """区块标题：主标题 + 可选副标题。"""

    def __init__(self, master, title: str, subtitle: str = "", bg: str | None = None):
        bg = C.bg if bg is None else bg
        super().__init__(master, bg=bg)
        tk.Label(self, text=title, bg=bg, fg=C.text,
                 font=(F.name(), SIZE_H1, "bold")).pack(anchor="w")
        if subtitle:
            tk.Label(self, text=subtitle, bg=bg, fg=C.text_soft,
                     font=(F.name(), SIZE_SMALL)).pack(anchor="w", pady=(4, 0))


class Badge(tk.Canvas):
    """状态小标签。"""

    def __init__(self, master, text: str, tone: str = "neutral", bg: str | None = None):
        bg = C.surface if bg is None else bg
        tones = {
            "success": (C.success_soft, C.success),
            "warning": (C.warning_soft, C.warning),
            "danger": (C.danger_soft, C.danger),
            "info": (C.primary_soft, C.primary),
            "neutral": (C.hover, C.text_soft),
        }
        fill, fg = tones.get(tone, tones["neutral"])
        w = measure_text(text, SIZE_TINY) + 18
        super().__init__(master, width=w, height=20, bg=bg, highlightthickness=0, bd=0)
        self.create_polygon(round_rect_points(0, 0, w, 20, 10), smooth=True,
                            fill=fill, outline=fill)
        self.create_text(w / 2, 10, text=text, fill=fg, font=(F.name(), SIZE_TINY))


class EmptyState(tk.Frame):
    """空状态：大图标 + 标题 + 分步引导 + 操作按钮，更友好。"""

    def __init__(self, master, title: str, hint: str = "", glyph: str = "◍",
                 action: str | None = None, command: Callable | None = None,
                 bg: str | None = None, steps: list[str] | None = None):
        bg = C.surface if bg is None else bg
        super().__init__(master, bg=bg)
        box = tk.Frame(self, bg=bg)
        box.pack(expand=True)
        # 大图标，带浅色圆形背景
        icon_bg = tk.Canvas(box, width=100, height=100, bg=bg,
                            highlightthickness=0, bd=0)
        icon_bg.pack()
        icon_bg.create_oval(0, 0, 100, 100, fill=C.primary_soft, outline="")
        icon_bg.create_text(50, 50, text=glyph, fill=C.primary,
                            font=(F.name(), SIZE_GLYPH))
        tk.Label(box, text=title, bg=bg, fg=C.text,
                 font=(F.name(), SIZE_H2, "bold")).pack(pady=(16, 0))
        if hint:
            tk.Label(box, text=hint, bg=bg, fg=C.text_soft,
                     font=(F.name(), SIZE_BODY)).pack(pady=(8, 0))
        # 分步引导
        if steps:
            step_box = tk.Frame(box, bg=bg)
            step_box.pack(pady=(16, 0))
            for i, step in enumerate(steps, 1):
                row = tk.Frame(step_box, bg=bg)
                row.pack(anchor="w", pady=4)
                # 步骤序号圆点
                num = tk.Canvas(row, width=24, height=24, bg=bg,
                                highlightthickness=0, bd=0)
                num.pack(side="left")
                num.create_oval(0, 0, 24, 24, fill=C.primary, outline="")
                num.create_text(12, 12, text=str(i), fill=C.text_inverse,
                                font=(F.name(), SIZE_TINY, "bold"))
                tk.Label(row, text=step, bg=bg, fg=C.text_soft,
                         font=(F.name(), SIZE_SMALL)).pack(side="left", padx=(8, 0))
        if action and command:
            Button(box, action, command, kind="primary").pack(pady=(20, 0))


class Toast(tk.Frame):
    """底部轻提示，自动消失。"""

    def __init__(self, master):
        super().__init__(master, bg=C.surface, highlightbackground=C.border,
                         highlightthickness=1)
        self._label = tk.Label(self, bg=C.surface, fg=C.text,
                               font=(F.name(), SIZE_SMALL), padx=16, pady=10)
        self._label.pack()
        self._timer = None

    def show(self, message: str, tone: str = "neutral", duration: int = 2600) -> None:
        colors = {"success": C.success, "danger": C.danger,
                  "warning": C.warning, "neutral": C.text}
        self._label.configure(text=message, fg=colors.get(tone, C.text))
        self.place(relx=0.5, rely=1.0, anchor="s", y=-20)
        self.lift()
        if self._timer:
            self.after_cancel(self._timer)
        self._timer = self.after(duration, self.hide)

    def hide(self) -> None:
        self.place_forget()
        self._timer = None


class StatCard(tk.Frame):
    """概览数字卡片：彩色图标+大数字+渐变背景，更有层次。"""

    ICONS = {"info": "▤", "success": "✓", "warning": "⚠", "danger": "✕"}

    def __init__(self, master, label: str, value: str, hint: str = "",
                 tone: str = "info", bg: str | None = None):
        bg = C.surface if bg is None else bg
        super().__init__(master, bg=C.bg)
        accent = {"info": C.primary, "success": C.success,
                  "warning": C.warning, "danger": C.danger}.get(tone, C.primary)
        soft = {"info": C.primary_soft, "success": C.success_soft,
                "warning": C.warning_soft, "danger": C.danger_soft}.get(tone, C.primary_soft)
        card = tk.Frame(self, bg=bg, highlightbackground=C.border, highlightthickness=1)
        card.pack(fill="both", expand=True)
        inner = tk.Frame(card, bg=bg)
        inner.pack(fill="both", expand=True, padx=20, pady=18)
        # 顶部：彩色图标 + 标签
        top = tk.Frame(inner, bg=bg)
        top.pack(fill="x")
        icon = tk.Canvas(top, width=36, height=36, bg=bg,
                         highlightthickness=0, bd=0)
        icon.pack(side="left")
        icon.create_oval(0, 0, 36, 36, fill=soft, outline="")
        icon.create_text(18, 18, text=self.ICONS.get(tone, "▤"), fill=accent,
                         font=(F.name(), SIZE_BODY, "bold"))
        tk.Label(top, text=label, bg=bg, fg=C.text_soft,
                 font=(F.name(), SIZE_BODY)).pack(side="left", padx=(12, 0))
        # 大数字
        tk.Label(inner, text=value, bg=bg, fg=C.text,
                 font=(F.name(), -36, "bold")).pack(anchor="w", pady=(12, 0))
        if hint:
            tk.Label(inner, text=hint, bg=bg, fg=C.text_muted,
                     font=(F.name(), SIZE_SMALL)).pack(anchor="w", pady=(4, 0))


class BarChart(tk.Canvas):
    """横向条形图，用于分类统计。"""

    def __init__(self, master, height: int = 180, bg: str | None = None):
        bg = C.surface if bg is None else bg
        super().__init__(master, height=height, bg=bg, highlightthickness=0, bd=0)
        self._height = height
        self._data: list[tuple[str, int]] = []
        self.bind("<Configure>", lambda e: self._draw())

    def set_data(self, data: list[tuple[str, int]]) -> None:
        self._data = data
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w = self.winfo_width()
        if w <= 1 or not self._data:
            return
        max_val = max((v for _, v in self._data), default=1) or 1
        row_h = 30
        label_w = 76
        bar_max = max(w - label_w - 46, 20)
        for i, (name, value) in enumerate(self._data[:6]):
            y = 10 + i * row_h
            self.create_text(0, y + 6, text=name, anchor="w", fill=C.text_soft,
                             font=(F.name(), SIZE_SMALL))
            bar_w = int(bar_max * value / max_val)
            self.create_rectangle(label_w, y, label_w + bar_max, y + 13,
                                  fill=C.hover, outline="")
            self.create_rectangle(label_w, y, label_w + max(bar_w, 2), y + 13,
                                  fill=C.primary, outline="")
            self.create_text(label_w + bar_max + 8, y + 6, text=str(value),
                             anchor="w", fill=C.text_muted,
                             font=(F.name(), SIZE_TINY))


class DonutChart(tk.Canvas):
    """环形图，用于占比展示。"""

    PALETTE = ["#2563EB", "#12B76A", "#F79009", "#7A5AF8", "#0BA5EC", "#F04438", "#98A2B3"]

    def __init__(self, master, size: int = 148, bg: str | None = None):
        bg = C.surface if bg is None else bg
        super().__init__(master, width=size, height=size, bg=bg,
                         highlightthickness=0, bd=0)
        self._size = size
        self._data: list[tuple[str, int]] = []

    def set_data(self, data: list[tuple[str, int]]) -> None:
        self._data = [d for d in data if d[1] > 0]
        self.delete("all")
        if not self._data:
            self.create_oval(12, 12, self._size - 12, self._size - 12,
                             outline=C.border, width=14)
            return
        total = sum(v for _, v in self._data)
        start = 90
        for i, (name, value) in enumerate(self._data):
            extent = -360 * value / total
            self.create_arc(12, 12, self._size - 12, self._size - 12,
                            start=start, extent=extent, fill=self.PALETTE[i % len(self.PALETTE)],
                            outline=C.surface, width=2)
            start += extent
        self.create_oval(42, 42, self._size - 42, self._size - 42,
                         fill=C.surface, outline="")
        self.create_text(self._size / 2, self._size / 2 - 6, text=str(total),
                         fill=C.text, font=(F.name(), SIZE_H2, "bold"))
        self.create_text(self._size / 2, self._size / 2 + 14, text="个文件",
                         fill=C.text_muted, font=(F.name(), SIZE_TINY))

    def legend(self, master) -> tk.Frame:
        frame = tk.Frame(master, bg=C.surface)
        total = sum(v for _, v in self._data) or 1
        for i, (name, value) in enumerate(self._data[:6]):
            row = tk.Frame(frame, bg=C.surface)
            row.pack(fill="x", pady=2)
            sw = tk.Canvas(row, width=8, height=8, bg=C.surface,
                           highlightthickness=0, bd=0)
            sw.create_oval(0, 0, 8, 8, fill=self.PALETTE[i % len(self.PALETTE)], outline="")
            sw.pack(side="left", padx=(0, 6))
            tk.Label(row, text=name, bg=C.surface, fg=C.text_soft,
                     font=(F.name(), SIZE_TINY)).pack(side="left")
            tk.Label(row, text=f"{value}  {value * 100 // total}%", bg=C.surface,
                     fg=C.text_muted, font=(F.name(), SIZE_TINY)).pack(side="right")
        return frame


def setup_ttk_styles(root: tk.Misc) -> None:
    """统一 ttk 控件（表格、滚动条、下拉框）的视觉。"""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("Treeview", background=C.surface, fieldbackground=C.surface,
                    foreground=C.text, rowheight=40, borderwidth=0,
                    font=(F.name(), SIZE_SMALL))
    style.configure("Treeview.Heading", background=C.surface_alt, foreground=C.text_soft,
                    font=(F.name(), SIZE_SMALL, "bold"), borderwidth=0, relief="flat")
    style.map("Treeview.Heading", background=[("active", C.hover)])
    style.map("Treeview", background=[("selected", C.primary_soft)],
              foreground=[("selected", C.primary)])
    style.configure("TCombobox", fieldbackground=C.surface, background=C.surface,
                    bordercolor=C.border, arrowcolor=C.text_soft,
                    font=(F.name(), SIZE_SMALL))
    style.configure("TNotebook", background=C.bg, borderwidth=0)
    style.configure("Vertical.TScrollbar", background=C.border, troughcolor=C.bg,
                    borderwidth=0, arrowsize=12)
