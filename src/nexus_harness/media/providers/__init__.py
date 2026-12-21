"""Built-in media generation provider adapters."""

from nexus_harness.media.providers.dashscope import DashScopeMediaProvider
from nexus_harness.media.providers.minimax import MiniMaxMediaProvider
from nexus_harness.media.providers.tencent_tokenhub import TencentTokenHubMediaProvider
from nexus_harness.media.providers.volcengine import VolcengineMediaProvider

__all__ = [
    "DashScopeMediaProvider",
    "MiniMaxMediaProvider",
    "TencentTokenHubMediaProvider",
    "VolcengineMediaProvider",
]
