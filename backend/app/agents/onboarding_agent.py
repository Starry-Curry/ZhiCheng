"""
onboarding_agent.py — 用户冷启动测评 Agent
职责：
  1. 按顺序引导用户完成 4 题 MBTI + 3 题霍兰德测评
  2. 支持话术场景 + 选项点击 OR 自然语言自由回答（LLM 解析）
  3. 测评完成后调用 LLM 生成综合画像报告
  4. 写入 UserProfile + 计算 ai_persona

状态机设计（存储在 UserProfile.assessment_state JSON 字段）：
  {
    "step": 0~8,           # 0=未开始, 1~4=MBTI, 5~7=霍兰德, 8=完成总结
    "answers": {
      "ei": "E"|"I"|null,
      "sn": "S"|"N"|null,
      "tf": "T"|"F"|null,
      "jp": "J"|"P"|null,
      "holland_flow": "RI"|"SE"|"AC"|null,
      "holland_crisis": "技术路线"|"管理路线"|null,
      "holland_drive": "追求创新"|"追求安全感"|"追求影响力"|null
    }
  }
"""

import asyncio
import json
import logging
from typing import Optional

from langchain.schema import HumanMessage, SystemMessage
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from ..models import UserProfile
from ..schemas import MoodState
from ..services.persona_engine import compute_persona, get_persona_prompt
from ..utils.llm_config import get_llm

logger = logging.getLogger(__name__)

# ================================================================== #
#  测评题目库                                                           #
# ================================================================== #

MBTI_QUESTIONS = [
    {
        "step": 1,
        "dimension": "ei",
        "intro": "好！我们先从一个轻松的问题开始～",
        "scenario": "**题目1/7** ｜ 忙碌了一周，终于迎来了周五晚上，你此刻最想怎么度过来'回血'？",
        "options": [
            {"key": "A", "text": "独自宅家打打游戏、看看剧，或者安静地写两行自己感兴趣的代码，享受独处时光。", "value": "I"},
            {"key": "B", "text": "约上三五好友去聚餐、喝酒、玩桌游，在热闹的交流中彻底放松自己。", "value": "E"},
        ],
    },
    {
        "step": 2,
        "dimension": "sn",
        "scenario": "**题目2/7** ｜ 面对一个全新挑战（接手新项目/学习新技术）时，你通常习惯怎么切入？",
        "options": [
            {"key": "A", "text": "找现成的文档、最佳实践或案例，一步步跟着跑通，关注具体细节和可执行性。", "value": "S"},
            {"key": "B", "text": "先花时间弄懂底层核心逻辑和整体架构，再去想具体怎么执行。", "value": "N"},
        ],
    },
    {
        "step": 3,
        "dimension": "tf",
        "scenario": "**题目3/7** ｜ 团队合作时，如果队友的代码或报表出现了明显错误，你会怎么反馈？",
        "options": [
            {"key": "A", "text": "直接指出问题在哪，讨论如何最快修复。客观解决问题最重要，对事不对人。", "value": "T"},
            {"key": "B", "text": "先委婉表达理解，再温和提出修改建议，尽量照顾对方的感受。", "value": "F"},
        ],
    },
    {
        "step": 4,
        "dimension": "jp",
        "scenario": "**题目4/7** ｜ 面对即将到来的关键 Deadline（项目上线/报告交付），你的常态是？",
        "options": [
            {"key": "A", "text": "提前拆解好每天的任务进度，按部就班完成，极讨厌突发变故打乱计划。", "value": "J"},
            {"key": "B", "text": "脑子里有个大概期限，但往往是 DDL 前一天爆肝产出，享受极限压榨出的灵感。", "value": "P"},
        ],
    },
]

HOLLAND_QUESTIONS = [
    {
        "step": 5,
        "dimension": "holland_flow",
        "scenario": "**题目5/7** ｜ 想象一下未来的工作日常，哪种状态最能让你进入'沉浸式心流'？",
        "options": [
            {"key": "A", "text": "戴上耳机，专注钻研代码或推演复杂数据模型，享受攻克技术/逻辑难关的快感。", "value": "RI"},
            {"key": "B", "text": "穿梭在会议室，和不同的人沟通碰撞，推动项目从 0 到 1 落地。", "value": "SE"},
            {"key": "C", "text": "打磨产品交互界面，或把混乱的业务流/报表整理得井井有条，追求秩序与美感。", "value": "AC"},
        ],
    },
    {
        "step": 6,
        "dimension": "holland_crisis",
        "scenario": "**题目6/7** ｜ 如果团队遇到突发的系统宕机或项目危机，你通常会扮演什么角色？",
        "options": [
            {"key": "A", "text": "冲在最前面的'救火队长'，排查日志、修改逻辑，用硬核技术手段解决根本问题。", "value": "技术路线"},
            {"key": "B", "text": "统筹大局的'指挥官'，迅速判断局势，分配任务，并同步安抚焦躁的客户或上级。", "value": "管理路线"},
        ],
    },
    {
        "step": 7,
        "dimension": "holland_drive",
        "scenario": "**题目7/7** ｜ 最后一题！对你来说，求职路上最核心的成就感来自哪里？",
        "options": [
            {"key": "A", "text": "用技术或策略创造了别人没做过的新东西，推动了行业哪怕一点点进步（追求创新与极客精神）。", "value": "追求创新"},
            {"key": "B", "text": "系统平稳运行、收益稳健增长，以及这份工作带来的稳定、高薪的安全感（追求现实与秩序）。", "value": "追求安全感"},
            {"key": "C", "text": "自己的能力被行业大佬认可，获得了极高的话语权和广泛的人脉网络（追求影响力与社会地位）。", "value": "追求影响力"},
        ],
    },
]

ALL_QUESTIONS = MBTI_QUESTIONS + HOLLAND_QUESTIONS


# ================================================================== #
#  状态初始化与工具函数                                                  #
# ================================================================== #

def _init_state() -> dict:
    return {
        "step": 0,
        "answers": {
            "ei": None, "sn": None, "tf": None, "jp": None,
            "holland_flow": None, "holland_crisis": None, "holland_drive": None,
        },
    }


def _get_question_by_step(step: int) -> Optional[dict]:
    for q in ALL_QUESTIONS:
        if q["step"] == step:
            return q
    return None


def _format_options(options: list[dict]) -> str:
    return "\n".join(f"  **{o['key']}**  {o['text']}" for o in options)


# ================================================================== #
#  LLM 解析用户回答 → 选项 value                                        #
# ================================================================== #

async def _parse_answer(user_input: str, options: list[dict]) -> Optional[str]:
    """
    用 LLM 判断用户的自然语言回答对应哪个选项的 value。
    如果用户直接回复 A/B/C，直接映射；否则调用 LLM。
    """
    # 直接字母匹配
    stripped = user_input.strip().upper()
    for opt in options:
        if stripped == opt["key"]:
            return opt["value"]

    # LLM 解析
    llm = get_llm(temperature=0.0)
    opts_text = "\n".join(f"{o['key']}: {o['text']}（→ 对应 {o['value']}）" for o in options)
    prompt = f"""用户对下面测评题目的回答是："{user_input}"

选项列表：
{opts_text}

请判断用户的回答最接近哪个选项，只输出该选项的 value 值（如 "I" 或 "技术路线"），不要有任何其他文字。
如果无法判断，输出 null。"""

    try:
        resp = await asyncio.to_thread(
            llm.invoke,
            [SystemMessage(content="你是测评选项解析助手，只输出指定格式。"),
             HumanMessage(content=prompt)]
        )
        raw = resp.content.strip().strip('"').strip("'")
        # 校验返回值是合法的 option value
        valid_values = {o["value"] for o in options}
        return raw if raw in valid_values else None
    except Exception as e:
        logger.warning("LLM 解析答案失败: %s", e)
        return None


# ================================================================== #
#  生成最终画像报告                                                     #
# ================================================================== #

async def _generate_profile_report(answers: dict, user_name: str) -> dict:
    """
    7 题完成后，调用 LLM 生成综合画像报告。
    返回 dict 包含：mbti_type, mbti_desc, holland_code, career_route, career_drive, holland_desc, ai_persona
    """
    # 拼接 MBTI
    mbti_type = (
        (answers.get("ei") or "X")
        + (answers.get("sn") or "X")
        + (answers.get("tf") or "X")
        + (answers.get("jp") or "X")
    )
    holland_code  = answers.get("holland_flow") or "RI"
    career_route  = answers.get("holland_crisis") or "技术路线"
    career_drive  = answers.get("holland_drive") or "追求创新"

    llm = get_llm(temperature=0.7)
    prompt = f"""你是专业的职业规划顾问。请根据以下测评结果，为用户"{user_name}"生成一份简洁有力的职业画像报告（约150字），风格温暖而专业。

测评结果：
- MBTI 类型：{mbti_type}
- 霍兰德代码：{holland_code}
- 职业路线倾向：{career_route}
- 核心驱动力：{career_drive}

格式要求：
第一段（3-4句）：解读 MBTI 人格特征及对职场的影响。
第二段（2-3句）：结合霍兰德代码给出职业方向建议。
第三段（1-2句）：基于驱动力给出一句激励性的总结。

直接输出报告，不要有前缀标题。"""

    mbti_desc    = ""
    holland_desc = ""
    try:
        resp = await asyncio.to_thread(llm.invoke, [HumanMessage(content=prompt)])
        full_report = resp.content.strip()
        # 简单分段：前2段给 MBTI，后1段给 Holland
        paragraphs = [p.strip() for p in full_report.split("\n\n") if p.strip()]
        if len(paragraphs) >= 3:
            mbti_desc    = "\n\n".join(paragraphs[:2])
            holland_desc = paragraphs[2]
        else:
            mbti_desc    = full_report
            holland_desc = ""
    except Exception as e:
        logger.warning("画像报告生成失败: %s", e)
        mbti_desc = f"你的 MBTI 类型是 {mbti_type}，这是一种独特而有价值的人格特质。"
        holland_desc = f"你的职业倾向代码是 {holland_code}，{career_drive}是你前进的核心动力。"

    ai_persona = compute_persona(mbti_type, career_route)

    return {
        "mbti_type":    mbti_type,
        "mbti_ei":      answers.get("ei"),
        "mbti_sn":      answers.get("sn"),
        "mbti_tf":      answers.get("tf"),
        "mbti_jp":      answers.get("jp"),
        "mbti_desc":    mbti_desc,
        "holland_code": holland_code,
        "career_route": career_route,
        "career_drive": career_drive,
        "holland_desc": holland_desc,
        "ai_persona":   ai_persona,
    }


# ================================================================== #
#  主入口：处理单轮 Onboarding 对话                                     #
# ================================================================== #

async def onboarding_agent(
    user_id: str,
    user_input: str,
    db: Session,
) -> dict:
    """
    处理一轮 Onboarding 测评对话，返回 AI 回复和当前状态。

    Returns:
        {
            "reply":         str,   # AI 回复文本（含下一道题或报告）
            "step":          int,   # 当前步骤（完成后为 8）
            "is_done":       bool,  # 是否完成全部测评
            "profile_data":  dict,  # 完成时返回完整画像数据
        }
    """
    # ---- 1. 加载/初始化评估状态 ---- #
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    if not profile:
        return {"reply": "未找到用户画像，请先完成注册。", "step": 0, "is_done": False, "profile_data": {}}

    # 已完成测评
    if profile.is_assessment_done:
        return {
            "reply": "你已经完成了测评哦！去主页看看你的专属规划吧 😊",
            "step": 8,
            "is_done": True,
            "profile_data": {},
        }

    state = profile.assessment_state or _init_state()
    # 深拷贝，避免直接修改数据库加载的对象（防止 SQLAlchemy 脉查不到变更）
    import copy
    state = copy.deepcopy(state)
    current_step = state.get("step", 0)

    # ---- 2. 第一次进入（step=0）：发送欢迎语 + 第1题 ---- #
    if current_step == 0:
        pass  # handled below
    # ---- 2b. 用户中途退出重新进入（step>0，user_input 为空）：重发当前题目 ---- #
    elif not user_input.strip():
        current_q = _get_question_by_step(current_step)
        if current_q:
            reply = (
                f"继续之前的测评～ 第 **{current_step}/7** 题：\n\n"
                f"{current_q['scenario']}\n\n"
                f"{_format_options(current_q['options'])}\n\n"
                f"你可以直接点选 A/B/C，也可以用自己的话回答～"
            )
            return {"reply": reply, "step": current_step, "is_done": False, "profile_data": {}}

    if current_step == 0:
        state["step"] = 1
        profile.assessment_state = state
        flag_modified(profile, "assessment_state")
        db.commit()

        q = _get_question_by_step(1)
        reply = (
            f"Hi！很高兴认识你 👋 我来花大约2分钟了解一下你，\n"
            f"只需回答7道轻松的场景问题就好～\n\n"
            f"{q['scenario']}\n\n"
            f"{_format_options(q['options'])}\n\n"
            f"你可以直接点选 A/B，也可以用自己的话回答～"
        )
        return {"reply": reply, "step": 1, "is_done": False, "profile_data": {}}

    # ---- 3. 处理当前题目的回答 ---- #
    current_q = _get_question_by_step(current_step)
    if not current_q:
        # 状态异常重置
        state = _init_state()
        profile.assessment_state = state
        flag_modified(profile, "assessment_state")
        db.commit()
        return {"reply": "出了点小问题，我们重新开始吧～", "step": 0, "is_done": False, "profile_data": {}}

    # 解析用户回答
    if user_input.strip():
        answer_value = await _parse_answer(user_input, current_q["options"])
        if answer_value:
            state["answers"][current_q["dimension"]] = answer_value
        # 解析失败时保持 None，继续推进（容错处理）

    next_step = current_step + 1
    state["step"] = next_step
    profile.assessment_state = state
    flag_modified(profile, "assessment_state")
    db.commit()

    # ---- 4. 如果 7 题全部完成，生成画像报告 ---- #
    if next_step > 7:
        # 获取用户名
        user_name = "你"
        if profile.user:
            user_name = profile.user.real_name or profile.user.username

        profile_data = await _generate_profile_report(state["answers"], user_name)

        # 写入 UserProfile
        for field, val in profile_data.items():
            setattr(profile, field, val)
        profile.is_assessment_done = True
        profile.assessment_state = {**state, "step": 8}
        flag_modified(profile, "assessment_state")
        db.commit()

        # 构建报告展示文本
        persona_style = {
            "rational_mentor":  "理性导师",
            "warm_companion":   "温暖伙伴",
            "structured_coach": "条理教练",
            "creative_partner": "创意拍档",
            "balanced_guide":   "均衡顾问",
        }.get(profile_data["ai_persona"], "职业顾问")

        reply = (
            f"🎉 太棒了，7 道题全部完成！\n\n"
            f"**你的 MBTI 类型：{profile_data['mbti_type']}**\n\n"
            f"{profile_data['mbti_desc']}\n\n"
            f"---\n\n"
            f"**职业倾向：{profile_data['holland_code']} · {profile_data['career_route']}**\n\n"
            f"{profile_data['holland_desc']}\n\n"
            f"---\n\n"
            f"根据你的画像，我将以「{persona_style}」的角色陪伴你的求职旅程 🚀\n\n"
            f"现在点击下方按钮，正式开始你的职业规划之旅吧！"
        )
        return {"reply": reply, "step": 8, "is_done": True, "profile_data": profile_data}

    # ---- 5. 发送下一道题 ---- #
    next_q = _get_question_by_step(next_step)
    # Step 4→5 时进行 MBTI 中场鼓励
    encouragement = ""
    if next_step == 5:
        mbti_so_far = (
            (state["answers"].get("ei") or "?")
            + (state["answers"].get("sn") or "?")
            + (state["answers"].get("tf") or "?")
            + (state["answers"].get("jp") or "?")
        )
        encouragement = f"\n\n✅ MBTI 初步判断：**{mbti_so_far}** — 接下来再做3道职业方向题～\n\n"

    reply = (
        f"{encouragement}"
        f"{next_q['scenario']}\n\n"
        f"{_format_options(next_q['options'])}\n\n"
        f"同样可以点选字母，也可以自由回答 👇"
    )
    return {"reply": reply, "step": next_step, "is_done": False, "profile_data": {}}
