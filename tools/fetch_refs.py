"""下载同类作品的界面截图到本地参考。"""
import re
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "refs"
OUT.mkdir(parents=True, exist_ok=True)

CANDIDATES = [
    # (名字, 图片URL)
    ("python_file_manager", "https://raw.githubusercontent.com/HEXMAN-12/Python-File-Manager/main/assets/demo.png"),
]

# Sortify 的 README 里没直接图，尝试常见截图路径
SORTIFY_PATHS = [
    "https://raw.githubusercontent.com/CheshireMew/Sortify/master/assets/screenshot.png",
    "https://raw.githubusercontent.com/CheshireMew/Sortify/master/screenshot.png",
    "https://raw.githubusercontent.com/CheshireMew/Sortify/master/images/main.png",
    "https://raw.githubusercontent.com/CheshireMew/Sortify/master/docs/screenshot.png",
]

for name, url in CANDIDATES:
    try:
        data = urllib.request.urlopen(url, timeout=30).read()
        p = OUT / f"{name}.png"
        p.write_bytes(data)
        print(f"[ok] {name}: {len(data)} bytes -> {p}")
    except Exception as e:
        print(f"[fail] {name}: {e}")

for url in SORTIFY_PATHS:
    try:
        data = urllib.request.urlopen(url, timeout=15).read()
        p = OUT / "sortify.png"
        p.write_bytes(data)
        print(f"[ok] sortify: {len(data)} bytes -> {p}")
        break
    except Exception as e:
        print(f"[fail] {url}: {e}")
