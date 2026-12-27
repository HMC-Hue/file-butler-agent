"""为录屏准备全新的示例目录和空结果目录，保留旧数据。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.demo import create_demo_folder
from app.db import Database
from app import scanner


def unique_backup(path: Path) -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    return path.with_name(f"{path.name}_旧_{stamp}")


def main() -> None:
    desktop = Path.home() / "Desktop"
    sample = desktop / "文件管家示例_录制"
    if sample.exists():
        backup = unique_backup(sample)
        sample.rename(backup)
        print(f"旧录制示例已保留到：{backup}")
    sample = create_demo_folder(sample)

    output = desktop / "文件管家整理结果"
    if output.exists():
        backup = unique_backup(output)
        output.rename(backup)
        print(f"旧整理结果已保留到：{backup}")
    output.mkdir(parents=True, exist_ok=True)

    db = Database()
    # 只移除示例目录的授权与索引记录，不删除任何真实文件。
    for root in db.list_roots():
        if "示例" in root["path"] or "示例" in root.get("label", ""):
            db.remove_root(root["id"])
    db.add_root(str(sample), "录屏专用示例")
    db.set_setting("output_desktop", "1")
    result = scanner.rescan(db)
    print(f"新示例目录：{sample}")
    print(f"空结果目录：{output}")
    print(f"扫描文件数：{result['files']}")
    print(f"授权目录：{db.root_paths()}")
    print(f"Key 已保存：{bool(db.get_setting('api_key', '').strip())}")
    print(f"结果目录当前文件数：{len(list(output.rglob('*')))}")
    db.close()


if __name__ == "__main__":
    main()
