# updates 关注每个节点做了什么，values 关注这一轮所有节点做完之后，整个 State 变成了什么。

from typing import TypedDict, Annotated
import operator
from langgraph.graph import StateGraph, START, END


class State(TypedDict):
    topic: str
    a: str
    b: str
    c: str
    log: Annotated[list[str], operator.add]  # 用 reducer 累加日志


# --- 节点定义 ---
def node_a(state: State):
    print("  [执行] node_a")
    return {"a": f"A processed {state['topic']}", "log": ["a done"]}


def node_b(state: State):
    print("  [执行] node_b")
    return {"b": f"B processed {state['topic']}", "log": ["b done"]}


def node_c(state: State):
    # c 依赖 a 和 b 的结果，所以它必须在下一个 super-step 执行
    print("  [执行] node_c")
    return {"c": f"C combines: {state['a']} | {state['b']}", "log": ["c done"]}


# --- 构图：START 同时触发 A 和 B（并行），C 在二者之后 ---
graph = (
    StateGraph(State)
    .add_node(node_a)
    .add_node(node_b)
    .add_node(node_c)
    .add_edge(START, "node_a")
    .add_edge(START, "node_b")   # A 和 B 属于同一个 super-step
    .add_edge("node_a", "node_c")  # C 要等 A 和 B 都完成
    .add_edge("node_b", "node_c")
    .add_edge("node_c", END)
    .compile()
)

initial = {"topic": "ice cream", "a": "", "b": "", "c": "", "log": []}

print("=" * 60)
print("【values 模式】每个 super-step 结束后推送完整 State 快照")
print("=" * 60)
for chunk in graph.stream(initial, stream_mode="values", version="v2"):
    data = chunk["data"]
    print(f"super-step 快照 -> a={data['a']!r}, b={data['b']!r}, "
          f"c={data['c']!r}, log={data['log']}")

print()
print("=" * 60)
print("【updates 模式】每个 super-step 结束后推送增量更新")
print("=" * 60)
for chunk in graph.stream(initial, stream_mode="updates", version="v2"):
    # updates 模式下，data 是 {节点名: 该节点返回值}
    for node_name, update in chunk["data"].items():
        print(f"super-step 更新 <- 节点 {node_name}: {update}")


print()
print("=" * 60)
print("【values+updates 模式】")
print("=" * 60)
for chunk in graph.stream(initial, stream_mode=["values", "updates"], version="v2"):
    for node_name, update in chunk["data"].items():
        print(f"super-step 更新 <- 节点 {node_name}: {update}")

# ============================================================
# 【values 模式】每个 super-step 结束后推送完整 State 快照
# ============================================================
# super-step 快照 -> a='', b='', c='', log=[]
#   [执行] node_a
#   [执行] node_b
# super-step 快照 -> a='A processed ice cream', b='B processed ice cream', c='', log=['a done', 'b done']
#   [执行] node_c
# super-step 快照 -> a='A processed ice cream', b='B processed ice cream', c='C combines: A processed ice cream | B processed ice cream', log=['a done', 'b done', 'c done']

# ============================================================
# 【updates 模式】每个 super-step 结束后推送增量更新
# ============================================================
#   [执行] node_a  [执行] node_b

# super-step 更新 <- 节点 node_a: {'a': 'A processed ice cream', 'log': ['a done']}
# super-step 更新 <- 节点 node_b: {'b': 'B processed ice cream', 'log': ['b done']}
#   [执行] node_c
# super-step 更新 <- 节点 node_c: {'c': 'C combines: A processed ice cream | B processed ice cream', 'log': ['c done']}