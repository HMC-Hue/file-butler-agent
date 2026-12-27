"""界面回归：验证深浅主题可即时切换，页面与指令草稿不丢失。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import paths  # noqa: E402

TEST_DATA = ROOT / ".tmp_test" / "ui_regression"
TEST_DATA.mkdir(parents=True, exist_ok=True)
paths.DATA_DIR = TEST_DATA
paths.DB_PATH = TEST_DATA / "ui_test.db"
paths.TRASH_DIR = TEST_DATA / "trash"
paths.LOG_DIR = TEST_DATA / "logs"
paths.ensure_dirs()

from app.ui.app import App  # noqa: E402
from app.ui import theme  # noqa: E402


def main() -> int:
    app = App()
    app.root.withdraw()
    app.db.set_setting("onboarded", "1")
    app.db.set_setting("dark_theme", "0")
    theme.C.apply_theme(dark=False)
    app.show("agent")
    page = app._pages["agent"]
    page.entry.delete("1.0", "end")
    page.entry.insert("1.0", "测试草稿：按课程整理")
    app.root.update_idletasks()

    # 浅色 -> 深色
    app._toggle_theme()
    app.root.update_idletasks()
    assert app.db.get_setting("dark_theme") == "1"
    assert theme.C.bg == theme.C.DARK["bg"]
    assert app.content.cget("bg") == theme.C.DARK["bg"]
    assert len(app._nav) == 5, f"导航数量异常：{len(app._nav)}"
    restored = app._pages["agent"].entry.get("1.0", "end").strip()
    assert restored == "测试草稿：按课程整理", restored

    # 深色 -> 浅色
    app.show("files")
    app._toggle_theme()
    app.root.update_idletasks()
    assert app.db.get_setting("dark_theme") == "0"
    assert theme.C.bg == theme.C.LIGHT["bg"]
    assert app.content.cget("bg") == theme.C.LIGHT["bg"]
    assert app._current == "files"
    assert hasattr(app._pages["files"], "tree")
    assert len(app.root.winfo_children()) == 2, "重复构建了窗口内容"

    app.db.close()
    app.root.destroy()
    print("[ok] 深浅主题即时切换")
    print("[ok] 页面状态与指令草稿保留")
    print("[ok] 无重复导航或重复页面")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
