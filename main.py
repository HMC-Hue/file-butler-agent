"""应用入口。

开发运行：  python main.py
打包运行：  由 PyInstaller 生成的 exe 直接启动
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

# 允许直接双击运行、也允许从任意工作目录启动
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

VENDOR = ROOT / "vendor"
if VENDOR.exists() and str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))


def main() -> int:
    try:
        from app.ui.app import App
    except Exception:  # noqa: BLE001
        detail = traceback.format_exc()
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("启动失败", f"程序无法启动：\n\n{detail[-1200:]}")
            root.destroy()
        except Exception:  # noqa: BLE001
            print(detail, file=sys.stderr)
        return 1
    App().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
