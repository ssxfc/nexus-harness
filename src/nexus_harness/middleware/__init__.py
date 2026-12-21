"""Custom middleware shipped with nexus-harness."""

from __future__ import annotations

from nexus_harness.middleware.client_tool_search import ClientToolSearchMiddleware
from nexus_harness.middleware.conversation_mode import ConversationModeMiddleware
from nexus_harness.middleware.filesystem_guard import FilesystemGuardMiddleware
from nexus_harness.middleware.mcp_tool_error import McpToolErrorMiddleware
from nexus_harness.middleware.media_offload import MediaOffloadMiddleware
from nexus_harness.middleware.memory import MemoryMiddleware
from nexus_harness.middleware.memory_recall import RecallCandidate, get_recall_candidates
from nexus_harness.middleware.model_settings import (
    CONFIGURABLE_MAX_INPUT_TOKENS,
    CONFIGURABLE_MODEL_SETTINGS,
    ModelSettingsMiddleware,
)
from nexus_harness.middleware.native_tool_search import NativeToolSearchMiddleware
from nexus_harness.middleware.peer import PeerAgentMiddleware
from nexus_harness.middleware.pii import detect_pii
from nexus_harness.middleware.tool_search import ToolSearchMiddleware

__all__ = [
    "CONFIGURABLE_MAX_INPUT_TOKENS",
    "CONFIGURABLE_MODEL_SETTINGS",
    "ClientToolSearchMiddleware",
    "ConversationModeMiddleware",
    "FilesystemGuardMiddleware",
    "McpToolErrorMiddleware",
    "MediaOffloadMiddleware",
    "MemoryMiddleware",
    "ModelSettingsMiddleware",
    "NativeToolSearchMiddleware",
    "PeerAgentMiddleware",
    "RecallCandidate",
    "ToolSearchMiddleware",
    "detect_pii",
    "get_recall_candidates",
]
