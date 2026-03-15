"""
jwt.py — JWT 签发与验证工具
- 使用 HS256 算法，密钥从环境变量 JWT_SECRET_KEY 读取
- Token 有效期 7 天（开发调试友好）
"""

import os
from datetime import datetime, timedelta
from typing import Optional

from dotenv import load_dotenv
from jose import JWTError, jwt

load_dotenv(encoding="utf-8")

SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "career-companion-dev-secret-change-in-prod")
ALGORITHM  = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """生成 JWT，payload 中写入 sub（user_id）和过期时间"""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """解码 JWT；如果过期或签名错误返回 None"""
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None
