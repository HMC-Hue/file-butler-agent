"""冒烟测试：不启动窗口，验证数据库、扫描、规划、执行、撤销的完整链路。"""
from __future__ import annotations

import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import demo, scanner  # noqa: E402
from app.agent import rule_based_plan  # noqa: E402
from app.db import Database  # noqa: E402
from app.executor import Executor  # noqa: E402

FAILED: list[str] = []


def check(name: str, fn) -> None:
    try:
        fn()
        print(f"  [ok]   {name}")
    except Exception as exc:  # noqa: BLE001
        FAILED.append(name)
        print(f"  [FAIL] {name}: {type(exc).__name__}: {exc}")
        traceback.print_exc()


def main() -> int:
    # 放在工作区内并手动建目录：mkdtemp 产生的目录权限过窄，SQLite 打不开
    base = ROOT / ".tmp_test"
    base.mkdir(exist_ok=True)
    tmp = base / f"run_{int(time.time() * 1000) % 1000000}"
    tmp.mkdir(parents=True, exist_ok=True)
    print(f"临时目录 {tmp}")

    print("\n[1] 数据库")
    db = Database(tmp / "test.db")

    def t_settings():
        db.set_setting("api_key", "sk-test")
        assert db.get_setting("api_key") == "sk-test"
        assert db.get_setting("model") == "deepseek-chat"

    def t_rules():
        rules = db.rules_map()
        assert rules.get("pdf") == "文档", rules.get("pdf")
        assert rules.get("mp4") == "视频"

    check("设置读写", t_settings)
    check("默认归档规则", t_rules)

    print("\n[2] 示例文件夹与扫描")
    demo_root = demo.create_demo_folder(tmp / "demo")

    def t_demo():
        files = list(demo_root.rglob("*"))
        n = sum(1 for f in files if f.is_file())
        assert n >= 20, f"示例文件只有 {n} 个"

    def t_scan():
        db.add_root(str(demo_root), "示例")
        result = scanner.rescan(db)
        assert result["files"] >= 20, result
        assert db.file_count() >= 20

    check("示例文件夹生成", t_demo)
    check("扫描并入库", t_scan)

    print("\n[3] 重复检测与统计")

    def t_dups():
        groups = db.duplicate_groups()
        assert groups, "没找到重复文件"

    def t_stats():
        s = db.stats()
        assert s["total"] >= 20
        assert len(s["by_category"]) >= 3

    check("重复文件组识别", t_dups)
    check("分类统计", t_stats)

    print("\n[4] 规则模式规划 + 执行 + 撤销")
    plan_holder: dict = {}

    def t_plan():
        plan = rule_based_plan(db, "按类型归档")
        assert not plan.empty, "规则计划为空"
        plan_holder["plan"] = plan

    check("规则计划非空", t_plan)

    def t_exec():
        plan = plan_holder["plan"]
        task_id = db.create_task("测试整理", "pending")
        db.replace_steps(task_id, [s.to_dict() for s in plan.steps])
        report = Executor(db).run(plan, task_id)
        assert report.ok_count > 0, "没有任何成功步骤"
        batch = report.batch_id
        ops = db.list_operations(batch_id=batch)
        assert len(ops) > 0, "没有记录操作"
        plan_holder["batch"] = batch
        cats = {p.name for p in demo_root.iterdir() if p.is_dir()}
        assert cats, f"没有生成分类目录：{cats}"

    check("执行计划并落库", t_exec)

    def t_undo():
        report = Executor(db).undo_batch(plan_holder["batch"])
        assert report.fail_count == 0, f"撤销失败 {report.fail_count} 步"
        leftover = db.list_operations(batch_id=plan_holder["batch"])
        undone = [o for o in leftover if o["status"] == "undone"]
        assert len(undone) == len(leftover), "撤销状态没写回"

    check("撤销整批操作", t_undo)

    print("\n[5] 权限与安全")

    def t_deny():
        from app import security
        try:
            security.assert_allowed(r"C:\Windows\System32\drivers\etc\hosts",
                                    [str(demo_root)])
        except security.PathDenied:
            return
        raise AssertionError("应当拒绝系统目录")

    def t_deny2():
        from app import security
        try:
            security.assert_allowed(str(tmp / "outside.txt"), [str(demo_root)])
        except security.PathDenied:
            return
        raise AssertionError("应当拒绝授权范围外的路径")

    check("拒绝系统保护目录", t_deny)
    check("拒绝授权范围外路径", t_deny2)

    print("\n[6] UI 模块可导入（不建窗口）")

    def t_import():
        import app.ui.theme  # noqa: F401
        import app.ui.widgets  # noqa: F401
        import app.ui.app  # noqa: F401
        import app.ui.page_overview  # noqa: F401
        import app.ui.page_agent  # noqa: F401
        import app.ui.page_files  # noqa: F401
        import app.ui.page_history  # noqa: F401
        import app.ui.page_settings  # noqa: F401

    check("界面模块导入", t_import)

    db.close()
    print("\n" + "=" * 46)
    if FAILED:
        print(f"失败 {len(FAILED)} 项：{', '.join(FAILED)}")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
