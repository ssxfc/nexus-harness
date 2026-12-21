"""nexus-harness: production-grade Harness Agent on top of LangChain Deep Agents."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING

from nexus_harness._version import __version__
from nexus_harness.config import (
    HarnessAgentConfig,
    MediaGenerationConfig,
    MediaProviderConfig,
    ModelConfig,
    ProviderConfig,
)
from nexus_harness.request import ChatRequest

if TYPE_CHECKING:
    from nexus_harness.agent import HarnessAgent
    from nexus_harness.init import InitResult, init_workspace
    from nexus_harness.manager import AgentEntry, HarnessAgentManager
    from nexus_harness.mcp_client import ManagedMCPClient
    from nexus_harness.observability.logging import (
        current_log_file,
        default_log_dir,
        setup_logging,
        teardown_logging,
    )
    from nexus_harness.protocols.langgraph import AgentEventType
    from nexus_harness.providers import ModelPreset, ProviderPreset
    from nexus_harness.usage import AuxUsageEvent

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "ManagedMCPClient": ("nexus_harness.mcp_client", "ManagedMCPClient"),
    "AgentEntry": ("nexus_harness.manager", "AgentEntry"),
    "HarnessAgentManager": ("nexus_harness.manager", "HarnessAgentManager"),
    "ModelPreset": ("nexus_harness.providers", "ModelPreset"),
    "ProviderPreset": ("nexus_harness.providers", "ProviderPreset"),
    "HarnessAgent": ("nexus_harness.agent", "HarnessAgent"),
    "InitResult": ("nexus_harness.init", "InitResult"),
    "init_workspace": ("nexus_harness.init", "init_workspace"),
    "current_log_file": ("nexus_harness.observability.logging", "current_log_file"),
    "default_log_dir": ("nexus_harness.observability.logging", "default_log_dir"),
    "setup_logging": ("nexus_harness.observability.logging", "setup_logging"),
    "teardown_logging": ("nexus_harness.observability.logging", "teardown_logging"),
    "ChatProtocol": ("nexus_harness.protocols", "ChatProtocol"),
    "register_protocol": ("nexus_harness.protocols", "register_protocol"),
    "resolve_protocol": ("nexus_harness.protocols", "resolve_protocol"),
    "AgentEventType": ("nexus_harness.protocols.langgraph", "AgentEventType"),
    "AuxUsageEvent": ("nexus_harness.usage", "AuxUsageEvent"),
    "SecurityPolicy": ("nexus_harness.security.models", "SecurityPolicy"),
}


def __getattr__(name: str) -> object:  # pragma: no cover - thin re-export shim
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr = target
    return getattr(import_module(module_name), attr)


__all__ = [
    "AgentEntry",
    "AgentEventType",
    "AuxUsageEvent",
    "ChatProtocol",
    "ChatRequest",
    "HarnessAgent",
    "HarnessAgentConfig",
    "HarnessAgentManager",
    "InitResult",
    "ManagedMCPClient",
    "MediaGenerationConfig",
    "MediaProviderConfig",
    "ModelConfig",
    "ModelPreset",
    "ProviderConfig",
    "ProviderPreset",
    "SecurityPolicy",
    "__version__",
    "current_log_file",
    "default_log_dir",
    "init_workspace",
    "register_protocol",
    "resolve_protocol",
    "setup_logging",
    "teardown_logging",
]
