"""
schemas.py — Pydantic 数据校验与序列化模型
职责：
  1. 定义 API 请求体 (Request) 和响应体 (Response) 的数据结构
  2. 与 models.py 中的 SQLAlchemy ORM 模型形成分层，互不污染
  3. 提供字段级别的校验逻辑（如情绪状态枚举值限制）

分组：
  - GraphState        : LangGraph 全局共享状态（核心！）
  - UserProfile       : 用户画像的增删改查模型
  - MoodRecord        : 情绪打卡的增删改查模型
  - Chat              : 聊天接口的请求/响应模型
"""

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Annotated, Any, Optional

from pydantic import BaseModel, Field, field_validator


# ================================================================== #
#  枚举定义                                                            #
# ================================================================== #

class MoodState(str, Enum):
    """
    情绪状态枚举，与前端三色指示灯严格对应。
    继承 str 是为了让 JSON 序列化时直接输出字符串，而非枚举对象。
    """
    ENERGETIC = "干劲满满"   # 🟢 对应 Router Agent → Profiler Agent
    TIRED     = "有点疲惫"   # 🟡 对应 Router Agent → Companion Agent（轻度安抚）
    STRESSED  = "压力山大"   # 🔴 对应 Router Agent → Companion Agent（优先安抚）


class IndustryType(str, Enum):
    """用户所属行业枚举"""
    IT      = "IT"
    FINANCE = "金融"
    OTHER   = "其他"


# ================================================================== #
#  GraphState — LangGraph 全局状态（Multi-Agent 共享）                  #
# ================================================================== #

class ChatMessage(BaseModel):
    """单条对话消息，用于构建 chat_history 列表"""
    role: str = Field(..., description="角色：user 或 assistant")
    content: str = Field(..., description="消息内容")


class GraphState(BaseModel):
    """
    LangGraph StateGraph 的全局共享状态。
    图中每个 Agent 节点读取并修改这一状态，实现松耦合通信。

    设计原则：
    - 字段尽量扁平，避免深层嵌套导致 LangGraph 更新困难
    - 需要追加的列表字段（如 chat_history）使用 Annotated + operator.add 注解（在 agent_graph.py 中配置）
    - final_reply 是唯一的"管道出口"，最终写入此字段后由 FastAPI 流式返回
    """
    # --- 用户上下文 ---
    user_id: str = Field(..., description="当前对话用户的 UUID")

    # --- 对话历史（所有轮次的消息列表，Agent 追加不覆盖） ---
    chat_history: list[ChatMessage] = Field(
        default_factory=list,
        description="完整的多轮对话历史",
    )

    # --- 前端传入的情绪状态（每轮更新） ---
    current_emotion: MoodState = Field(
        default=MoodState.ENERGETIC,
        description="当前情绪：由前端情绪指示灯按钮决定",
    )

    # --- 从数据库加载的缺失槽位列表（Router Agent 路由依据） ---
    missing_slots: list[str] = Field(
        default_factory=list,
        description="仍待填写的画像槽位，如 ['target_role', 'expected_salary']",
    )

    # --- 当前轮次用户输入的原始文本 ---
    user_input: str = Field(default="", description="当前轮次用户输入")

    # --- Router Agent 决策的下一跳 Agent 名称 ---
    next_agent: str = Field(
        default="profiler",
        description="Router 路由决策：profiler | companion",
    )

    # --- 最终回复（由 Profiler 或 Companion 写入，FastAPI 流式返回此内容） ---
    final_reply: str = Field(
        default="",
        description="本轮 AI 最终回复内容，写入后触发流式输出",
    )

    # --- Summarizer 提取的结构化实体（异步写库用） ---
    extracted_entities: dict[str, Any] = Field(
        default_factory=dict,
        description="Summarizer 提取的键值对，如 {'target_role': '后端工程师'}",
    )

    # --- RAG 检索到的相关记忆片段（Companion Agent 写入，用于生成回复） ---
    retrieved_memories: list[str] = Field(
        default_factory=list,
        description="从 ChromaDB 检索到的历史记忆文本片段",
    )


# ================================================================== #
#  UserProfile — 用户画像 CRUD 模型                                    #
# ================================================================== #

class UserProfileBase(BaseModel):
    """用户画像公共字段，Create 和 Update 共同继承"""
    industry: Optional[str] = Field(None, description="所在行业：IT / 金融 / 其他")
    mbti_type: Optional[str] = Field(None, min_length=4, max_length=4, description="MBTI 类型，4位大写字母")
    target_role: Optional[str] = Field(None, description="目标岗位")
    expected_salary: Optional[str] = Field(None, description="期望薪资范围，如 20k-30k")
    core_skills: Optional[list[str]] = Field(default_factory=list, description="核心技能列表")
    pain_points: Optional[list[str]] = Field(default_factory=list, description="求职痛点列表")

    @field_validator("mbti_type", mode="before")
    @classmethod
    def normalize_mbti(cls, v: Optional[str]) -> Optional[str]:
        """MBTI 类型统一转大写，如 'intj' → 'INTJ'"""
        return v.upper() if v else v


class UserProfileCreate(UserProfileBase):
    """创建用户画像时的请求模型（user_id 由服务端生成）"""
    user_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="用户唯一 ID，由服务端生成",
    )


class UserProfileUpdate(UserProfileBase):
    """更新用户画像时的请求模型（所有字段均可选）"""
    is_profile_complete: Optional[bool] = Field(
        None,
        description="手动标记画像是否完整（通常由系统自动判断）",
    )


class UserProfileRead(UserProfileBase):
    """读取用户画像时的响应模型（含所有数据库字段）"""
    user_id: str
    is_profile_complete: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}  # 允许从 ORM 对象直接构造


# ================================================================== #
#  MoodRecord — 情绪打卡 CRUD 模型                                     #
# ================================================================== #

class MoodRecordCreate(BaseModel):
    """情绪打卡请求模型"""
    user_id: str = Field(..., description="打卡用户 ID")
    mood_state: MoodState = Field(..., description="情绪状态枚举值")
    record_date: Optional[date] = Field(
        default=None,
        description="打卡日期，默认为今天（服务端填充）",
    )

    @field_validator("record_date", mode="before")
    @classmethod
    def default_today(cls, v: Optional[date]) -> date:
        """record_date 未传时默认取今天"""
        return v if v is not None else date.today()


class MoodRecordRead(BaseModel):
    """情绪打卡响应模型"""
    id: int
    user_id: str
    mood_state: MoodState
    record_date: date
    ai_cheer_up_message: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ================================================================== #
#  Chat — 聊天接口请求/响应模型                                         #
# ================================================================== #

class ChatRequest(BaseModel):
    """
    POST /api/chat 请求体。
    前端每轮对话发送此结构，包含用户消息和当前情绪状态。
    """
    user_id: str = Field(..., description="用户唯一 ID")
    message: str = Field(..., min_length=1, max_length=2000, description="用户输入内容")
    current_emotion: MoodState = Field(
        default=MoodState.ENERGETIC,
        description="情绪指示灯状态，由前端切换按钮决定",
    )
    # 前端维护的对话历史（最近 N 轮），用于构建 LLM 上下文
    chat_history: list[ChatMessage] = Field(
        default_factory=list,
        description="对话历史列表，建议传最近 10 条",
    )


class MoodCheckInRequest(BaseModel):
    """
    POST /api/mood 情绪打卡请求体。
    用于用户主动打卡；打卡后系统可触发 Companion Agent 生成鼓励语。
    """
    user_id: str = Field(..., description="用户唯一 ID")
    mood_state: MoodState = Field(..., description="本次打卡情绪状态")
    record_date: Optional[date] = Field(
        default=None,
        description="打卡日期，默认今天",
    )


class MoodCheckInResponse(BaseModel):
    """POST /api/mood 响应体"""
    success: bool
    mood_record: MoodRecordRead
    ai_message: str = Field(description="Companion Agent 生成的当日鼓励语")


# ================================================================== #
#  Auth — 注册 / 登录 / 用户信息                                       #
# ================================================================== #

class UserRegister(BaseModel):
    """POST /auth/register 注册请求体"""
    username:   str = Field(..., min_length=2, max_length=32)
    email:      str = Field(..., pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password:   str = Field(..., min_length=6, max_length=64)
    real_name:  Optional[str] = None
    phone:      Optional[str] = None
    gender:     Optional[str] = None
    school:     Optional[str] = None
    department: Optional[str] = None


class UserLogin(BaseModel):
    """POST /auth/login 登录请求体"""
    username: str
    password: str


class TokenResponse(BaseModel):
    """登录成功响应：返回 JWT 和用户基本信息"""
    access_token: str
    token_type:   str = "bearer"
    user_id:      str
    username:     str
    is_first_login: bool


class UserPublic(BaseModel):
    """用户公开信息（前端显示用，不含敏感字段）"""
    id:            str
    username:      str
    email:         str
    real_name:     Optional[str] = None
    phone:         Optional[str] = None
    gender:        Optional[str] = None
    school:        Optional[str] = None
    department:    Optional[str] = None
    avatar_url:    Optional[str] = None
    is_first_login: bool
    created_at:    datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    """PATCH /auth/me 可修改的显式字段"""
    real_name:  Optional[str] = None
    phone:      Optional[str] = None
    gender:     Optional[str] = None
    school:     Optional[str] = None
    department: Optional[str] = None
    avatar_url: Optional[str] = None


# ================================================================== #
#  Resume — 简历信息                                                   #
# ================================================================== #

class ResumeRead(BaseModel):
    id:          str
    filename:    str
    uploaded_at: datetime
    is_primary:  bool
    parsed_text: Optional[str] = None

    model_config = {"from_attributes": True}


# ================================================================== #
#  Onboarding — 测评对话                                               #
# ================================================================== #

class OnboardingChatRequest(BaseModel):
    """POST /api/onboarding/chat 请求体"""
    user_id: Optional[str] = None   # 由 JWT 提供，此字段保留做向后兼容
    message: str = Field(..., min_length=0, max_length=1000)


class OnboardingStatusResponse(BaseModel):
    """GET /api/onboarding/status 响应体"""
    is_done:        bool
    current_step:   int    # 0~7
    mbti_type:      Optional[str] = None
    holland_code:   Optional[str] = None
    ai_persona:     Optional[str] = None
    mbti_desc:      Optional[str] = None
    holland_desc:   Optional[str] = None


# ================================================================== #
#  UserProfile 扩展 Read（含新增画像字段）                              #
# ================================================================== #

class UserProfileReadFull(UserProfileRead):
    """包含 MBTI / 霍兰德 / Persona 的完整画像响应"""
    mbti_type:     Optional[str] = None
    mbti_desc:     Optional[str] = None
    holland_code:  Optional[str] = None
    career_route:  Optional[str] = None
    career_drive:  Optional[str] = None
    holland_desc:  Optional[str] = None
    ai_persona:    Optional[str] = None
    is_assessment_done: bool = False
    resume_summary: Optional[str] = None

    model_config = {"from_attributes": True}

