"""
router_agent.py — Agent 1：总控路由节点
职责：
  - 接收用户当前情绪状态和画像缺失槽位列表
  - 做出路由决策：将下一步指向 profiler 或 companion
  - 本节点极轻量，不调用 LLM，纯逻辑判断，保证零延迟

路由规则（优先级从高到低）：
  1. current_emotion == 压力山大 | 有点疲惫  →  companion（情绪优先，不打扰）
  2. current_emotion == 干劲满满 且 missing_slots 非空  →  profiler（趁状态好补画像）
  3. 其他情况（画像完整 + 情绪正常）  →  companion（日常陪伴模式）
"""

import logging
from ..schemas import GraphState, MoodState

logger = logging.getLogger(__name__)


def router_agent(state: GraphState) -> GraphState:
    """
    总控路由节点函数（LangGraph Node）。
    修改 state.next_agent 字段，由 agent_graph.py 中的条件边读取后分发。

    注意：LangGraph 要求节点函数返回状态的「增量更新」字典或完整状态对象。
    这里返回包含 next_agent 字段的字典，LangGraph 会自动合并到全局状态。

    Args:
        state: LangGraph 全局共享状态

    Returns:
        dict: 包含 next_agent 键的增量更新字典
    """
    emotion = state.current_emotion
    missing = state.missing_slots

    # ---- 规则 1：情绪负面 → 立即切入陪伴，不做任何画像采集 ---- #
    if emotion in (MoodState.STRESSED, MoodState.TIRED):
        decision = "companion"
        reason = f"情绪状态为【{emotion.value}】，优先安抚"

    # ---- 规则 2：情绪正常 + 有缺失槽位 → 画像采集 ---- #
    elif emotion == MoodState.ENERGETIC and missing:
        decision = "profiler"
        reason = f"情绪正常，缺失槽位 {missing}，触发 Profiler 补全"

    # ---- 规则 3：画像完整或默认 → 日常陪伴 ---- #
    else:
        decision = "companion"
        reason = "画像完整或无需采集，进入日常陪伴模式"

    logger.info("[Router] 路由决策: %s | 原因: %s", decision, reason)

    # 返回增量更新字典（仅更新 next_agent 字段）
    return {"next_agent": decision}
