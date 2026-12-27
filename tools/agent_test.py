"""Agent 与标签回归测试（使用模拟模型，不消耗 API 额度）。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import paths  # noqa: E402
from app.ai_client import AIClient, AIError  # noqa: E402
from app.agent import Planner, rule_based_plan  # noqa: E402
from app.output import execution_roots, output_dir  # noqa: E402
from app.db import Database  # noqa: E402
from app.executor import Executor  # noqa: E402

TEST_DIR = ROOT / ".tmp_test" / f"agent_{int(time.time())}"
TEST_DIR.mkdir(parents=True, exist_ok=True)
paths.DATA_DIR = TEST_DIR
paths.DB_PATH = TEST_DIR / "agent.db"
paths.TRASH_DIR = TEST_DIR / "trash"
paths.LOG_DIR = TEST_DIR / "logs"
paths.ensure_dirs()


class FakeClient:
    """第一轮要求查文件，第二轮提交计划，覆盖工具调用闭环。"""

    def __init__(self):
        self.calls = 0

    def chat(self, messages, tools=None, **_kwargs):
        self.calls += 1
        if self.calls == 1:
            return {"content": "", "tool_calls": [{
                "id": "call_1",
                "function": {"name": "list_files", "arguments": '{"limit": 5}'},
            }]}
        args = json.dumps({
            "reasoning": "按类型归档",
            "steps": [{"tool": "create_folder",
                       "args": {"path": str(TEST_DIR / "docs")},
                       "why": "建立文档目录"}],
        }, ensure_ascii=False)
        return {"content": "", "tool_calls": [{
            "id": "call_2",
            "function": {"name": "submit_plan", "arguments": args},
        }]}


def main() -> int:
    db = Database()
    root_id = db.add_root(str(TEST_DIR))
    sample = TEST_DIR / "a.txt"
    sample.write_text("hello", encoding="utf-8")
    db.upsert_file(root_id, str(sample), "a.txt", "txt", 5, time.time(), "文档", "abc")

    try:
        AIClient("").chat([{"role": "user", "content": "hi"}])
        raise AssertionError("空 Key 应当报错")
    except AIError as exc:
        assert exc.kind == "no_key"

    plan = Planner(db, FakeClient()).plan("整理一下")
    assert len(plan.steps) == 1
    assert plan.steps[0].tool == "create_folder"
    assert plan.steps[0].args["path"].endswith("docs")

    tag_id = db.add_tag("重要")
    db.tag_file(str(sample), tag_id)
    assert db.files_by_tag(tag_id) == [str(sample)]
    assert db.file_tags(str(sample))[0]["name"] == "重要"
    db.untag_file(str(sample), tag_id)
    assert db.files_by_tag(tag_id) == []

    # 桌面输出模式：计划必须指向桌面，执行器也必须允许该目标目录
    db.set_setting("output_desktop", "1")
    desktop_plan = rule_based_plan(db, "按类型归档")
    target = output_dir(db, create=False)
    assert target is not None
    assert desktop_plan.steps, "桌面输出计划为空"
    for step in desktop_plan.steps:
        if step.tool == "create_folder":
            assert step.args["path"].startswith(str(target)), step.args
    assert str(target) in execution_roots(db)
    report = Executor(db).run(desktop_plan)
    assert report.fail_count == 0, report.summary_text()
    moved = target / "文档" / sample.name
    assert moved.exists(), f"桌面结果不存在：{moved}"
    undo = Executor(db).undo_batch(report.batch_id)
    assert undo.fail_count == 0, undo.summary_text()
    assert sample.exists(), "撤销后源文件未恢复"
    db.set_setting("output_desktop", "0")
    db.close()
    print("[ok] 空 Key 错误提示")
    print("[ok] Agent 只读勘察 → submit_plan 闭环")
    print("[ok] 标签添加、查询、移除")
    print("[ok] 桌面输出、实际执行与撤销")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
