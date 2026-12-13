"""抓取热门文件管理器的界面截图。"""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "refs"
OUT.mkdir(parents=True, exist_ok=True)

# 几个有代表性的文件管理器界面截图
IMAGES = [
    # Files (WinUI 3 现代风)
    ("files_modern", "https://raw.githubusercontent.com/files-community/Files/main/src/Files.App/Assets/Screenshots/hero.png"),
    # One Commander 官网截图
    ("onecommander", "https://one-commander.com/img/screenshot1.png"),
    # TagSpaces
    ("tagspaces", "https://www.tagspaces.org/content/v6/tagspaces-lite-demo.avif"),
]

for name, url in IMAGES:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=30).read()
        ext = "avif" if url.endswith("avif") else "png"
        p = OUT / f"{name}.{ext}"
        p.write_bytes(data)
        print(f"[ok] {name}: {len(data)} bytes -> {p}")
    except Exception as e:
        print(f"[fail] {name}: {e}")
