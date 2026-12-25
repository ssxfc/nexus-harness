# pylint: disable=invalid-name
"""Quickstart: single agent via HarnessAgentManager.

Demonstrates the recommended entry point for nexus-harness:

- Provider config auto-detected from environment variables (no code changes needed)
- ``AgentManager`` as the single coordination layer
- ``invoke()`` for one-shot calls
- ``stream()`` for streaming responses
- Follow-up on the same ``thread_id`` (conversation history preserved)

Supported environment variables::

    OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL_NAME
    HARNESS_PROVIDER_<NAME>_API_KEY / _BASE_URL
    DEEPSEEK_API_KEY  (or any other known provider key)

Run with::

    uv run python examples/01_quickstart.py
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

from nexus_harness import (
    ChatRequest,
    HarnessAgentConfig,
    HarnessAgentManager,
)

from nexus_harness.backends.sandbox_log.stream_log import Trajectory, _model_callback
from pathlib import Path
from uuid import uuid4

import os, shutil
# if os.path.exists('./agent_root'):
#     shutil.rmtree('./agent_root')

if os.path.exists('./trajectories'):
    shutil.rmtree('./trajectories')


from langchain.tools import tool

@tool
def search_it(url):
    """网页搜索"""
    return "searched it"

async def main() -> None:
    load_dotenv()

    root = Path("./agent_root").absolute()
    root.mkdir(parents=True, exist_ok=True)

    # --- Build config from environment variables (zero explicit provider setup)
    config = HarnessAgentConfig.from_env(
        workspace_dir=root,
        name="quickstart-agent",
        # backend={"type": "filesystem", "root_dir": str(root), "virtual_mode": True},
        backend={
            "type": 'docker',
            'allow_network': True,

        },
        # tools=[search_it],
        summarization_enabled=True,
        summarization_trigger=("messages", 6),
        summarization_keep=("messages", 2),
    )

    # --- Create the manager and register the agent
    manager = HarnessAgentManager()
    entry = manager.create_agent(
        config,
        metadata={"demo": "quickstart"},
        tags=["quickstart"],
    )
    print(f"Agent registered: {entry.agent_id[:8]}  name={entry.config.name!r}")

    # --- 1) One-shot streaming call
    request = ChatRequest(
        messages="帮我画一个cos(2x)图像，如果需要装包，可使用清华源.",
        thread_id="qs-thread",
        # allowed_tools=['web_search']
    )

    # 每一次独立任务生成一个唯一 ID
    run_id = uuid4().hex

    trajectory = Trajectory(
        path=Path("trajectories") / f"{run_id}.json",

        run_id=run_id,
        agent_id=entry.agent_id,
        thread_id=request.thread_id,
    )

    print(f"轨迹保存路径: {trajectory.path}")

    await trajectory.stream(
        manager,
        entry.agent_id,
        request,
        full=True,
    )


    # import json

    # # 保存本次 stream 中的工具调用
    # tool_calls = {}

    # # 保存已经打印过的工具结果
    # printed_results = set()

    # tool_count = 0

    # async for chunk in manager.stream(entry.agent_id, request):

    #     ctype = chunk["type"]

    #     # ==========================================
    #     # 1. 模型正文，保持流式输出
    #     # ==========================================
    #     if ctype == "token":

    #         print(chunk["content"], end="", flush=True)

    #     # ==========================================
    #     # 2. 模型节点更新，获取完整工具调用
    #     # ==========================================
    #     elif ctype == "state_update":

    #         if chunk.get("node") not in ("model", "agent"):
    #             continue

    #         data = chunk.get("data") or {}
    #         messages = data.get("messages") or []

    #         if not isinstance(messages, list):
    #             messages = [messages]

    #         for msg in messages:

    #             calls = getattr(msg, "tool_calls", None) or []

    #             for call in calls:

    #                 call_id = call["id"]

    #                 # 避免重复打印工具调用
    #                 if call_id in tool_calls:
    #                     continue

    #                 tool_count += 1

    #                 tool_calls[call_id] = {
    #                     "index": tool_count,
    #                     "name": call["name"],
    #                     "args": call["args"]
    #                 }

    #                 print(f"\n\n{'=' * 20} 工具调用 {tool_count} {'=' * 20}")

    #                 print(f"工具名称: {call['name']}")
    #                 print(f"调用ID: {call_id}")

    #                 print("调用参数:")

    #                 for key, value in call["args"].items():

    #                     # 代码内容单独换行展示
    #                     if key == "content":
    #                         print(f"  {key}:")
    #                         print(value)
    #                     else:
    #                         print(f"  {key}: {value}")

    #                 print("=" * 55, flush=True)

    #     # ==========================================
    #     # 3. 工具执行结果
    #     # ==========================================
    #     elif ctype == "tool_result":

    #         for msg in chunk.get("messages", []):

    #             if isinstance(msg, dict):
    #                 call_id = msg.get("tool_call_id")
    #                 content = msg.get("content")
    #             else:
    #                 call_id = getattr(msg, "tool_call_id", None)
    #                 content = getattr(msg, "content", None)

    #             # 跳过历史消息和无关消息
    #             if call_id not in tool_calls:
    #                 continue

    #             # 同一个工具结果只打印一次
    #             if call_id in printed_results:
    #                 continue

    #             printed_results.add(call_id)

    #             call = tool_calls[call_id]

    #             print(f"\n{'-' * 20} 工具结果 {call['index']} {'-' * 20}")

    #             print(f"工具名称: {call['name']}")
    #             print(f"执行节点: {chunk.get('node')}")

    #             print("环境反馈:")

    #             if isinstance(content, str):
    #                 print(content)
    #             else:
    #                 print(json.dumps(
    #                     content,
    #                     ensure_ascii=False,
    #                     indent=2,
    #                     default=str
    #                 ))

    #             print("-" * 55 + "\n", flush=True)

    # print()



if __name__ == "__main__":
    asyncio.run(main())
