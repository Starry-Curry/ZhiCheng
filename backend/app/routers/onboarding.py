"""
onboarding.py — Onboarding 测评对话路由
POST /api/onboarding/chat   — 单轮测评对话（SSE 流式）
GET  /api/onboarding/status — 查询测评进度
"""

import asyncio
import logging
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..agents.onboarding_agent import onboarding_agent
from ..auth.dependencies import get_current_user
from ..database import get_db
from ..models import User
from ..schemas import OnboardingChatRequest, OnboardingStatusResponse

router = APIRouter(prefix="/api/onboarding", tags=["Onboarding 测评"])
logger = logging.getLogger(__name__)


@router.post("/chat", summary="Onboarding 测评对话（SSE 流式）")
async def onboarding_chat(
    payload: OnboardingChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    接收用户的测评回答，返回下一道题或最终画像报告（SSE 流式输出）。
    user_id 直接从 JWT 获取，无需客户端传入。
    """
    result = await onboarding_agent(
        user_id=current_user.id,
        user_input=payload.message,
        db=db,
    )

    reply = result.get("reply", "")

    async def _stream(text: str) -> AsyncGenerator[str, None]:
        import random
        for char in text:
            # 用字面量 \n（两字符）代替换行，避免 \r 被 SSE 协议解析为行终止符
            safe = '\\n' if char == '\n' else char
            yield f"data: {safe}\n\n"
            await asyncio.sleep(random.uniform(0.005, 0.015))
        yield f"data: [DONE]\n\n"

    return StreamingResponse(
        content=_stream(reply),
        media_type="text/event-stream",
        headers={
            "X-Onboarding-Step":    str(result.get("step", 0)),
            "X-Onboarding-IsDone":  str(result.get("is_done", False)).lower(),
            "Cache-Control":        "no-cache",
            "X-Accel-Buffering":    "no",
        },
    )


@router.get("/status", response_model=OnboardingStatusResponse, summary="查询测评进度")
def onboarding_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """返回当前用户的测评完成状态和已有画像信息"""
    profile = current_user.profile
    if not profile:
        return OnboardingStatusResponse(is_done=False, current_step=0)

    state = profile.assessment_state or {}
    return OnboardingStatusResponse(
        is_done=profile.is_assessment_done,
        current_step=state.get("step", 0),
        mbti_type=profile.mbti_type,
        holland_code=profile.holland_code,
        ai_persona=profile.ai_persona,
        mbti_desc=profile.mbti_desc,
        holland_desc=profile.holland_desc,
    )
