"""
Orchestrator agent — coordinates chat + memory recall + event publishing.

WHY: HTTP routers stay thin; multi-step flows (memory → model → persistence)
live here so you can evolve toward true multi-agent graphs incrementally.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, AsyncIterator, Dict, List, Optional

from app.agents.automation_agent import AutomationAgent
from app.agents.base import BaseAgent
from app.agents.chat_agent import ChatAgent
from app.agents.memory_agent import MemoryAgent
from app.agents.specialist_automation import AutomationRoleAgent
from app.agents.specialist_files import FileIntelligenceStubAgent
from app.agents.specialist_memory import MemoryRoleAgent
from app.agents.specialist_research import ResearchStubAgent
from app.agents.specialist_system import SystemContextStubAgent
from app.agents.specialist_workflow import WorkflowStubAgent
from app.agents.voice_agent import VoiceAgent
from app.connectors.factory import get_llm_connector
from app.events import types as event_types
from app.events.bus import EventBus
from app.agents.reasoning.fast_path import (
    is_action_request,
    is_trivial_message,
    meta_instant_reply,
    trivial_instant_reply,
)
from app.services.chat_model_router import select_chat_model
from app.services.live_glance import unclear_instant_reply
from app.services.live_glance import try_live_info_reply
from app.agents.reasoning.turn_engine import ReasoningTurnEngine
from app.agents.tools.agent_loop import AgentToolLoop
from app.agents.reasoning.task_pipeline import stream_comprehension_reply, try_comprehension_reply
from app.agents.tools.fast_actions import extract_raw_user_text, try_fast_macos_reply
from app.core.config import get_settings
from app.integrations.openhuman.tokenjuice import compact_for_llm
from app.services.langchain_pipeline import build_memory_snippets_runnable

logger = logging.getLogger(__name__)


class OrchestratorAgent:
    """Top-level coordinator created once per process (`app.state.orchestrator`)."""

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self.llm = get_llm_connector()
        self.chat = ChatAgent(self.llm)
        self.memory = MemoryAgent()
        self.voice = VoiceAgent()
        self.automation = AutomationAgent()
        self._memory_runnable = build_memory_snippets_runnable()
        self._reasoning = ReasoningTurnEngine()
        self._tool_loop = AgentToolLoop(bus)
        self.specialists: List[BaseAgent] = [
            MemoryRoleAgent(self.memory),
            AutomationRoleAgent(self.automation),
            WorkflowStubAgent(),
            ResearchStubAgent(),
            FileIntelligenceStubAgent(),
            SystemContextStubAgent(),
        ]
        self._wire_debug_taps()
        self._wire_specialist_fanout()

    def _wire_debug_taps(self) -> None:
        """Subscribe lightweight loggers so beginners can see the bus working."""

        async def log_chat(_evt: str, payload: Dict[str, Any]) -> None:
            logger.debug("bus chat evt payload=%s", payload)

        self.bus.subscribe(event_types.CHAT_REQUESTED, log_chat)

    def _wire_specialist_fanout(self) -> None:
        """Fan-out chat lifecycle signals to roadmap specialist agents (mostly stubs today)."""

        async def fanout(event_type: str, payload: Dict[str, Any]) -> None:
            for agent in self.specialists:
                try:
                    await agent.on_event(event_type, payload)
                except Exception:  # noqa: BLE001 — specialists must not break chat
                    logger.exception("specialist_failed agent=%s event=%s", agent.name, event_type)

        self.bus.subscribe(event_types.CHAT_REQUESTED, fanout)
        self.bus.subscribe(event_types.CHAT_COMPLETED, fanout)
        self.bus.subscribe(event_types.OBSERVATION_LOGGED, fanout)
        self.bus.subscribe(event_types.WORKFLOW_SUGGESTION_ACCEPTED, fanout)

    def _prepare_messages(self, messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """OpenHuman-style turn prep: system prompt + per-turn memory/intent on user message."""
        if get_settings().omniboard_reasoning_enabled:
            return self._reasoning.prepare(messages)
        return self._legacy_augment_messages(messages)

    def _legacy_augment_messages(self, messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """Legacy path: prepend memory snippets as extra system text."""
        if not messages:
            return messages
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        if not last_user:
            return messages
        try:
            snippets = self._memory_runnable.invoke(last_user)
        except Exception:  # noqa: BLE001
            logger.exception("memory_snippet_augment_failed")
            snippets = ""
        if not snippets:
            return messages
        if get_settings().omniboard_openhuman_compact_context:
            snippets = compact_for_llm(snippets)
        system_preface = {
            "role": "system",
            "content": "Relevant local memory snippets:\n" + snippets,
        }
        if messages and messages[0].get("role") == "system":
            merged = {
                "role": "system",
                "content": messages[0]["content"] + "\n\n" + system_preface["content"],
            }
            return [merged, *messages[1:]]
        return [system_preface, *messages]

    def _last_user_raw(self, messages: List[Dict[str, str]]) -> str:
        last_user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        return extract_raw_user_text(last_user)

    def _last_user_excerpt(self, messages: List[Dict[str, str]], limit: int = 500) -> str:
        return self._last_user_raw(messages)[:limit]

    def _use_tool_loop(self, messages: List[Dict[str, str]]) -> bool:
        if not get_settings().omniboard_agent_tools_enabled:
            return False
        last_user = self._last_user_raw(messages)
        if is_action_request(last_user):
            return True
        if is_trivial_message(last_user):
            return False
        return True

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str],
    ) -> AsyncIterator[str]:
        excerpt = self._last_user_excerpt(messages)
        await self.bus.publish(event_types.CHAT_REQUESTED, {"messages": len(messages), "last_user_excerpt": excerpt})

        parts: list[str] = []
        raw_user = self._last_user_raw(messages)
        chitchat = trivial_instant_reply(raw_user)
        if chitchat is not None:
            parts.append(chitchat)
            yield chitchat
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {
                    "ok": True,
                    "chars": len(chitchat),
                    "last_user_excerpt": excerpt,
                    "trivial_instant": True,
                },
            )
            return

        meta = meta_instant_reply(raw_user)
        if meta is not None:
            parts.append(meta)
            yield meta
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {
                    "ok": True,
                    "chars": len(meta),
                    "last_user_excerpt": excerpt,
                    "meta_instant": True,
                },
            )
            return

        live = await try_live_info_reply(raw_user)
        if live is not None:
            parts.append(live)
            yield live
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {
                    "ok": True,
                    "chars": len(live),
                    "last_user_excerpt": excerpt,
                    "live_info": True,
                },
            )
            return

        unclear = unclear_instant_reply(raw_user)
        if unclear is not None:
            parts.append(unclear)
            yield unclear
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {
                    "ok": True,
                    "chars": len(unclear),
                    "last_user_excerpt": excerpt,
                    "unclear_input": True,
                },
            )
            return

        if get_settings().omniboard_agent_tools_enabled and is_action_request(raw_user):
            streamed = False
            async for piece in stream_comprehension_reply(raw_user, messages=messages):
                streamed = True
                parts.append(piece)
                yield piece
            if streamed:
                full = "".join(parts)
                await self.bus.publish(
                    event_types.CHAT_COMPLETED,
                    {
                        "ok": True,
                        "chars": len(full),
                        "last_user_excerpt": excerpt,
                        "comprehension": True,
                    },
                )
                return
            instant = await asyncio.to_thread(try_fast_macos_reply, raw_user)
            if instant is not None:
                parts.append(instant)
                yield instant
                await self.bus.publish(
                    event_types.CHAT_COMPLETED,
                    {"ok": True, "chars": len(instant), "last_user_excerpt": excerpt, "fast_action": True},
                )
                return
        augmented = await asyncio.to_thread(self._prepare_messages, messages)
        routed_model = select_chat_model(raw_user, model)
        if self._use_tool_loop(messages):
            async for piece in self._tool_loop.stream_with_tools(messages, model=routed_model or model):
                parts.append(piece)
                yield piece
        else:
            async for piece in self.chat.stream(augmented, routed_model or model):
                parts.append(piece)
                yield piece
        full = "".join(parts)
        await self.bus.publish(
            event_types.CHAT_COMPLETED,
            {"ok": True, "chars": len(full), "last_user_excerpt": excerpt},
        )

    async def complete_chat(
        self,
        messages: List[Dict[str, str]],
        *,
        model: Optional[str],
    ) -> str:
        excerpt = self._last_user_excerpt(messages)
        await self.bus.publish(event_types.CHAT_REQUESTED, {"messages": len(messages), "last_user_excerpt": excerpt})

        raw_user = self._last_user_raw(messages)
        chitchat = trivial_instant_reply(raw_user)
        if chitchat is not None:
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {
                    "ok": True,
                    "chars": len(chitchat),
                    "last_user_excerpt": excerpt,
                    "trivial_instant": True,
                },
            )
            return chitchat

        meta = meta_instant_reply(raw_user)
        if meta is not None:
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {
                    "ok": True,
                    "chars": len(meta),
                    "last_user_excerpt": excerpt,
                    "meta_instant": True,
                },
            )
            return meta

        live = await try_live_info_reply(raw_user)
        if live is not None:
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {"ok": True, "chars": len(live), "last_user_excerpt": excerpt, "live_info": True},
            )
            return live

        unclear = unclear_instant_reply(raw_user)
        if unclear is not None:
            await self.bus.publish(
                event_types.CHAT_COMPLETED,
                {
                    "ok": True,
                    "chars": len(unclear),
                    "last_user_excerpt": excerpt,
                    "unclear_input": True,
                },
            )
            return unclear

        if get_settings().omniboard_agent_tools_enabled:
            comprehension_reply = await try_comprehension_reply(raw_user, messages=messages)
            if comprehension_reply is not None:
                await self.bus.publish(
                    event_types.CHAT_COMPLETED,
                    {
                        "ok": True,
                        "chars": len(comprehension_reply),
                        "last_user_excerpt": excerpt,
                        "comprehension": True,
                    },
                )
                return comprehension_reply

        augmented = await asyncio.to_thread(self._prepare_messages, messages)
        text = await self.chat.complete(augmented, model)
        await self.bus.publish(
            event_types.CHAT_COMPLETED,
            {"ok": True, "chars": len(text), "last_user_excerpt": excerpt},
        )
        return text
