"""
Execute TaskGraph waves (parallel within a wave, sequential across waves).
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import AsyncIterator, List

from app.agents.reasoning.aggregator import aggregate_reply, line_for_result
from app.agents.reasoning.task_graph import PlannedTask, TaskGraph, TaskRunResult
from app.agents.reasoning.task_status import status_for_task
from app.agents.tools.executor import ToolExecutionError, execute_tool
from app.events.ui_emit import emit_ui_status_runtime

logger = logging.getLogger(__name__)


@dataclass
class StreamChunk:
    kind: str  # "status" | "result"
    text: str
    results: List[TaskRunResult] = field(default_factory=list)


def _run_one(task: PlannedTask) -> TaskRunResult:
    try:
        raw = execute_tool(task.tool, task.arguments)
    except ToolExecutionError as exc:
        return TaskRunResult(
            task_id=task.id,
            tool=task.tool,
            ok=False,
            error=str(exc),
            raw_json=json.dumps({"ok": False, "error": str(exc)}),
        )
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = {}
    ok = bool(payload.get("ok"))
    return TaskRunResult(
        task_id=task.id,
        tool=task.tool,
        ok=ok,
        detail=str(payload.get("detail") or payload.get("summary") or ""),
        error=str(payload.get("error") or ""),
        raw_json=raw,
    )


async def _run_wave(wave: List[PlannedTask]) -> List[TaskRunResult]:
    if len(wave) == 1:
        return [await asyncio.to_thread(_run_one, wave[0])]
    return list(await asyncio.gather(*[asyncio.to_thread(_run_one, t) for t in wave]))


async def execute_graph(graph: TaskGraph) -> List[TaskRunResult]:
    results: List[TaskRunResult] = []
    for wave in graph.execution_waves():
        for task in wave:
            await emit_ui_status_runtime(status_for_task(task), phase="working")
        wave_results = await _run_wave(wave)
        results.extend(wave_results)
        by_id = {r.task_id: r for r in wave_results}
        for task in wave:
            run = by_id.get(task.id)
            if run is None:
                continue
            await emit_ui_status_runtime(
                line_for_result(task, run),
                phase="idle" if run.ok else "error",
            )
        logger.info(
            "task_wave_done count=%s ok=%s",
            len(wave),
            sum(1 for r in wave_results if r.ok),
        )
    return results


async def execute_graph_streaming(graph: TaskGraph) -> AsyncIterator[StreamChunk]:
    """Yield status before each task, then one aggregated result at the end."""
    results: List[TaskRunResult] = []
    for wave in graph.execution_waves():
        for task in wave:
            line = status_for_task(task)
            await emit_ui_status_runtime(line, phase="working")
            yield StreamChunk(kind="status", text=line)
        wave_results = await _run_wave(wave)
        results.extend(wave_results)
        by_id = {r.task_id: r for r in wave_results}
        for task in wave:
            run = by_id.get(task.id)
            if run is None:
                continue
            await emit_ui_status_runtime(
                line_for_result(task, run),
                phase="idle" if run.ok else "error",
            )
        logger.info(
            "task_wave_done count=%s ok=%s",
            len(wave),
            sum(1 for r in wave_results if r.ok),
        )
    reply = aggregate_reply(graph.tasks, results)
    if reply.strip():
        yield StreamChunk(kind="result", text=reply, results=results)
