"""视觉设计系统：颜色、字体、间距的唯一来源，保证全局一致。"""
from __future__ import annotations

import tkinter.font as tkfont


class C:
    """配色。支持浅色/深色双主题，通过 apply_theme 切换。"""

    # 浅色主题（默认）
    LIGHT = {
        "bg": "#F8FAFC",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "border": "#E2E8F0",
        "border_strong": "#CBD5E1",
        "text": "#0F172A",
        "text_soft": "#475569",
        "text_muted": "#94A3B8",
        "text_inverse": "#FFFFFF",
        "primary": "#3B82F6",
        "primary_hover": "#2563EB",
        "primary_soft": "#EFF6FF",
        "success": "#10B981",
        "success_soft": "#ECFDF5",
        "warning": "#F59E0B",
        "warning_soft": "#FFFBEB",
        "danger": "#EF4444",
        "danger_soft": "#FEF2F2",
        "info": "#0EA5E9",
        "sidebar": "#FFFFFF",
        "sidebar_active": "#EFF6FF",
        "hover": "#F1F5F9",
    }

    # 深色主题
    DARK = {
        "bg": "#0F172A",
        "surface": "#1E293B",
        "surface_alt": "#0F172A",
        "border": "#334155",
        "border_strong": "#475569",
        "text": "#F1F5F9",
        "text_soft": "#CBD5E1",
        "text_muted": "#64748B",
        "text_inverse": "#0F172A",
        "primary": "#60A5FA",
        "primary_hover": "#3B82F6",
        "primary_soft": "#1E3A5F",
        "success": "#34D399",
        "success_soft": "#064E3B",
        "warning": "#FBBF24",
        "warning_soft": "#451A03",
        "danger": "#F87171",
        "danger_soft": "#450A0A",
        "info": "#38BDF8",
        "sidebar": "#1E293B",
        "sidebar_active": "#1E3A5F",
        "hover": "#334155",
    }

    _current = LIGHT.copy()

    @classmethod
    def apply_theme(cls, dark: bool = False) -> None:
        """切换主题，会更新所有颜色值。"""
        source = cls.DARK if dark else cls.LIGHT
        for key, value in source.items():
            setattr(cls, key, value)

    # 初始化默认浅色
    bg = LIGHT["bg"]
    surface = LIGHT["surface"]
    surface_alt = LIGHT["surface_alt"]
    border = LIGHT["border"]
    border_strong = LIGHT["border_strong"]
    text = LIGHT["text"]
    text_soft = LIGHT["text_soft"]
    text_muted = LIGHT["text_muted"]
    text_inverse = LIGHT["text_inverse"]
    primary = LIGHT["primary"]
    primary_hover = LIGHT["primary_hover"]
    primary_soft = LIGHT["primary_soft"]
    success = LIGHT["success"]
    success_soft = LIGHT["success_soft"]
    warning = LIGHT["warning"]
    warning_soft = LIGHT["warning_soft"]
    danger = LIGHT["danger"]
    danger_soft = LIGHT["danger_soft"]
    info = LIGHT["info"]
    sidebar = LIGHT["sidebar"]
    sidebar_active = LIGHT["sidebar_active"]
    hover = LIGHT["hover"]


class F:
    """字体：全部使用微软雅黑，统一字号层级。"""

    family = "Microsoft YaHei UI"
    fallback = "Microsoft YaHei"

    @classmethod
    def _pick(cls) -> str:
        try:
            families = set(tkfont.families())
        except Exception:  # noqa: BLE001
            return "TkDefaultFont"
        for name in (cls.family, cls.fallback, "SimHei", "Segoe UI"):
            if name in families:
                return name
        return "TkDefaultFont"

    _resolved: str | None = None

    @classmethod
    def name(cls) -> str:
        if cls._resolved is None:
            cls._resolved = cls._pick()
        return cls._resolved

    @classmethod
    def get(cls, size: int, weight: str = "normal") -> tuple:
        return (cls.name(), size, weight)


# 字号层级：负数字号=像素。对标 DeepSeek Harness 的大号清晰字体
SIZE_H1 = -34      # 页面主标题（很大）
SIZE_H2 = -24      # 卡片标题
SIZE_BODY = -19    # 正文（清晰易读）
SIZE_SMALL = -16   # 辅助文字
SIZE_TINY = -14    # 最小标注（也不费眼）
SIZE_GLYPH = -40   # 空状态图标


class S:
    """间距与圆角，更透气的体系。"""

    xxs = 2
    xs = 4
    sm = 10
    md = 16
    lg = 20
    xl = 28
    xxl = 36

    radius = 14       # 卡片大圆角
    radius_sm = 10    # 按钮/输入框圆角
    card_pad = 24     # 卡片内边距加大


def mix(color_a: str, color_b: str, ratio: float) -> str:
    """按比例混合两个 #RRGGBB 颜色。"""
    a = tuple(int(color_a[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(color_b[i:i + 2], 16) for i in (1, 3, 5))
    r = tuple(round(x + (y - x) * ratio) for x, y in zip(a, b))
    return "#{:02X}{:02X}{:02X}".format(*r)
