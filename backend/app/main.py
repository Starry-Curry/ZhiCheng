"""
main.py — FastAPI 应用入口
提供以下接口：
  POST /api/chat     → 核心对话接口，调用 LangGraph，流式返回 AI 回复
  POST /api/mood     → 情绪打卡接口，记录每日情绪状态
  POST /api/profile  → 创建/初始化用户画像
  GET  /api/profile/{user_id} → 查询用户画像
  GET  /health       → 健康检查

流式输出说明（StreamingResponse）：
  1. FastAPI 接收请求，调用 run_graph() 获取完整回复文本
  2. 将回复文本按字符/词语切片后通过 SSE (Server-Sent Events) 逐块发送
  3. 前端通过 fetch + ReadableStream 接收，实现打字机效果
  4. Summarizer 作为 BackgroundTask 在响应完成后异步执行，不占用响应时间
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import date
from typing import AsyncGenerator

import uvicorn
from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from .agent_graph import run_graph
from .agents.summarizer_agent import summarizer_agent
from .auth.dependencies import get_optional_user
from .database import engine, get_db
from .models import Base, MoodRecord, User, UserProfile
from .schemas import (
    ChatMessage,
    ChatRequest,
    GraphState,
    MoodCheckInRequest,
    MoodCheckInResponse,
    MoodRecordRead,
    MoodState,
    UserProfileCreate,
    UserProfileRead,
    UserProfileUpdate,
)

load_dotenv(encoding='utf-8')
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  CORS 配置（允许前端 Next.js dev server 跨域访问）                    #
# ------------------------------------------------------------------ #
CORS_ORIGINS_STR = os.getenv("CORS_ORIGINS", "http://localhost:3000")
CORS_ORIGINS = [origin.strip() for origin in CORS_ORIGINS_STR.split(",")]


# ------------------------------------------------------------------ #
#  应用生命周期管理                                                     #
# ------------------------------------------------------------------ #
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用启动/关闭时的生命周期钩子。
    启动时：自动建表（开发环境），预热 LLM 连接。
    关闭时：清理资源。
    """
    logger.info("🚀 Career Companion AI 启动中...")

    # 自动建表（生产环境建议改用 Alembic 迁移）
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("✅ 数据库表初始化完成")
    except Exception as e:
        logger.warning("⚠️ 数据库初始化失败：%s，服务将在无 DB 模式下运行", e)

    yield  # 应用正常运行期间

    logger.info("👋 应用关闭")


# ------------------------------------------------------------------ #
#  FastAPI 应用实例                                                    #
# ------------------------------------------------------------------ #
app = FastAPI(
    title="Career Companion AI — 职业规划陪伴助手",
    description="基于 LangGraph Multi-Agent 架构的个性化职业规划陪伴系统",
    version="0.2.0",
    lifespan=lifespan,
)

# 注册 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------ #
#  挂载子路由                                                          #
# ------------------------------------------------------------------ #
from .auth.router import router as auth_router
from .routers.onboarding import router as onboarding_router
from .routers.resume import router as resume_router
from .routers.dashboard import router as dashboard_router
from .routers.modules import router as modules_router

app.include_router(auth_router)
app.include_router(onboarding_router)
app.include_router(resume_router)
app.include_router(dashboard_router)
app.include_router(modules_router)


# ================================================================== #
#  健康检查                                                            #
# ================================================================== #
@app.get("/health", tags=["系统"])
def health_check():
    """服务健康检查，供 Docker/K8s 探针使用"""
    return {"status": "ok", "service": "career-companion-ai"}


# ================================================================== #
#  用户画像接口                                                        #
# ================================================================== #

@app.post(
    "/api/profile",
    response_model=UserProfileRead,
    status_code=status.HTTP_201_CREATED,
    tags=["用户画像"],
    summary="创建用户画像",
)
def create_profile(payload: UserProfileCreate, db: Session = Depends(get_db)):
    """
    冷启动时创建用户画像记录。
    如果 user_id 已存在则返回 409 Conflict，避免重复创建。
    """
    existing = db.query(UserProfile).filter(
        UserProfile.user_id == payload.user_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"用户 {payload.user_id} 已存在",
        )

    profile = UserProfile(
        user_id=payload.user_id,
        industry=payload.industry,
        mbti_type=payload.mbti_type,
        target_role=payload.target_role,
        expected_salary=payload.expected_salary,
        core_skills=payload.core_skills or [],
        pain_points=payload.pain_points or [],
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@app.get(
    "/api/profile/{user_id}",
    response_model=UserProfileRead,
    tags=["用户画像"],
    summary="查询用户画像",
)
def get_profile(user_id: str, db: Session = Depends(get_db)):
    """查询指定用户的画像数据，包含槽位完整度信息"""
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"用户 {user_id} 不存在，请先创建画像",
        )
    return profile


# ================================================================== #
#  核心对话接口（流式输出）                                             #
# ================================================================== #

@app.post(
    "/api/chat",
    tags=["对话"],
    summary="核心对话接口（SSE 流式输出）",
    response_description="Server-Sent Events 流式文本",
)
async def chat(
    payload: ChatRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    # 若已登录，强制使用 JWT 中的 user_id（防止伪造）
    effective_user_id = current_user.id if current_user else payload.user_id
    """
    核心对话接口，使用 SSE (Server-Sent Events) 实现打字机效果。

    流程：
      1. 从数据库加载用户画像，获取 missing_slots
      2. 调用 LangGraph run_graph() 执行 Multi-Agent 流程
      3. 将 final_reply 按字/词切片后 SSE 逐块推送给前端
      4. 注册 BackgroundTask 异步执行 Summarizer（不阻塞响应）

    前端接收方式：
      fetch('/api/chat', { method: 'POST', body: JSON.stringify(payload) })
      然后读取 response.body ReadableStream
    """
    # ---- 1. 加载用户画像，获取缺失槽位 ---- #
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == effective_user_id
    ).first()

    if not profile:
        # 若已登录但 profile 不存在（理论上注册时已创建），自动修复
        if current_user:
            profile = UserProfile(user_id=current_user.id, core_skills=[], pain_points=[])
        else:
            profile = UserProfile(user_id=effective_user_id, core_skills=[], pain_points=[])
        db.add(profile)
        db.commit()
        db.refresh(profile)

    missing_slots = profile.get_missing_slots()

    # ---- 2. 将对话历史转换为 LangGraph 需要的 dict 列表格式 ---- #
    chat_history_dicts = [
        {"role": msg.role, "content": msg.content}
        for msg in payload.chat_history
    ]

    # ---- 3. 执行 LangGraph（同步，在线程池中运行） ---- #
    # run_graph 是同步函数，用 asyncio.to_thread 避免阻塞事件循环
    final_reply = await asyncio.to_thread(
        run_graph,
        user_id=effective_user_id,
        user_input=payload.message,
        current_emotion=payload.current_emotion.value,
        missing_slots=missing_slots,
        chat_history=chat_history_dicts,
    )

    # ---- 4. 注册 Summarizer 后台任务 ---- #
    updated_history = chat_history_dicts + [
        {"role": "user", "content": payload.message},
        {"role": "assistant", "content": final_reply},
    ]

    from .schemas import GraphState as PydanticGraphState
    summarizer_state = PydanticGraphState(
        user_id=effective_user_id,
        chat_history=[
            ChatMessage(role=m["role"], content=m["content"])
            for m in updated_history[-10:]  # 只取最近 10 条
        ],
        current_emotion=payload.current_emotion,
        missing_slots=missing_slots,
        user_input=payload.message,
        final_reply=final_reply,
    )
    background_tasks.add_task(_run_summarizer, summarizer_state)

    # ---- 5. 流式返回 AI 回复 ---- #
    return StreamingResponse(
        content=_stream_reply(final_reply),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # 关闭 Nginx 缓冲，确保实时推送
        },
    )


async def _stream_reply(text: str) -> AsyncGenerator[str, None]:
    """
    将完整回复文本切片后逐块 yield，模拟流式输出（SSE 格式）。

    每个 chunk 格式：data: {文本片段}\n\n
    最后发送结束信号：data: [DONE]\n\n

    切片策略：
    - 按中文标点（。！？，）为断句边界，分批推送
    - 每批 2-4 个字符，加轻微随机延迟，效果更自然

    Args:
        text: 完整 AI 回复文本

    Yields:
        str: SSE 格式的文本 chunk
    """
    import random

    if not text:
        yield "data: [DONE]\n\n"
        return

    # 按标点切分成小段
    segments: list[str] = []
    current = ""
    sentence_ends = set("。！？…\n")

    for char in text:
        current += char
        if char in sentence_ends:
            segments.append(current)
            current = ""
    if current:
        segments.append(current)

    # 逐段推送，每段内再按字符切片
    for segment in segments:
        # 每次推送 1-3 个字符
        i = 0
        while i < len(segment):
            chunk_size = random.randint(1, 3)
            chunk = segment[i: i + chunk_size]
            i += chunk_size
            # SSE 格式：data: 内容\n\n
            yield f"data: {chunk}\n\n"
            # 轻微延迟（15-40ms），模拟打字机效果
            await asyncio.sleep(random.uniform(0.015, 0.04))

    # 发送结束信号
    yield "data: [DONE]\n\n"


async def _run_summarizer(state):
    """后台任务包装：使用独立的 DB 会话调用 summarizer_agent，静默处理异常"""
    from .database import SessionLocal
    db = SessionLocal()
    try:
        await summarizer_agent(state, db)
    except Exception as e:
        # Summarizer 失败不影响用户体验，只记录日志
        logger.error("[Summarizer] 后台任务执行失败: %s", e, exc_info=True)
    finally:
        db.close()


# ================================================================== #
#  情绪打卡接口                                                        #
# ================================================================== #

@app.post(
    "/api/mood",
    response_model=MoodCheckInResponse,
    tags=["情绪打卡"],
    summary="每日情绪打卡",
)
async def mood_check_in(
    payload: MoodCheckInRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    effective_user_id = current_user.id if current_user else payload.user_id
    """
    用户点击情绪指示灯后触发，记录当日情绪状态。

    逻辑：
    1. 检查今日是否已打卡（幂等设计，今日已打卡则更新情绪）
    2. 若情绪负面（压力山大/有点疲惫），调用 Companion Agent 生成一条鼓励语
    3. 将鼓励语与情绪记录一并存库并返回
    """
    record_date = payload.record_date or date.today()

    existing = (
        db.query(MoodRecord)
        .filter(
            MoodRecord.user_id == effective_user_id,
            MoodRecord.record_date == record_date,
        )
        .first()
    )

    # ---- 生成 AI 鼓励语 ---- #
    ai_message = await _generate_cheer_up_message(payload.mood_state, effective_user_id)

    if existing:
        # 更新已有打卡记录
        existing.mood_state = payload.mood_state.value
        existing.ai_cheer_up_message = ai_message
        db.commit()
        db.refresh(existing)
        mood_record = existing
    else:
        # 新建打卡记录
        mood_record = MoodRecord(
            user_id=effective_user_id,
            record_date=record_date,
            mood_state=payload.mood_state.value,
            ai_cheer_up_message=ai_message,
        )
        db.add(mood_record)
        db.commit()
        db.refresh(mood_record)

    return MoodCheckInResponse(
        success=True,
        mood_record=MoodRecordRead.model_validate(mood_record),
        ai_message=ai_message,
    )


async def _generate_cheer_up_message(mood: MoodState, user_id: str) -> str:
    """
    根据情绪状态生成鼓励语。
    正面情绪使用固定模板（节省 LLM 调用），负面情绪调用 LLM 生成个性化回应。
    """
    from .utils.llm_config import get_llm
    from langchain.schema import HumanMessage, SystemMessage

    templates = {
        MoodState.ENERGETIC: "今天状态超棒！继续保持，离目标又近了一步 💪",
    }

    if mood in templates:
        return templates[mood]

    # 负面情绪：调用 LLM 生成温暖回应
    mood_label = mood.value
    try:
        llm = get_llm(temperature=0.8)
        response = await asyncio.to_thread(
            llm.invoke,
            [
                SystemMessage(content="你是一位温暖有力量的朋友，用 2-3 句话安慰并鼓励对方，不超过 80 字。"),
                HumanMessage(content=f"用户今天的状态是：{mood_label}，请给他/她一句走心的鼓励。"),
            ],
        )
        return response.content.strip()
    except Exception as e:
        logger.warning("生成鼓励语失败: %s", e)
        return "不管今天多难，你都撑过来了。明天会更好的 🌟"


# ================================================================== #
#  开发环境直接启动                                                    #
# ================================================================== #
if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=os.getenv("APP_HOST", "0.0.0.0"),
        port=int(os.getenv("APP_PORT", "8000")),
        reload=os.getenv("APP_DEBUG", "true").lower() == "true",
        log_level="info",
    )
