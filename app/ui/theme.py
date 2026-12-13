"""视觉设计系统：颜色、字体、间距的唯一来源，保证全局一致。"""
from __future__ import annotations

import tkinter.font as tkfont


class C:
    """配色。浅灰底 + 柔和蓝主色，现代干净。"""

    bg = "#F8FAFC"          # 窗口底色（更浅的冷灰）
    surface = "#FFFFFF"     # 卡片
    surface_alt = "#F8FAFC"
    border = "#E2E8F0"
    border_strong = "#CBD5E1"

    text = "#0F172A"
    text_soft = "#475569"
    text_muted = "#94A3B8"
    text_inverse = "#FFFFFF"

    primary = "#3B82F6"     # 更鲜亮的蓝
    primary_hover = "#2563EB"
    primary_soft = "#EFF6FF"

    success = "#10B981"
    success_soft = "#ECFDF5"
    warning = "#F59E0B"
    warning_soft = "#FFFBEB"
    danger = "#EF4444"
    danger_soft = "#FEF2F2"
    info = "#0EA5E9"

    sidebar = "#FFFFFF"
    sidebar_active = "#EFF6FF"
    hover = "#F1F5F9"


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
