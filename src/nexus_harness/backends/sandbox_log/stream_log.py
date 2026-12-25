"""打印 Octop Harness 默认 LangGraph 协议的正文、工具请求和执行结果。"""

import json
from contextlib import aclosing
from copy import copy
from pathlib import Path
from tempfile import NamedTemporaryFile
from textwrap import indent


def _field(obj, key, default=None):
    """工具消息既可能是 LangChain 消息对象，也可能是 dict。"""
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


def _text(content):
    if isinstance(content, list):
        return "\n".join(
            block if isinstance(block, str) else block.get("text") or "[非文本内容已省略]"
            for block in content
        )
    return str(content) if content is not None else ""


def _model_message(msg):
    role = _field(msg, "role") or _field(msg, "type")
    row = {"role": {"human": "user", "ai": "assistant"}.get(role, role),
           "content": _field(msg, "content")}
    for key in ("name", "tool_call_id", "tool_calls", "invalid_tool_calls"):
        value = _field(msg, key)
        if value:
            row[key] = value
    extra = _field(msg, "additional_kwargs") or {}
    if "tool_calls" not in row and extra.get("tool_calls"):
        row["tool_calls"] = extra["tool_calls"]
    return row


def _message_body(message):
    """保留决策内容作为共享主体，其余字段通过引用补丁保留。"""
    body = {k: v for k, v in message.items()
            if k in ("role", "content", "tool_call_id", "tool_calls")}
    if isinstance(body.get("tool_calls"), list):
        body["tool_calls"] = [
            {k: v for k, v in call.items() if k in ("id", "name", "args", "function")}
            if isinstance(call, dict) else call for call in body["tool_calls"]
        ]
    return body


def _message_patch(base, target, path=()):
    """差异路径用数组表示，字段名包含 / 或 ~ 时无需转义。"""
    if isinstance(base, dict) and isinstance(target, dict):
        patch = [{"op": "remove", "path": [*path, key]} for key in base if key not in target]
        for key, value in target.items():
            if key not in base:
                patch.append({"op": "set", "path": [*path, key], "value": value})
            else:
                patch.extend(_message_patch(base[key], value, (*path, key)))
        return patch
    if isinstance(base, list) and isinstance(target, list) and len(base) == len(target):
        return [item for i, (a, b) in enumerate(zip(base, target))
                for item in _message_patch(a, b, (*path, i))]
    if type(base) is type(target) and base == target:
        return []
    return [{"op": "set", "path": list(path), "value": target}]


def compact_trajectory(data):
    """转换成 v4，消息主体共享存储，每处引用保存可逆字段补丁。"""
    if data.get("schema_version") in (3, 4):
        data = expand_trajectory(data)
    result = json.loads(json.dumps(data, ensure_ascii=False, default=str))
    message_pool, tool_sets = {}, {}
    message_keys, tool_keys = {}, {}

    def intern(value, pool, keys, prefix):
        key = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if key not in keys:
            ref = f"{prefix}{len(pool)}"
            keys[key] = ref
            pool[ref] = value
        return keys[key]

    def message_ref(message):
        body = _message_body(message)
        ref = intern(body, message_pool, message_keys, "m")
        patch = _message_patch(body, message)
        return {"ref": ref, "patch": patch} if patch else ref

    result["trajectory"] = [message_ref(m) for m in result.pop("messages")]
    for turn in result["turns"]:
        for call in turn.get("model_calls", []):
            call["input_refs"] = [message_ref(m) for m in call.pop("messages")]
            tools = call.pop("tools")
            call["tools_ref"] = (None if tools is None else
                                 intern(tools, tool_sets, tool_keys, "t"))
            if "functions" in call:
                functions = call.pop("functions")
                call["functions_ref"] = (None if functions is None else
                                         intern(functions, tool_sets, tool_keys, "t"))
            if "response" in call:
                call["response_ref"] = message_ref(call.pop("response"))
    result["schema_version"] = 4
    result["message_pool"] = message_pool
    result["tool_sets"] = tool_sets
    return result


def expand_trajectory(data):
    """将 v3/v4 引用展开成 v2，字段存在性、空值和数组顺序均保留。"""
    result = json.loads(json.dumps(data, ensure_ascii=False))
    if result["schema_version"] == 2:
        return result
    if result["schema_version"] not in (3, 4):
        raise ValueError("仅支持 schema_version 2、3 或 4")
    pool = result.pop("message_pool")
    tools = result.pop("tool_sets")
    # 每处引用都展开为独立对象，避免修改一个位置影响其他输入快照。
    def resolve(pool, ref):
        reference = ref if isinstance(ref, str) else ref["ref"]
        value = json.loads(json.dumps(pool[reference], ensure_ascii=False))
        for operation in ref.get("patch", []) if isinstance(ref, dict) else []:
            path = operation["path"]
            parent = value
            for key in path[:-1]:
                parent = parent[key]
            if operation["op"] == "remove":
                del parent[path[-1]]
            elif operation["op"] == "set":
                replacement = json.loads(json.dumps(operation["value"], ensure_ascii=False))
                if path:
                    parent[path[-1]] = replacement
                else:
                    value = replacement
            else:
                raise ValueError(f"未知补丁操作 {operation['op']}")
        return value

    result["messages"] = [resolve(pool, ref) for ref in result.pop("trajectory")]
    for turn in result["turns"]:
        for call in turn.get("model_calls", []):
            call["messages"] = [resolve(pool, ref) for ref in call.pop("input_refs")]
            ref = call.pop("tools_ref")
            call["tools"] = None if ref is None else resolve(tools, ref)
            if "functions_ref" in call:
                ref = call.pop("functions_ref")
                call["functions"] = None if ref is None else resolve(tools, ref)
            if "response_ref" in call:
                call["response"] = resolve(pool, call.pop("response_ref"))
    result["schema_version"] = 2
    return result


def _model_callback(turn):
    from langchain_core.callbacks import BaseCallbackHandler

    pending = {}

    class ModelTrace(BaseCallbackHandler):
        run_inline = True

        def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
            params = kwargs.get("invocation_params") or {}
            options = kwargs.get("options") or {}
            metadata = kwargs.get("metadata") or {}
            rows = []
            for batch in messages:
                row = {
                    "run_id": str(run_id),
                    "node": metadata.get("langgraph_node"),
                    "messages": [_model_message(m) for m in batch],
                    # null 表示回调未提供工具定义，[] 表示明确提供了空列表。
                    "tools": params.get("tools", options.get("tools")),
                }
                for key in ("tool_choice", "functions", "parallel_tool_calls"):
                    if key in params or key in options:
                        row[key] = params.get(key, options.get(key))
                rows.append(json.loads(json.dumps(row, ensure_ascii=False, default=str)))
            turn["model_calls"].extend(rows)
            pending[run_id] = rows

        def on_llm_end(self, response, *, run_id, **kwargs):
            for row, candidates in zip(pending.pop(run_id, []), response.generations):
                if candidates and (msg := _field(candidates[0], "message")) is not None:
                    row["response"] = json.loads(json.dumps(_model_message(msg), default=str))

        def on_llm_error(self, error, *, run_id, **kwargs):
            for row in pending.pop(run_id, []):
                row["error_type"] = type(error).__name__

    return ModelTrace()


class Trajectory:
    """每个 stream 对应一个 turn，内存中维护消息，保存时生成 v4 引用格式。

    start_index 和 results[].message_index 均索引文件中的 trajectory 数组。
    """

    def __init__(self, path, **metadata):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = {"schema_version": 2, "metadata": metadata, "messages": [], "turns": []}

    async def stream(self, manager, agent_id, request, *, prompt=None, **options):
        """替代 print_stream(manager.stream(...))，在模型调用前挂载回调。"""
        async def events():
            turn = self.data["turns"][-1]
            turn["model_calls"] = []
            traced = copy(request)
            traced.callbacks = [*(request.callbacks or []), _model_callback(turn)]
            async with aclosing(manager.stream(agent_id, traced)) as source:
                async for event in source:
                    yield event

        if prompt is None:
            prompt = request.messages
        if not isinstance(prompt, str):
            raise ValueError("request.messages 非字符串时，请通过 prompt 传入本轮用户文本")
        async with aclosing(events()) as source:
            await print_stream(source, trajectory=self, prompt=prompt, **options)
        calls = self.data["turns"][-1]["model_calls"]
        if not calls:
            print("[轨迹] 未收到聊天模型回调，模型输入未记录。")
        elif any(c["tools"] is None and "functions" not in c for c in calls):
            print("[轨迹] 部分模型调用未暴露工具定义，tools 已标为 null。")

    def save(self):
        with NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent,
                                delete=False) as file:
            temp = Path(file.name)
            try:
                json.dump(compact_trajectory(self.data), file, ensure_ascii=False, indent=2)
            except BaseException:
                file.close()
                temp.unlink(missing_ok=True)
                raise
        try:
            temp.replace(self.path)
        finally:
            temp.unlink(missing_ok=True)

    def record_check(self, exit_code, output):
        self.data["turns"][-1]["verification"] = {
            "exit_code": exit_code, "output": output, "passed": exit_code == 0,
        }
        self.save()


async def print_stream(stream, *, full=False, debug=False, trajectory=None, prompt=None):
    if trajectory is None:
        return await _consume(stream, full, debug, None)
    if prompt is None:
        raise ValueError("记录轨迹时请传入本轮 prompt")
    messages = trajectory.data["messages"]
    turn = {"start_index": len(messages), "stream_status": "running"}
    trajectory.data["turns"].append(turn)
    messages.append({"role": "user", "content": prompt})
    trajectory.save()
    try:
        await _consume(stream, full, debug, trajectory)
    except BaseException as exc:
        turn.update(stream_status="interrupted", error_type=type(exc).__name__, error=str(exc))
        raise
    else:
        turn["stream_status"] = "ended"
    finally:
        trajectory.save()


async def _consume(stream, full, debug, trajectory):
    """每次 manager.stream 新建一份记录，跨节点用调用 ID 配对。"""
    numbers = {}       # call_id -> 控制台序号
    finished = set()   # 已经展示结果的 call_id
    fragments = {}     # 只有分片、没有完整模型更新时备用
    slots = {}         # (node, index) -> call_id，后续分片常常省略 id
    writing_text = False

    def assistant():
        history = trajectory.data["messages"]
        if history[-1]["role"] != "assistant":
            history.append({"role": "assistant", "content": ""})
        return history[-1]

    def show_call(call_id, name, args):
        nonlocal writing_text
        if not call_id or call_id in numbers:
            return
        writing_text = False
        numbers[call_id] = len(numbers) + 1
        if trajectory:
            assistant().setdefault("tool_calls", []).append({
                "id": call_id, "name": name, "args": args,
            })
            trajectory.save()
        print(f"\n[调用 {numbers[call_id]}] {name or '未提供工具名'}", flush=True)
        if not isinstance(args, dict):
            print(indent(str(args), "  "), flush=True)
            return
        for key, value in args.items():
            if key == "content" and isinstance(value, str) and not full:
                value = f"共 {len(value.splitlines())} 行，{len(value)} 字符"
            if "\n" in str(value):
                print(f"  {key} =\n" + indent(str(value), "    "), flush=True)
            else:
                print(f"  {key} = {value}", flush=True)

    async for chunk in stream:
        kind = chunk["type"]
        node = chunk.get("node")
        if kind == "token":
            if trajectory:
                assistant()["content"] += _text(chunk["content"])
            if not writing_text:
                print("\n[模型] ", end="")
                writing_text = True
            print(chunk["content"], end="", flush=True)

        elif kind == "tool_call_chunk":
            slot = (node, chunk.get("index") or 0)
            call_id = chunk.get("id") or slots.get(slot)
            if call_id and call_id not in numbers:
                slots[slot] = call_id
                part = fragments.setdefault(call_id, {"name": "", "args": ""})
                part["name"] = chunk.get("name") or part["name"]
                part["args"] += chunk.get("args") or ""

        elif kind == "state_update" and node in ("model", "agent"):
            # 模型节点结束时，LangChain 已经拼好完整的工具名和参数。
            messages = _field(chunk.get("data"), "messages") or []
            messages = getattr(messages, "value", messages)
            if not isinstance(messages, list):
                messages = [messages]
            for msg in messages:
                for call in _field(msg, "tool_calls") or []:
                    call_id = call.get("id")
                    part = fragments.pop(call_id, {})
                    show_call(call_id, call.get("name") or part.get("name"), call.get("args", {}))

        elif kind == "tool_result":
            for msg in chunk["messages"]:
                call_id = _field(msg, "tool_call_id")
                if not call_id:
                    continue
                if debug:
                    print(f"\n[原始结果] node={node} tool_call_id={call_id}")
                if call_id in finished:
                    continue
                # 并行调用的结果可能逆序返回，先按生成顺序补齐本批调用。
                if call_id in fragments:
                    for pending_id, part in fragments.items():
                        try:
                            args = json.loads(part["args"] or "{}")
                        except json.JSONDecodeError:
                            args = part["args"]
                        name = part["name"] or (_field(msg, "name") if pending_id == call_id else None)
                        show_call(pending_id, name, args)
                    fragments.clear()
                if call_id not in numbers:
                    continue  # 中间件可能重发以前轮次的消息

                finished.add(call_id)
                writing_text = False
                code = _field(_field(msg, "artifact"), "exit_code")
                if trajectory:
                    history = trajectory.data["messages"]
                    trajectory.data["turns"][-1].setdefault("results", []).append({
                        "message_index": len(history), "node": node,
                        "exit_code": code, "status": _field(msg, "status"),
                    })
                    history.append({"role": "tool", "tool_call_id": call_id,
                                    "content": _field(msg, "content")})
                    trajectory.save()
                suffix = f" exit_code={code}" if code is not None else ""
                print(f"\n[结果 {numbers[call_id]}]{suffix}")
                print(indent(_text(_field(msg, "content")) or "（无输出）", "  "), flush=True)

        elif kind == "hitl_required":
            raise RuntimeError(f"Agent 暂停并等待人工输入，尚未完成。{chunk['request']}")

    if writing_text:
        print()
