"""截取指定标题的窗口。"""
import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

TITLE = "文件管家 · 桌面文件整理助手"


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("shot.png")
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, TITLE)
    if not hwnd:
        print(f"没有找到窗口：{TITLE}")
        return 1
    rect = wintypes.RECT()
    try:
        hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), wintypes.DWORD(9),
            ctypes.byref(rect), ctypes.sizeof(rect))
        if hr != 0:
            raise OSError(hr)
    except Exception:
        user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect))
    from PIL import ImageGrab
    img = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"已保存 {out}  {img.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
