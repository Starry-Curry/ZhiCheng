"""
database.py — SQLAlchemy 数据库连接与会话管理
职责：
  1. 从环境变量读取 PostgreSQL 连接串，创建异步/同步引擎
  2. 提供 get_db() 依赖注入函数，供 FastAPI 路由使用
  3. 暴露 Base（所有 ORM 模型继承自它）和 engine（用于 create_all）
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

# 加载 .env 文件中的环境变量
load_dotenv(encoding='utf-8')

# ------------------------------------------------------------------ #
#  数据库连接串                                                         #
#  格式：postgresql://用户名:密码@主机:端口/数据库名                    #
# ------------------------------------------------------------------ #
DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "sqlite:///./career_companion.db"
)

# 创建同步引擎
# pool_pre_ping=True：每次连接前先 ping，防止连接池中存在失效连接
# SQLite 需要 check_same_thread=False 以支持多线程（FastAPI/uvicorn 使用线程池）
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    echo=False,  # 设为 True 可在控制台打印 SQL，便于调试
    connect_args=_connect_args,
)

# 创建会话工厂
# autocommit=False：手动控制事务，保证数据一致性
# autoflush=False：避免在 query 前意外触发 flush
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ------------------------------------------------------------------ #
#  声明式基类 — 所有 ORM Model 都继承自 Base                           #
# ------------------------------------------------------------------ #
class Base(DeclarativeBase):
    pass


# ------------------------------------------------------------------ #
#  FastAPI 依赖注入函数                                                 #
#  用法：在路由函数参数中写 db: Session = Depends(get_db)               #
# ------------------------------------------------------------------ #
def get_db():
    """
    生成器函数，提供一次性数据库会话。
    请求结束后（无论正常还是异常），finally 块保证会话被关闭，不会泄漏连接。
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
