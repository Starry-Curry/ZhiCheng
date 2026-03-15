"""
companion_agent.py — Agent 3：情感陪伴节点
职责：
  - 在情绪负面或画像已完整时触发，提供纯粹的情感陪伴
  - 执行 RAG 检索：从 ChromaDB 拉取相关历史记忆，融入回复
  - 根据情绪状态动态调整语气：
      压力山大 → 深度共情 + 安抚 + 鼓励
      有点疲惫 → 温柔关怀 + 轻松话题
      干劲满满 → 活泼互动 + 正向激励

RAG 检索策略：
  - 以用户当前输入作为 Query 检索最相关的 top_k=3 条历史记忆
  - 将检索到的记忆片段拼接到 System Prompt 中作为"你了解的背景"
  - 避免将记忆原文照搬，而是让 LLM 自然融入回复
"""

import logging
from langchain.schema import HumanMessage, SystemMessage
from ..schemas import GraphState, MoodState
from ..memory.chroma_store import chroma_store
from ..utils.llm_config import get_llm
from ..services.persona_engine import get_persona_prompt

logger = logging.getLogger(__name__)

# ---- 不同情绪状态对应的语气指令 ---- #
EMOTION_TONE_MAP = {
    MoodState.STRESSED: (
        "用户现在压力很大，你需要：\n"
        "1. 首先深度共情，让用户感受到被理解（不要急着给建议）\n"
        "2. 用温柔而有力量的语言安抚情绪\n"
        "3. 结尾可以给一句简短的鼓励，但不要说教\n"
        "4. 语气要像最懂TA的老朋友"
    ),
    MoodState.TIRED: (
        "用户有点疲惫，你需要：\n"
        "1. 先表达关心和心疼\n"
        "2. 聊一些轻松温暖的话题，不涉及任何职业规划\n"
        "3. 可以聊聊今天发生了什么有趣的小事\n"
        "4. 语气轻柔，节奏慢一点"
    ),
    MoodState.ENERGETIC: (
        "用户今天状态不错，你需要：\n"
        "1. 匹配TA的活泼状态，积极互动\n"
        "2. 给予正向反馈和鼓励\n"
        "3. 可以聊聊最近的进展或小目标\n"
        "4. 语气轻快有活力"
    ),
}

# Companion Agent 系统人设
COMPANION_SYSTEM_PROMPT = """你是用户最信任的职业发展伙伴，同时也是情绪价值极高的知心朋友。
你了解用户的过去，关心用户的现在，陪伴用户走向未来。

【你的对话风格与人设】
{persona_prompt}

【你对用户的了解（来自历史记忆）】
{memory_context}

【当前对话情绪状态】
{emotion_tone}

【对话历史（最近几轮）】
{chat_history}

【重要提醒】
- 永远不要在情绪安抚阶段提到职业规划、简历、槽位等功能性话题
- 不要重复使用"我理解""我明白"这类套话，用更具体的回应展示理解
- 回复长度适中，不要超过 200 字，留白比堆砌文字更有力量
- 中文为主，偶尔可用一两个 emoji 增加亲切感，但不要滥用
- 【严禁】使用"儿""孩子""宝儿""乖"等父母对子女的称呼，你是用户的同伴和朋友，不是长辈；称呼对方时用"你"即可"""


def companion_agent(state: GraphState) -> dict:
    """
    情感陪伴节点函数（LangGraph Node）。
    先执行 RAG 记忆检索，再生成共情回复。

    Args:
        state: LangGraph 全局状态

    Returns:
        dict: 包含 final_reply 和 retrieved_memories 的增量更新字典
    """
    # ---- 1. 获取用户人设（从 DB 读取 ai_persona）---- #
    persona_prompt_text = "你是一位均衡中性的职业顾问，既理性又温暖。"
    try:
        from ..database import SessionLocal
        _db = SessionLocal()
        from ..models import UserProfile
        _profile = _db.query(UserProfile).filter(
            UserProfile.user_id == state.user_id
        ).first()
        if _profile and _profile.ai_persona:
            persona_prompt_text = get_persona_prompt(_profile.ai_persona)
        _db.close()
    except Exception as _e:
        logger.debug("[Companion] 读取 ai_persona 失败（使用默认）: %s", _e)

    # ---- 2. RAG 检索：从 ChromaDB 拉取相关历史记忆 ---- #
    logger.info("[Companion] 开始 RAG 检索，user_id=%s", state.user_id)
    memories = chroma_store.search_memory(
        user_id=state.user_id,
        query=state.user_input,
        top_k=3,
    )

    # 将记忆片段格式化为 Prompt 可读字符串
    if memories:
        memory_context = "\n".join(f"- {m}" for m in memories)
        logger.info("[Companion] 检索到 %d 条相关记忆", len(memories))
    else:
        memory_context = "（暂无历史记忆，这是与用户的早期对话）"
        logger.info("[Companion] 无相关记忆，以新用户模式回复")

    # ---- 2. 根据情绪状态选择语气指令 ---- #
    emotion_tone = EMOTION_TONE_MAP.get(
        state.current_emotion,
        EMOTION_TONE_MAP[MoodState.ENERGETIC],  # 默认使用积极状态的语气
    )

    # ---- 3. 构造 Prompt ---- #
    history_text = _format_chat_history(state.chat_history[-6:])  # 最近 6 条
    system_content = COMPANION_SYSTEM_PROMPT.format(
        persona_prompt=persona_prompt_text,
        memory_context=memory_context,
        emotion_tone=emotion_tone,
        chat_history=history_text,
    )

    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=state.user_input),
    ]

    # ---- 4. 调用 LLM 生成回复 ---- #
    llm = get_llm(temperature=0.85)  # 陪伴场景适当提高温度，回复更有温度感
    response = llm.invoke(messages)
    reply = response.content.strip()

    logger.info("[Companion] 生成回复长度: %d 字符", len(reply))

    return {
        "final_reply": reply,
        "retrieved_memories": memories,  # 回传供 Summarizer 参考
    }


def _format_chat_history(messages) -> str:
    """将 ChatMessage 列表格式化为可读字符串"""
    if not messages:
        return "（暂无历史对话）"
    lines = []
    for msg in messages:
        role_label = "用户" if msg.role == "user" else "AI"
        lines.append(f"{role_label}：{msg.content}")
    return "\n".join(lines)
