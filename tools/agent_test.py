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
from app.agent import Planner  # noqa: E402
from app.db import Database  # noqa: E402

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
    db.close()
    print("[ok] 空 Key 错误提示")
    print("[ok] Agent 只读勘察 → submit_plan 闭环")
    print("[ok] 标签添加、查询、移除")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
