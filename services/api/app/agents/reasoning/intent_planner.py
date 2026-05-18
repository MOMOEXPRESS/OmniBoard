"""
Phase 2 planner — rules first (P1), LLM JSON intents when hybrid/llm mode needs it.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Sequence, Tuple

from app.agents.reasoning.comprehension import comprehend, should_run_deterministic
from app.agents.reasoning.intent_llm import classify_intents_llm
from app.agents.reasoning.intent_to_graph import intent_plan_to_graph
from app.agents.reasoning.task_graph import TaskGraph
from app.agents.reasoning.session_context import get_conversation_id
from app.agents.reasoning.turn_context import TurnContext
from app.core.config import get_settings

logger = logging.getLogger(__name__)

PlannerSource = str  # "rules" | "llm" | "none"


def _comprehension_mode() -> str:
    return (get_settings().omniboard_comprehension_mode or "hybrid").strip().lower()


async def plan_graph(
    user_text: str,
    *,
    messages: Sequence[Dict[str, Any]] | None = None,
) -> Tuple[Optional[TaskGraph], PlannerSource]:
    """
    Build a TaskGraph using rules, LLM intents, or hybrid (default).
    Returns (graph, source) where source is rules | llm | none.
    """
    settings = get_settings()
    if not settings.omniboard_comprehension_enabled or not settings.omniboard_agent_tools_enabled:
        return None, "none"

    mode = _comprehension_mode()
    context = TurnContext.from_messages(
        messages or (),
        current_text=user_text,
        conversation_id=get_conversation_id(),
    )
    min_conf = settings.omniboard_comprehension_min_confidence

    rules_graph: TaskGraph | None = None
    if mode in {"rules", "hybrid"}:
        g = comprehend(user_text, context=context)
        g.planner = "rules"
        if not g.is_empty:
            rules_graph = g
            if mode == "rules" and should_run_deterministic(g, min_confidence=min_conf):
                return g, "rules"
            if mode == "rules":
                logger.info("comprehension_rules_below_threshold min=%s", g.min_confidence)
                return None, "none"

    if mode == "rules":
        if rules_graph and should_run_deterministic(rules_graph, min_confidence=min_conf):
            return rules_graph, "rules"
        return None, "none"

    if mode in {"hybrid", "llm"}:
        if mode == "hybrid" and rules_graph and should_run_deterministic(
            rules_graph, min_confidence=min_conf
        ):
            return rules_graph, "rules"

        plan = await classify_intents_llm(user_text, context=context)
        if plan is not None:
            if plan.clarification and not plan.intents:
                g = TaskGraph(tasks=[], raw_text=user_text, clarifications=[plan.clarification], planner="llm")
                return g, "llm"
            if plan.intents:
                llm_graph = intent_plan_to_graph(plan, raw_text=user_text, context=context)
                if not llm_graph.is_empty and should_run_deterministic(
                    llm_graph, min_confidence=min_conf
                ):
                    logger.info("comprehension_llm_ok tasks=%s min=%s", len(llm_graph.tasks), llm_graph.min_confidence)
                    return llm_graph, "llm"
                logger.info(
                    "comprehension_llm_below_threshold tasks=%s min=%s",
                    len(llm_graph.tasks),
                    llm_graph.min_confidence,
                )

        if mode == "hybrid" and rules_graph and not rules_graph.is_empty:
            logger.info("comprehension_hybrid_fallback_rules min=%s", rules_graph.min_confidence)
            return rules_graph, "rules"

    return None, "none"
