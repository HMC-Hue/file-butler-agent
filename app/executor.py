"""执行器：按计划操作本地文件，记录每一步用于撤销；失败不中断整体流程。"""
from __future__ import annotations

import os
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .db import Database
from . import paths, security
from .agent import Plan, PlanStep
from .output import execution_roots


@dataclass
class StepResult:
    index: int
    tool: str
    ok: bool
    message: str
    detail: str = ""


@dataclass
class ExecReport:
    batch_id: str
    results: list[StepResult] = field(default_factory=list)

    @property
    def ok_count(self) -> int:
        return sum(1 for r in self.results if r.ok)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if not r.ok)

    def summary_text(self) -> str:
        return f"共 {len(self.results)} 步：成功 {self.ok_count} 步，失败 {self.fail_count} 步"


class Executor:
    def __init__(self, db: Database):
        self.db = db

    def run(self, plan: Plan, task_id: int | None = None,
            on_step=None) -> ExecReport:
        batch_id = time.strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:6]
        report = ExecReport(batch_id=batch_id)
        roots = execution_roots(self.db)
        trash_enabled = self.db.get_setting("trash_enabled", "1") == "1"

        for i, step in enumerate(plan.steps):
            if on_step:
                try:
                    on_step(i, step)
                except Exception:  # noqa: BLE001
                    pass
            try:
                result = self._run_step(step, batch_id, task_id, roots, trash_enabled)
            except security.PathDenied as exc:
                result = StepResult(i, step.tool, False, "已跳过：不在授权范围内", str(exc))
            except Exception as exc:  # noqa: BLE001
                result = StepResult(i, step.tool, False, f"失败：{type(exc).__name__}", str(exc))
            report.results.append(result)
            self._sync_step(task_id, i, result)
        return report

    # ---------- 单步执行 ----------
    def _run_step(self, step: PlanStep, batch_id: str, task_id: int | None,
                  roots: list[str], trash_enabled: bool) -> StepResult:
        tool, args = step.tool, step.args
        if tool == "create_folder":
            return self._create_folder(args, batch_id, task_id, roots)
        if tool == "move_file":
            return self._move_file(args, batch_id, task_id, roots)
        if tool == "rename_file":
            return self._rename_file(args, batch_id, task_id, roots)
        if tool == "trash_file":
            return self._trash_file(args, batch_id, task_id, roots, trash_enabled)
        return StepResult(-1, tool, False, "未知操作", f"不支持的工具 {tool}")

    def _create_folder(self, args: dict, batch_id: str, task_id: int | None,
                       roots: list[str]) -> StepResult:
        raw = args.get("path") or ""
        target = security.assert_allowed(raw, roots)
        if target.exists():
            return StepResult(0, "create_folder", True, "文件夹已存在，跳过", str(target))
        target.mkdir(parents=True, exist_ok=True)
        self.db.log_operation(batch_id, task_id, "create_folder", "", str(target))
        return StepResult(0, "create_folder", True, "已创建文件夹", str(target))

    def _move_file(self, args: dict, batch_id: str, task_id: int | None,
                   roots: list[str]) -> StepResult:
        src = security.assert_allowed(args.get("src") or "", roots)
        dst_dir = security.assert_allowed(args.get("dst_dir") or "", roots)
        if not src.exists():
            return StepResult(0, "move_file", False, "源文件不存在，跳过", str(src))
        if src.is_dir():
            return StepResult(0, "move_file", False, "不支持移动文件夹", str(src))
        dst_dir.mkdir(parents=True, exist_ok=True)
        target = security.unique_path(dst_dir / src.name)
        if target.resolve() == src.resolve():
            return StepResult(0, "move_file", True, "已在目标位置，跳过", str(src))
        shutil.move(str(src), str(target))
        self.db.log_operation(batch_id, task_id, "move_file", str(src), str(target))
        return StepResult(0, "move_file", True, "已移动", f"{src.name} → {dst_dir}")

    def _rename_file(self, args: dict, batch_id: str, task_id: int | None,
                     roots: list[str]) -> StepResult:
        src = security.assert_allowed(args.get("src") or "", roots)
        new_name = (args.get("new_name") or "").strip()
        if not new_name or any(ch in new_name for ch in '\\/:*?"<>|'):
            return StepResult(0, "rename_file", False, "新文件名不合法", new_name)
        if not src.exists():
            return StepResult(0, "rename_file", False, "文件不存在，跳过", str(src))
        target = security.unique_path(src.parent / new_name)
        os.rename(src, target)
        self.db.log_operation(batch_id, task_id, "rename_file", str(src), str(target))
        return StepResult(0, "rename_file", True, "已重命名", f"{src.name} → {target.name}")

    def _trash_file(self, args: dict, batch_id: str, task_id: int | None,
                    roots: list[str], trash_enabled: bool) -> StepResult:
        src = security.assert_allowed(args.get("path") or "", roots)
        if not src.exists():
            return StepResult(0, "trash_file", False, "文件不存在，跳过", str(src))
        if not trash_enabled:
            return StepResult(0, "trash_file", False, "回收站已关闭，未删除", str(src))
        bucket = paths.TRASH_DIR / batch_id
        bucket.mkdir(parents=True, exist_ok=True)
        target = security.unique_path(bucket / src.name)
        shutil.move(str(src), str(target))
        self.db.log_operation(batch_id, task_id, "trash_file", str(src), str(target))
        return StepResult(0, "trash_file", True, "已移入回收站（可恢复）", src.name)

    def _sync_step(self, task_id: int | None, index: int, result: StepResult) -> None:
        """把执行结果写回数据库，供历史页展示（步骤序号从 0 开始）。"""
        if task_id is None:
            return
        try:
            steps = self.db.list_steps(task_id)
            if index < len(steps):
                self.db.set_step_status(
                    steps[index]["id"],
                    "done" if result.ok else "failed",
                    result.message,
                    result.detail,
                )
        except Exception:  # noqa: BLE001
            pass

    # ---------- 撤销 ----------
    def undo_batch(self, batch_id: str) -> ExecReport:
        ops = [o for o in self.db.list_operations(batch_id=batch_id) if o["status"] == "done"]
        report = ExecReport(batch_id=batch_id)
        for i, op in enumerate(reversed(ops)):
            try:
                msg = self._undo_one(op)
                self.db.mark_operation(op["id"], "undone")
                report.results.append(StepResult(i, op["op_type"], True, msg))
            except Exception as exc:  # noqa: BLE001
                report.results.append(StepResult(i, op["op_type"], False,
                                                 f"未能恢复：{type(exc).__name__}", str(exc)))
        return report

    def _undo_one(self, op: dict) -> str:
        kind, src, dst = op["op_type"], op["src"], op["dst"]
        if kind == "create_folder":
            folder = Path(dst)
            if folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
                return f"已移除空文件夹 {folder.name}"
            return f"文件夹 {Path(dst).name} 非空，保留"
        if kind in ("move_file", "rename_file", "trash_file"):
            src_p, dst_p = Path(src), Path(dst)
            if not dst_p.exists():
                raise FileNotFoundError(f"找不到 {dst_p}")
            src_p.parent.mkdir(parents=True, exist_ok=True)
            target = security.unique_path(src_p)
            shutil.move(str(dst_p), str(target))
            return f"已恢复 {Path(src).name}"
        raise ValueError(f"不支持撤销的操作 {kind}")
