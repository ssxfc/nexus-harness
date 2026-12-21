"""Backward-compat re-export — prefer ``from nexus_harness.slash import ...``."""

from nexus_harness.slash.core import (
    RuntimeSlashDispatcher,
    build_runtime_dispatcher,
)

__all__ = ["RuntimeSlashDispatcher", "build_runtime_dispatcher"]
