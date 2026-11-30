"""Agentic chat capability."""

from __future__ import annotations

from learndeca.agents.chat.agentic_pipeline import AgenticChatPipeline
from learndeca.core.capability_protocol import TurnCapability
from learndeca.core.context import UnifiedContext
from learndeca.runtime.bootstrap.builtin_capabilities import builtin_capability_manifest
from learndeca.runtime.stream_bus import StreamBus


class ChatCapability(TurnCapability):
    manifest = builtin_capability_manifest("chat")

    async def run(self, context: UnifiedContext, stream: StreamBus) -> None:
        pipeline = AgenticChatPipeline(language=context.language)
        await pipeline.run(context, stream)
