"""
router.py — 认证路由：注册 / 登录 / 获取当前用户 / 修改资料
POST /auth/register
POST /auth/login
GET  /auth/me
PATCH /auth/me
"""

import logging

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, UserProfile
from ..schemas import (
    TokenResponse,
    UserLogin,
    UserPublic,
    UserRegister,
    UserUpdate,
)
from .dependencies import get_current_user
from .jwt import create_access_token

router = APIRouter(prefix="/api/auth", tags=["认证"])
logger = logging.getLogger(__name__)

# 密码哈希（直接使用 bcrypt，避免 passlib 与 bcrypt 4.x 的兼容问题）
def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def _verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED,
             summary="用户注册")
def register(payload: UserRegister, db: Session = Depends(get_db)):
    """
    新用户注册。
    1. 检查用户名 / 邮箱唯一性
    2. 创建 User 记录并同步创建初始 UserProfile
    3. 返回 JWT + 用户基本信息（is_first_login=True 触发前端跳转 Onboarding）
    """
    # 唯一性校验
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=409, detail="用户名已被注册")
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="邮箱已被注册")

    # 创建 User
    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=_hash_password(payload.password),
        real_name=payload.real_name,
        phone=payload.phone,
        gender=payload.gender,
        school=payload.school,
        department=payload.department,
        is_first_login=True,
    )
    db.add(user)
    db.flush()  # 先 flush 拿到 user.id，再创建 UserProfile

    # 同步创建初始空白 UserProfile
    profile = UserProfile(
        user_id=user.id,
        core_skills=[],
        pain_points=[],
    )
    db.add(profile)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": user.id})
    logger.info("新用户注册成功: %s (id=%s)", user.username, user.id)

    return TokenResponse(
        access_token=token,
        user_id=user.id,
        username=user.username,
        is_first_login=user.is_first_login,
    )


@router.post("/login", response_model=TokenResponse, summary="用户登录")
def login(payload: UserLogin, db: Session = Depends(get_db)):
    """
    用户名 + 密码登录，返回 JWT。
    is_first_login=True → 前端跳转 Onboarding。
    """
    user = db.query(User).filter(User.username == payload.username).first()
    if not user or not _verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被禁用")

    token = create_access_token({"sub": user.id})
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        username=user.username,
        is_first_login=user.is_first_login,
    )


@router.get("/me", response_model=UserPublic, summary="获取当前用户信息")
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserPublic, summary="修改显式用户信息")
def update_me(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    只允许修改显式个人信息（姓名/电话/学校等）。
    MBTI、霍兰德等画像字段只由 AI 写入，不对外暴露修改接口。
    """
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(current_user, field, val)
    db.commit()
    db.refresh(current_user)
    return current_user
