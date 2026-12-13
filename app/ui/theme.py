"""视觉设计系统：颜色、字体、间距的唯一来源，保证全局一致。"""
from __future__ import annotations

import tkinter.font as tkfont


class C:
    """配色。冷灰底 + 单一主色，保证界面统一。"""

    bg = "#F6F7F9"          # 窗口底色
    surface = "#FFFFFF"     # 卡片
    surface_alt = "#FBFCFD"
    border = "#E4E7EC"
    border_strong = "#D0D5DD"

    text = "#101828"
    text_soft = "#475467"
    text_muted = "#98A2B3"
    text_inverse = "#FFFFFF"

    primary = "#2563EB"
    primary_hover = "#1D4ED8"
    primary_soft = "#EFF4FF"

    success = "#12B76A"
    success_soft = "#ECFDF3"
    warning = "#F79009"
    warning_soft = "#FFFAEB"
    danger = "#F04438"
    danger_soft = "#FEF3F2"
    info = "#0BA5EC"

    sidebar = "#FFFFFF"
    sidebar_active = "#EFF4FF"
    hover = "#F2F4F7"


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


# 字号层级：使用负数字号表示像素，避免 Windows 高 DPI 下被成倍放大
SIZE_H1 = -22
SIZE_H2 = -16
SIZE_BODY = -13
SIZE_SMALL = -12
SIZE_TINY = -11
SIZE_GLYPH = -30


class S:
    """间距与圆角，8 的倍数体系。"""

    xxs = 2
    xs = 4
    sm = 8
    md = 12
    lg = 16
    xl = 24
    xxl = 32

    radius = 10
    radius_sm = 8
    card_pad = 18


def mix(color_a: str, color_b: str, ratio: float) -> str:
    """按比例混合两个 #RRGGBB 颜色。"""
    a = tuple(int(color_a[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(color_b[i:i + 2], 16) for i in (1, 3, 5))
    r = tuple(round(x + (y - x) * ratio) for x, y in zip(a, b))
    return "#{:02X}{:02X}{:02X}".format(*r)
