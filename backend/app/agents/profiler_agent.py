"""
profiler_agent.py — Agent 2：深度画像采集节点
职责：
  - 仅在 Router Agent 决策为 "profiler" 时触发
  - 读取 missing_slots，挑选一个最高优先级的槽位
  - 以"温和职业规划师朋友"口吻生成一个自然的提问
  - 绝不连续追问多个问题，保持对话自然感

槽位优先级（从高到低）：
  industry > target_role > expected_salary

Prompt 设计原则：
  1. 以朋友口吻，避免表格式追问
  2. 结合上下文自然过渡，不突兀
  3. 每次只问一个问题
"""

import logging
from langchain.schema import HumanMessage, SystemMessage, AIMessage
from ..schemas import GraphState
from ..utils.llm_config import get_llm

logger = logging.getLogger(__name__)

# 槽位的中文友好名称和问题模板，用于生成自然提问
SLOT_QUESTION_HINTS = {
    "industry": "用户还未透露自己所在的行业方向（IT 还是金融），请在对话中自然询问",
    "target_role": "用户的目标岗位还未明确（如后端工程师、产品经理、量化研究员等），请自然询问",
    "expected_salary": "用户的期望薪资范围还未提及，请在聊到职业发展时顺带询问",
}

# 槽位采集的优先级顺序
SLOT_PRIORITY = ["industry", "target_role", "expected_salary"]

# Profiler Agent 的系统人设 Prompt
PROFILER_SYSTEM_PROMPT = """你是一位温暖、专业的职业规划陪伴伙伴，正在和用户进行日常对话。
你的目标是在轻松自然的聊天中，帮助用户逐步完善他们的职业规划画像。

【黄金原则】
1. 每次只问一个问题，绝不连珠炮式追问
2. 问题要像朋友聊天，不要像填表单
3. 先回应用户说的话，再自然过渡到问题
4. 语气亲切活泼，可以加适当语气词，但不浮夸
5. 如果上下文中已经可以推断出答案，直接确认即可，不必重复询问

【当前需要采集的信息】
{slot_hint}

【对话历史】
{chat_history}

请根据以上信息，生成一条自然的回复，在回应用户的同时，不着痕迹地引导他们透露所需信息。"""


def profiler_agent(state: GraphState) -> dict:
    """
    画像采集节点函数（LangGraph Node）。

    Args:
        state: LangGraph 全局状态

    Returns:
        dict: 包含 final_reply 的增量更新字典
    """
    # ---- 1. 确定本轮要采集的目标槽位 ---- #
    # 按优先级找第一个缺失的槽位
    target_slot = None
    for slot in SLOT_PRIORITY:
        if slot in state.missing_slots:
            target_slot = slot
            break

    # 如果没有缺失槽位（理论上不应进入此节点），降级为普通问候
    if not target_slot:
        logger.warning("[Profiler] 进入 Profiler 但 missing_slots 为空，降级处理")
        return {"final_reply": "你好！最近过得怎么样？有什么想和我聊的吗 😊"}

    slot_hint = SLOT_QUESTION_HINTS[target_slot]
    logger.info("[Profiler] 目标采集槽位: %s", target_slot)

    # ---- 2. 构建对话历史字符串（注入 Prompt）---- #
    history_text = _format_chat_history(state.chat_history[-8:])  # 最近 8 条，控制 Token

    # ---- 3. 构造 Prompt 并调用 LLM ---- #
    system_content = PROFILER_SYSTEM_PROMPT.format(
        slot_hint=slot_hint,
        chat_history=history_text,
    )

    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=state.user_input),
    ]

    # 使用非流式调用（图内节点先完成生成，再由 FastAPI 流式返回 final_reply）
    llm = get_llm()
    response = llm.invoke(messages)
    reply = response.content.strip()

    logger.info("[Profiler] 生成回复长度: %d 字符", len(reply))
    return {"final_reply": reply}


def _format_chat_history(messages) -> str:
    """将 ChatMessage 列表格式化为可读字符串，注入 Prompt"""
    if not messages:
        return "（暂无历史对话）"
    lines = []
    for msg in messages:
        role_label = "用户" if msg.role == "user" else "AI"
        lines.append(f"{role_label}：{msg.content}")
    return "\n".join(lines)
