"""
agent_graph.py — LangGraph Multi-Agent 核心状态图
这是整个系统的大脑，定义了四个 Agent 节点以及它们之间的流转逻辑。

图结构示意：
                    ┌──────────────┐
                    │  START NODE  │
                    │ (加载画像槽位) │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │ router_agent │  ← 决策：next_agent = "profiler" | "companion"
                    └──────┬───────┘
                           │ (条件边)
              ┌────────────┴─────────────┐
              ▼                          ▼
    ┌─────────────────┐        ┌─────────────────┐
    │  profiler_agent │        │  companion_agent │
    │  (画像采集)     │        │  (情感陪伴+RAG) │
    └────────┬────────┘        └────────┬─────────┘
              └────────────┬────────────┘
                           │
                    ┌──────▼───────┐
                    │     END      │  ← final_reply 已就绪
                    └──────────────┘
                           │ (FastAPI 后台任务)
                    ┌──────▼───────┐
                    │  summarizer  │  （异步，不阻塞响应）
                    └──────────────┘

设计说明：
- Summarizer 不作为图的阻塞节点，而是在 FastAPI 层以 BackgroundTask 触发
- 图编译后生成 compiled_graph，被 main.py 直接调用
- GraphState 使用 TypedDict + Annotated 实现列表字段的"追加"而非覆盖语义
"""

import logging
import operator
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, StateGraph

from .agents.router_agent import router_agent
from .agents.profiler_agent import profiler_agent
from .agents.companion_agent import companion_agent
from .schemas import MoodState

logger = logging.getLogger(__name__)


# ================================================================== #
#  GraphState — LangGraph 专用 TypedDict 状态定义                      #
#                                                                    #
#  注意：LangGraph 要求状态必须是 TypedDict，不能是 Pydantic BaseModel。 #
#  因此这里重新定义一个 TypedDict 版本，与 schemas.py 中的              #
#  GraphState(BaseModel) 并列存在，分别服务于不同层次。                  #
#                                                                    #
#  Annotated[list, operator.add] 的作用：                             #
#  当多个节点都更新同一个列表字段时，LangGraph 会"追加"而非"覆盖"，       #
#  这对 chat_history 和 retrieved_memories 字段至关重要。              #
# ================================================================== #

class LangGraphState(TypedDict, total=False):
    """
    LangGraph StateGraph 的全局状态 TypedDict。
    total=False 表示所有字段均为可选，节点只需返回它修改的字段。
    """
    # 用户标识
    user_id: str

    # 对话历史：使用 operator.add 实现追加语义（每轮新消息追加到列表末尾）
    chat_history: Annotated[list[dict], operator.add]

    # 前端传入的情绪状态字符串（如 "干劲满满"）
    current_emotion: str

    # 从数据库读取的缺失槽位列表
    missing_slots: list[str]

    # 当前轮次用户原始输入
    user_input: str

    # Router Agent 的路由决策
    next_agent: str

    # 最终 AI 回复（Profiler 或 Companion 写入）
    final_reply: str

    # LLM 提取的结构化实体（Summarizer 写入）
    extracted_entities: dict[str, Any]

    # ChromaDB 检索到的记忆片段（Companion 写入）
    retrieved_memories: Annotated[list[str], operator.add]


# ================================================================== #
#  节点包装函数                                                        #
#  LangGraph Node 要求入参为 state dict，返回 state 增量更新 dict。     #
#  这里将 agent 函数适配成符合 LangGraph API 规范的签名。               #
# ================================================================== #

def _router_node(state: LangGraphState) -> dict:
    """
    Router Agent 节点包装。
    将 LangGraphState dict 转换为 Pydantic GraphState 传给 router_agent，
    再将返回的增量字典直接透传给 LangGraph。
    """
    from .schemas import GraphState, ChatMessage, MoodState as MoodEnum

    # 将 dict 形式的 chat_history 还原为 ChatMessage 列表
    chat_history = [
        ChatMessage(role=m["role"], content=m["content"])
        for m in state.get("chat_history", [])
    ]

    # 安全转换情绪枚举
    emotion_str = state.get("current_emotion", "干劲满满")
    try:
        emotion = MoodEnum(emotion_str)
    except ValueError:
        emotion = MoodEnum.ENERGETIC

    pydantic_state = GraphState(
        user_id=state.get("user_id", ""),
        chat_history=chat_history,
        current_emotion=emotion,
        missing_slots=state.get("missing_slots", []),
        user_input=state.get("user_input", ""),
        next_agent=state.get("next_agent", "companion"),
        final_reply=state.get("final_reply", ""),
        extracted_entities=state.get("extracted_entities", {}),
        retrieved_memories=state.get("retrieved_memories", []),
    )

    return router_agent(pydantic_state)


def _profiler_node(state: LangGraphState) -> dict:
    """Profiler Agent 节点包装"""
    from .schemas import GraphState, ChatMessage, MoodState as MoodEnum

    chat_history = [
        ChatMessage(role=m["role"], content=m["content"])
        for m in state.get("chat_history", [])
    ]
    emotion_str = state.get("current_emotion", "干劲满满")
    try:
        emotion = MoodEnum(emotion_str)
    except ValueError:
        emotion = MoodEnum.ENERGETIC

    pydantic_state = GraphState(
        user_id=state.get("user_id", ""),
        chat_history=chat_history,
        current_emotion=emotion,
        missing_slots=state.get("missing_slots", []),
        user_input=state.get("user_input", ""),
        next_agent=state.get("next_agent", "profiler"),
        final_reply="",
        extracted_entities=state.get("extracted_entities", {}),
        retrieved_memories=state.get("retrieved_memories", []),
    )

    return profiler_agent(pydantic_state)


def _companion_node(state: LangGraphState) -> dict:
    """Companion Agent 节点包装"""
    from .schemas import GraphState, ChatMessage, MoodState as MoodEnum

    chat_history = [
        ChatMessage(role=m["role"], content=m["content"])
        for m in state.get("chat_history", [])
    ]
    emotion_str = state.get("current_emotion", "干劲满满")
    try:
        emotion = MoodEnum(emotion_str)
    except ValueError:
        emotion = MoodEnum.ENERGETIC

    pydantic_state = GraphState(
        user_id=state.get("user_id", ""),
        chat_history=chat_history,
        current_emotion=emotion,
        missing_slots=state.get("missing_slots", []),
        user_input=state.get("user_input", ""),
        next_agent=state.get("next_agent", "companion"),
        final_reply="",
        extracted_entities=state.get("extracted_entities", {}),
        retrieved_memories=state.get("retrieved_memories", []),
    )

    return companion_agent(pydantic_state)


# ================================================================== #
#  条件边路由函数                                                       #
# ================================================================== #

def _route_after_router(state: LangGraphState) -> str:
    """
    LangGraph 条件边函数。
    读取 Router Agent 写入的 next_agent 字段，返回下一个节点名称。

    Returns:
        str: "profiler" | "companion"（必须与 add_conditional_edges 的映射键一致）
    """
    next_agent = state.get("next_agent", "companion")
    logger.debug("[Graph] 条件边路由到: %s", next_agent)
    return next_agent


# ================================================================== #
#  构建并编译 StateGraph                                               #
# ================================================================== #

def build_graph() -> "CompiledGraph":
    """
    构建 LangGraph StateGraph 并编译。
    编译后的图对象可被重复调用（每次调用对应一轮对话）。

    Returns:
        CompiledGraph: LangGraph 编译后的图，支持 .invoke() 和 .stream()
    """
    # 1. 创建 StateGraph，绑定状态类型
    graph = StateGraph(LangGraphState)

    # ---------------------------------------------------------------- #
    # 2. 添加节点                                                        #
    # ---------------------------------------------------------------- #
    graph.add_node("router", _router_node)
    graph.add_node("profiler", _profiler_node)
    graph.add_node("companion", _companion_node)

    # ---------------------------------------------------------------- #
    # 3. 设置入口节点                                                    #
    # ---------------------------------------------------------------- #
    graph.set_entry_point("router")

    # ---------------------------------------------------------------- #
    # 4. 添加条件边：router → profiler | companion                       #
    # ---------------------------------------------------------------- #
    graph.add_conditional_edges(
        source="router",         # 从 router 节点出发
        path=_route_after_router,  # 路由函数，返回下一节点名称
        path_map={               # 映射：返回值 → 目标节点名称
            "profiler": "profiler",
            "companion": "companion",
        },
    )

    # ---------------------------------------------------------------- #
    # 5. 各 Agent 执行完毕后流转到 END                                   #
    # ---------------------------------------------------------------- #
    graph.add_edge("profiler", END)
    graph.add_edge("companion", END)

    # ---------------------------------------------------------------- #
    # 6. 编译图                                                          #
    # ---------------------------------------------------------------- #
    compiled = graph.compile()
    logger.info("[Graph] LangGraph StateGraph 编译完成")
    return compiled


# ------------------------------------------------------------------ #
#  全局编译图单例（导入即初始化，避免每次请求重复编译）                   #
# ------------------------------------------------------------------ #
compiled_graph = build_graph()


# ================================================================== #
#  对外接口：供 main.py 调用                                            #
# ================================================================== #

def run_graph(
    user_id: str,
    user_input: str,
    current_emotion: str,
    missing_slots: list[str],
    chat_history: list[dict],
) -> str:
    """
    执行一次完整的 Multi-Agent 对话流程。

    Args:
        user_id:         用户 ID
        user_input:      当前用户输入
        current_emotion: 情绪状态字符串（"干劲满满" | "有点疲惫" | "压力山大"）
        missing_slots:   当前缺失的画像槽位列表
        chat_history:    对话历史（dict 列表，每条含 role 和 content）

    Returns:
        str: AI 最终回复文本（final_reply）
    """
    # 构造初始状态
    initial_state: LangGraphState = {
        "user_id": user_id,
        "user_input": user_input,
        "current_emotion": current_emotion,
        "missing_slots": missing_slots,
        "chat_history": chat_history,
        "next_agent": "companion",  # 初始默认值，会被 router 覆盖
        "final_reply": "",
        "extracted_entities": {},
        "retrieved_memories": [],
    }

    # 执行图（同步调用）
    final_state = compiled_graph.invoke(initial_state)

    return final_state.get("final_reply", "抱歉，我现在有点走神，能再说一遍吗？")
