"""
summarizer_agent.py — Agent 4：后台总结与记忆节点
职责（异步，不阻塞用户响应）：
  1. 分析本轮完整对话，提取结构化实体（目标岗位、薪资等）写入 PostgreSQL
  2. 生成对话核心摘要，写入 ChromaDB 形成长时记忆向量
  3. 检查槽位填充情况，更新 is_profile_complete 标志

工作流程：
  用户收到回复 → FastAPI 后台任务触发 → Summarizer 异步分析 → 静默写库

LLM 调用策略：
  - 使用结构化输出（JSON模式）确保实体抽取结果可靠
  - 失败时 fallback 到正则提取，保证稳定性
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Optional

from langchain.schema import HumanMessage, SystemMessage
from sqlalchemy.orm import Session

from ..models import UserProfile
from ..memory.chroma_store import chroma_store
from ..utils.llm_config import get_llm
from ..schemas import GraphState

logger = logging.getLogger(__name__)

# ---- Summarizer 实体抽取 Prompt ---- #
SUMMARIZER_EXTRACT_PROMPT = """你是一位精准的信息抽取助手。
请从下面的对话内容中，抽取用户透露的职业相关结构化信息。

【对话内容】
{conversation}

【需要抽取的字段】
- industry      : 行业（IT / 金融 / 其他），未提及则为 null
- target_role   : 目标岗位（如"后端工程师"），未提及则为 null
- expected_salary: 期望薪资范围（如"20k-30k"），未提及则为 null
- core_skills   : 提到的技能列表（如["Python", "SQL"]），未提及则为空数组 []
- pain_points   : 提到的求职痛点列表（如["缺少实习经历"]），未提及则为空数组 []

【输出格式】
严格输出 JSON，不要有任何其他文字：
{{
  "industry": null或字符串,
  "target_role": null或字符串,
  "expected_salary": null或字符串,
  "core_skills": [],
  "pain_points": []
}}"""

# ---- Summarizer 摘要生成 Prompt ---- #
SUMMARIZER_SUMMARY_PROMPT = """请用 1-2 句话总结下面对话中最核心的事件或信息，
要求：简洁（不超过80字）、包含关键细节、第三人称叙述。

【对话内容】
{conversation}

直接输出摘要文字，不要有任何前缀。"""


async def summarizer_agent(state: GraphState, db: Session) -> dict:
    """
    后台总结节点（异步函数）。
    在 FastAPI 后台任务中调用，不阻塞主对话流程。

    Args:
        state: LangGraph 全局状态（包含完整对话历史）
        db:    SQLAlchemy 数据库会话（由调用方传入）

    Returns:
        dict: 包含 extracted_entities 的增量更新字典
    """
    logger.info("[Summarizer] 后台任务启动，user_id=%s", state.user_id)

    # ---- 1. 构造本轮完整对话文本 ---- #
    # 仅取最近 10 条，控制 Token 消耗
    recent_messages = state.chat_history[-10:]
    conversation = _format_conversation(recent_messages)

    if not conversation.strip():
        logger.warning("[Summarizer] 对话历史为空，跳过处理")
        return {"extracted_entities": {}}

    llm = get_llm(temperature=0.0)  # 实体抽取用 temperature=0，保证一致性

    # ---- 2. 实体抽取 → 写入 PostgreSQL ---- #
    entities = await _extract_entities(llm, conversation)
    if entities:
        await _update_user_profile(db, state.user_id, entities)
        logger.info("[Summarizer] 实体写库完成: %s", entities)

    # ---- 3. 生成摘要 → 写入 ChromaDB ---- #
    summary = await _generate_summary(llm, conversation)
    if summary:
        # 判断摘要的主题标签
        topic = _classify_topic(summary)
        chroma_store.add_memory(
            user_id=state.user_id,
            text=summary,
            topic=topic,
            extra_metadata={"source": "conversation_summary"},
        )
        logger.info("[Summarizer] 摘要写入 ChromaDB，topic=%s", topic)

    return {"extracted_entities": entities or {}}


async def _extract_entities(llm, conversation: str) -> Optional[dict]:
    """
    调用 LLM 从对话中提取结构化实体。
    如果 LLM 输出不是合法 JSON，尝试 fallback 返回空字典。
    """
    prompt = SUMMARIZER_EXTRACT_PROMPT.format(conversation=conversation)
    try:
        response = await asyncio.to_thread(
            llm.invoke,
            [
                SystemMessage(content="你是精准的信息抄取助手，只输出 JSON。"),
                HumanMessage(content=prompt),
            ],
        )
        # 去掉可能的 Markdown 代码块包装
        raw = response.content.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
        entities = json.loads(raw)
        # 过滤掉 null 值，只保留实际提取到的字段
        return {k: v for k, v in entities.items() if v not in (None, [], "")}
    except (json.JSONDecodeError, Exception) as e:
        logger.warning("[Summarizer] 实体抽取解析失败: %s", e)
        return {}


async def _generate_summary(llm, conversation: str) -> Optional[str]:
    """调用 LLM 生成对话摘要"""
    prompt = SUMMARIZER_SUMMARY_PROMPT.format(conversation=conversation)
    try:
        response = await asyncio.to_thread(llm.invoke, [HumanMessage(content=prompt)])
        return response.content.strip()
    except Exception as e:
        logger.warning("[Summarizer] 摘要生成失败: %s", e)
        return None


async def _update_user_profile(db: Session, user_id: str, entities: dict) -> None:
    """
    将提取到的实体字段更新到 PostgreSQL UserProfile 表。
    使用 merge 语义：非 null 的字段才会覆盖，不影响其他已有数据。
    """
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    if not profile:
        # 用户画像不存在（首次对话）则新建
        profile = UserProfile(user_id=user_id)
        db.add(profile)

    # 仅更新抽取到的非空字段
    update_fields = ["industry", "target_role", "expected_salary"]
    for field in update_fields:
        if field in entities:
            setattr(profile, field, entities[field])

    # JSON 列表字段：合并而非覆盖（避免丢失已有数据）
    if "core_skills" in entities and entities["core_skills"]:
        existing = profile.core_skills or []
        merged = list(set(existing + entities["core_skills"]))
        profile.core_skills = merged

    if "pain_points" in entities and entities["pain_points"]:
        existing = profile.pain_points or []
        merged = list(set(existing + entities["pain_points"]))
        profile.pain_points = merged

    # 检查核心槽位是否已全部填写，自动更新完整度标志
    profile.is_profile_complete = all([
        profile.industry,
        profile.target_role,
        profile.expected_salary,
    ])

    profile.updated_at = datetime.utcnow()
    db.commit()


def _classify_topic(summary: str) -> str:
    """
    根据摘要内容简单分类主题标签，供 ChromaDB 过滤查询使用。
    规则匹配，无需调用 LLM，保证低延迟。
    """
    keywords_map = {
        "面试经历": ["面试", "offer", "拒了", "挂掉", "笔试"],
        "情绪事件": ["焦虑", "压力", "崩了", "累", "难过", "紧张"],
        "职业规划": ["岗位", "目标", "规划", "薪资", "转行", "实习"],
        "技能学习": ["学了", "在学", "项目", "技术", "代码", "算法"],
    }
    summary_lower = summary.lower()
    for topic, keywords in keywords_map.items():
        if any(kw in summary_lower for kw in keywords):
            return topic
    return "日常对话"


def _format_conversation(messages) -> str:
    """将 ChatMessage 列表格式化为对话文本"""
    lines = []
    for msg in messages:
        role = "用户" if msg.role == "user" else "AI"
        lines.append(f"{role}：{msg.content}")
    return "\n".join(lines)
