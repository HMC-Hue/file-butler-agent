"""Agent 规划器：模型用只读工具勘察，再提交一份可被用户审核的计划。

控制权划分（作品说明文档的设计项之一）：
- 由模型决定：调用哪些只读工具、如何解读文件情况、生成什么计划、何时提交。
- 由代码决定：可调用的工具集合、授权目录校验、循环上限、执行顺序与失败回滚。
- 结束条件：模型调用 submit_plan / 达到最大轮数 / 出现不可恢复错误。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from .ai_client import AIClient, AIError
from .db import Database
from . import scanner
from .output import output_dir

MAX_TOOL_TURNS = 8

SYSTEM_PROMPT = """你是「桌面文件管家」里的整理助手，运行在用户自己的电脑上，帮用户把乱掉的文件整理清楚。

工作方式（必须遵守）：
1. 先用只读工具了解真实情况：list_files 看文件、find_duplicates 找重复、get_stats 看统计。不要凭空猜测有哪些文件。
2. 想清楚之后，调用 submit_plan 提交整理计划，计划由用户审核后才执行。

硬性规则：
- 只处理授权目录内的文件；工具返回"不在授权范围"时不要重试同一个路径。
- 删除一律用 trash_file（移到回收站，可恢复），永远不要直接删除。
- 每个步骤都要能独立执行，目标路径写完整。
- 用户指令含糊时，选最保守的方案，并在 reasoning 里说明你的假设。
- 工具调用不要超过 6 次，然后必须提交计划；确实无需改动时也要提交一个空计划并说明原因。

计划步骤可用工具：
- create_folder  参数 {"path": "完整目录路径"}
- move_file      参数 {"src": "完整文件路径", "dst_dir": "目标目录路径"}
- rename_file    参数 {"src": "完整文件路径", "new_name": "新文件名（含扩展名）"}
- trash_file     参数 {"path": "完整文件路径"}（移入回收站，可恢复）

输出要求：submit_plan 的 reasoning 用中文，一两句话说清你打算怎么做、为什么这么做。"""

TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "列出已索引的文件，可按分类或扩展名过滤。用于了解某个目录或某类文件的情况。",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "按分类过滤，如 文档/图片/视频/压缩包/代码"},
                    "ext": {"type": "string", "description": "按扩展名过滤，如 pdf、docx"},
                    "folder_keyword": {"type": "string", "description": "目录路径包含的关键词"},
                    "limit": {"type": "integer", "description": "最多返回条数，默认 60"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_duplicates",
            "description": "找出内容完全相同的文件组，用于判断哪些是重复文件。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_stats",
            "description": "查看文件总数、总大小、按分类与扩展名的分布。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_plan",
            "description": "提交整理计划供用户审核。这是你的最终输出，调用后规划结束。",
            "parameters": {
                "type": "object",
                "properties": {
                    "reasoning": {"type": "string", "description": "一两句话说明整理思路与依据"},
                    "steps": {
                        "type": "array",
                        "description": "按顺序执行的步骤；无需改动时给空数组",
                        "items": {
                            "type": "object",
                            "properties": {
                                "tool": {
                                    "type": "string",
                                    "enum": ["create_folder", "move_file", "rename_file", "trash_file"],
                                },
                                "args": {"type": "object", "description": "该工具需要的参数"},
                                "why": {"type": "string", "description": "这一步做什么，一句话"},
                            },
                            "required": ["tool", "args"],
                        },
                    },
                },
                "required": ["reasoning", "steps"],
            },
        },
    },
]


@dataclass
class PlanStep:
    tool: str
    args: dict[str, Any]
    why: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"tool": self.tool, "args": self.args, "why": self.why}


@dataclass
class Plan:
    reasoning: str
    steps: list[PlanStep] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.steps


class Planner:
    def __init__(self, db: Database, client: AIClient,
                 on_progress: Callable[[str], None] | None = None):
        self.db = db
        self.client = client
        self.on_progress = on_progress
        self.trace: list[str] = []

    def _notify(self, text: str) -> None:
        self.trace.append(text)
        if self.on_progress:
            try:
                self.on_progress(text)
            except Exception:  # noqa: BLE001
                pass

    # ---------- 只读工具 ----------
    def _tool_list_files(self, args: dict) -> dict:
        files = self.db.list_files(limit=int(args.get("limit", 60)))
        category = (args.get("category") or "").strip()
        ext = (args.get("ext") or "").strip().lower().lstrip(".")
        keyword = (args.get("folder_keyword") or "").strip()
        out = []
        for f in files:
            if category and f["category"] != category:
                continue
            if ext and f["ext"] != ext:
                continue
            if keyword and keyword.lower() not in str(f["path"]).lower():
                continue
            out.append({
                "name": f["name"], "path": f["path"], "size": f["size"],
                "category": f["category"],
                "modified": scanner.time.strftime("%Y-%m-%d", scanner.time.localtime(f["mtime"])),
            })
        limit = int(args.get("limit", 60))
        return {"count": len(out), "files": out[:limit],
                "note": "数据来自最近一次扫描" if out else "没有符合条件的文件，建议先重新扫描"}

    def _tool_find_duplicates(self, _args: dict) -> dict:
        groups = self.db.duplicate_groups()
        slim = [{
            "files": [{"name": f["name"], "path": f["path"],
                       "modified": scanner.time.strftime("%Y-%m-%d",
                                                         scanner.time.localtime(f["mtime"]))}
                      for f in g["files"]],
            "count": g["count"],
        } for g in groups[:10]]
        return {"groups": slim, "total_groups": len(groups)}

    def _tool_get_stats(self, _args: dict) -> dict:
        return self.db.stats()

    # ---------- 主循环 ----------
    def plan(self, instruction: str) -> Plan:
        roots = self.db.root_paths()
        inventory = scanner.build_inventory(self.db)
        destination = output_dir(self.db, create=False)
        user_content = (
            f"用户指令：{instruction}\n\n"
            f"授权目录（源文件位置）：{chr(10).join(roots) if roots else '（尚未添加授权目录）'}\n\n"
            f"整理输出目录：{destination if destination else '（尚未设置）'}\n"
            "所有新建的归档文件夹都必须放在整理输出目录下；源文件只从授权目录读取。\n\n"
            f"当前文件清单（最多显示 400 条）：\n{inventory}"
        )
        messages: list[dict] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]
        self._notify("正在读取文件情况…")

        for turn in range(MAX_TOOL_TURNS):
            msg = self.client.chat(messages, tools=TOOLS)
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                content = (msg.get("content") or "").strip()
                if content:
                    self._notify("模型给出说明，未提交计划")
                messages.append({"role": "user",
                                 "content": "请调用 submit_plan 提交整理计划（如需改动就给步骤，无需改动给空数组）。"})
                continue

            messages.append({"role": "assistant", "content": msg.get("content") or "",
                             "tool_calls": tool_calls})
            for call in tool_calls:
                name = call.get("function", {}).get("name", "")
                raw_args = call.get("function", {}).get("arguments") or "{}"
                try:
                    args = json.loads(raw_args)
                except json.JSONDecodeError:
                    args = {}

                if name == "submit_plan":
                    return self._build_plan(args)

                handler = {
                    "list_files": self._tool_list_files,
                    "find_duplicates": self._tool_find_duplicates,
                    "get_stats": self._tool_get_stats,
                }.get(name)
                if handler is None:
                    result: dict = {"error": f"没有名为 {name} 的工具"}
                else:
                    self._notify(f"正在查询：{self._describe_tool(name, args)}")
                    try:
                        result = handler(args)
                    except Exception as exc:  # noqa: BLE001
                        result = {"error": f"工具执行失败：{exc}"}
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "content": json.dumps(result, ensure_ascii=False)[:8000],
                })

        raise AIError("AI 想得太久了，没能给出计划。可以把要求说得更具体一些再试。",
                      kind="loop_limit")

    @staticmethod
    def _describe_tool(name: str, args: dict) -> str:
        if name == "list_files":
            bits = [str(v) for v in args.values() if v]
            return "、".join(bits) if bits else "全部文件"
        if name == "find_duplicates":
            return "重复文件"
        if name == "get_stats":
            return "分类统计"
        return name

    def _build_plan(self, args: dict) -> Plan:
        reasoning = (args.get("reasoning") or "").strip() or "按文件类型归档"
        steps: list[PlanStep] = []
        for raw in args.get("steps") or []:
            tool = (raw.get("tool") or "").strip()
            if tool not in {"create_folder", "move_file", "rename_file", "trash_file"}:
                continue
            step_args = raw.get("args") or {}
            if not isinstance(step_args, dict):
                continue
            steps.append(PlanStep(tool=tool, args=step_args,
                                  why=(raw.get("why") or "").strip()))
        self._notify(f"计划已生成，共 {len(steps)} 步")
        return Plan(reasoning=reasoning, steps=steps, trace=list(self.trace))


# ---------- 离线规则模式（没有 API Key 或断网时的降级方案） ----------
def rule_based_plan(db: Database, instruction: str) -> Plan:
    """不依赖模型的按类型归档，保证应用在无网络时仍能完成基本整理。"""
    files = db.list_files(limit=500)
    rules = db.rules_map()
    steps: list[PlanStep] = []
    by_cat: dict[str, list[dict]] = {}
    for f in files:
        by_cat.setdefault(f["category"], []).append(f)
    base_path = output_dir(db, create=False)
    base = str(base_path) if base_path else ""
    created: set[str] = set()
    for cat, items in by_cat.items():
        if cat == "其他" or not items or not base:
            continue
        target = f"{base}\\{cat}"
        if target not in created:
            steps.append(PlanStep("create_folder", {"path": target}, f"建立「{cat}」文件夹"))
            created.add(target)
        for f in items:
            parent = str(f["path"]).rsplit("\\", 1)[0]
            if parent.lower() == target.lower():
                continue
            steps.append(PlanStep("move_file",
                                  {"src": f["path"], "dst_dir": target},
                                  f"把 {f['name']} 归入「{cat}」"))
    return Plan(reasoning=f"按文件类型归档，共 {len(steps)} 步（规则模式，未使用模型）",
                steps=steps, trace=["规则模式：按扩展名分类"])
