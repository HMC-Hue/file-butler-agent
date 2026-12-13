"""下载热门文件管理工具的界面截图。"""
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "refs"
OUT.mkdir(parents=True, exist_ok=True)

IMAGES = [
    ("pulse_hero", "https://raw.githubusercontent.com/jimmgreen/pulse/main/docs/images/1.0.59/hero.png"),
    ("pulse_preview", "https://raw.githubusercontent.com/jimmgreen/pulse/main/docs/images/1.0.59/preview.png"),
    ("pulse_photowall", "https://raw.githubusercontent.com/jimmgreen/pulse/main/docs/images/1.0.59/photo-wall.png"),
]

for name, url in IMAGES:
    try:
        data = urllib.request.urlopen(url, timeout=30).read()
        p = OUT / f"{name}.png"
        p.write_bytes(data)
        print(f"[ok] {name}: {len(data)} bytes")
    except Exception as e:
        print(f"[fail] {name}: {e}")
