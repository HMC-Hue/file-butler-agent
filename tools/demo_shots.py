"""生成演示数据并截取各页面（供文档与视频使用）。

用法：python tools/demo_shots.py [输出目录]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "shots"
    out_dir.mkdir(parents=True, exist_ok=True)

    from PIL import ImageGrab

    from app import demo, scanner
    from app.agent import rule_based_plan
    from app.executor import Executor
    from app.ui.app import App

    # --- 准备演示数据 ---
    demo_root = demo.create_demo_folder(ROOT / "示例文件夹")
    print(f"示例文件夹：{demo_root}")

    app = App()
    app.root.geometry("1180x760+60+40")
    app.db.add_root(str(demo_root), "示例文件夹")
    result = scanner.rescan(app.db)
    print(f"扫描完成：{result['files']} 个文件")

    app.root.update()
    time.sleep(0.3)

    shots: list[tuple[str, str]] = []

    def snap(name: str) -> None:
        app.root.update()
        time.sleep(0.25)
        app.root.update()
        x, y = app.root.winfo_rootx(), app.root.winfo_rooty()
        w, h = app.root.winfo_width(), app.root.winfo_height()
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        path = out_dir / f"{name}.png"
        img.save(path)
        shots.append((name, str(path)))
        print(f"  已保存 {path}")

    # 1 概览（有数据）
    app.show("overview")
    app.root.update()
    time.sleep(0.4)
    snap("01_overview")

    # 2 AI 整理：规则计划预览
    app.show("agent")
    page = app._pages["agent"]
    page.entry.delete("1.0", "end")
    page.entry.insert("1.0", "把课件按课程归档，重复的只留最新版")
    plan = rule_based_plan(app.db, "把课件按课程归档")
    task_id = app.db.create_task("把课件按课程归档，重复的只留最新版", "pending")
    app.db.replace_steps(task_id, [s.to_dict() for s in plan.steps])
    page._on_plan_ready(plan, task_id)
    app.root.update()
    time.sleep(0.4)
    snap("02_agent_plan")

    # 3 执行结果（只取前 12 步，避免演示数据被全部搬走）
    partial = type(plan)(reasoning=plan.reasoning, steps=plan.steps[:12])
    report = Executor(app.db).run(partial, task_id)
    app.db.update_task(task_id, status="done", summary=report.summary_text())
    page._on_exec_done(report)
    app.root.update()
    time.sleep(0.4)
    snap("03_agent_result")

    # 4 文件索引（重新扫描后）
    scanner.rescan(app.db)
    app.show("files")
    app.root.update()
    time.sleep(0.35)
    snap("04_files")

    # 5 操作历史
    app.show("history")
    app.root.update()
    batches = app.db.recent_batches(limit=5)
    if batches:
        app._pages["history"]._select(batches[0]["batch_id"])
    app.root.update()
    time.sleep(0.35)
    snap("05_history")

    # 6 设置
    app.show("settings")
    app.root.update()
    time.sleep(0.35)
    snap("06_settings")

    app.root.destroy()
    print(f"\n共生成 {len(shots)} 张截图，目录：{out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
