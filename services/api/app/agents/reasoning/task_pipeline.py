"""
P1/P2/P3 entry: plan intents → cards + session frame → execute → aggregated reply.
"""

from __future__ import annotations

import logging
from typing import Any, AsyncIterator, Dict, List, Optional, Sequence, Tuple

from app.agents.reasoning.aggregator import aggregate_reply
from app.agents.reasoning.intent_planner import plan_graph
from app.agents.reasoning.session_context import get_conversation_id
from app.agents.reasoning.session_frame import update_frame_from_results
from app.agents.reasoning.task_executor import execute_graph, execute_graph_streaming
from app.agents.reasoning.task_graph import TaskGraph, TaskRunResult
from app.agents.reasoning.turn_context import TurnContext
from app.agents.reasoning.comprehension import comprehend
from app.events.holder import get_runtime_event_bus
from app.events.ui_cards import emit_plan_cards, emit_result_cards

logger = logging.getLogger(__name__)


async def _comprehension_graph(
    user_text: str,
    *,
    messages: Sequence[Dict[str, Any]] | None = None,
) -> Tuple[Optional[TaskGraph], str]:
    return await plan_graph(user_text, messages=messages)


async def _after_graph_execution(
    graph: TaskGraph,
    results: List[TaskRunResult],
    *,
    planner: str,
) -> None:
    bus = get_runtime_event_bus()
    cid = get_conversation_id()
    clarification = graph.clarifications[0] if graph.clarifications else None
    await emit_result_cards(bus, graph.tasks, results)
    update_frame_from_results(
        cid,
        graph.tasks,
        results,
        planner=planner or graph.planner,
        clarification=clarification,
    )


async def _before_graph_execution(graph: TaskGraph) -> None:
    bus = get_runtime_event_bus()
    await emit_plan_cards(bus, graph.tasks)


async def try_comprehension_reply(
    user_text: str,
    *,
    messages: Sequence[Dict[str, Any]] | None = None,
) -> Optional[str]:
    """
    If comprehension produces a high-confidence TaskGraph, run all tasks and return reply.
    Returns None to fall back to legacy fast path / tool loop.
    """
    graph, source = await _comprehension_graph(user_text, messages=messages)
    if graph is None:
        return None
    if graph.clarifications:
        cid = get_conversation_id()
        update_frame_from_results(cid, [], [], planner=source, clarification=graph.clarifications[0])
        return graph.clarifications[0]

    await _before_graph_execution(graph)
    results = await execute_graph(graph)
    await _after_graph_execution(graph, results, planner=source)
    reply = aggregate_reply(graph.tasks, results)
    logger.info(
        "comprehension_ok planner=%s tasks=%s ok=%s",
        source,
        len(graph.tasks),
        sum(1 for r in results if r.ok),
    )
    return reply


async def stream_comprehension_reply(
    user_text: str,
    *,
    messages: Sequence[Dict[str, Any]] | None = None,
) -> AsyncIterator[str]:
    """
    Yield status lines per task wave, then the final aggregated reply.
    Used by orchestrator.stream_chat for overlay live captions (P5 U5).
    """
    graph, source = await _comprehension_graph(user_text, messages=messages)
    if graph is None:
        return

    if graph.clarifications:
        yield graph.clarifications[0]
        return

    await _before_graph_execution(graph)
    results: List[TaskRunResult] = []
    async for chunk in execute_graph_streaming(graph):
        if chunk.kind == "status":
            yield chunk.text + "\n"
        elif chunk.kind == "result":
            results = list(chunk.results)
            yield chunk.text

    if results:
        await _after_graph_execution(graph, results, planner=source)


async def preview_graph(
    user_text: str,
    *,
    messages: Sequence[Dict[str, Any]] | None = None,
) -> Tuple[TaskGraph, str]:
    """Debug / UI: show planned tasks without executing. Returns (graph, planner source)."""
    graph, source = await plan_graph(user_text, messages=messages)
    if graph is not None:
        return graph, source
    context = TurnContext.from_messages(
        messages or (),
        current_text=user_text,
        conversation_id=get_conversation_id(),
    )
    empty = comprehend(user_text, context=context)
    return empty, "rules" if not empty.is_empty else "none"
