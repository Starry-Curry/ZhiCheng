"""
models.py - SQLAlchemy ORM models
Tables: User, UserProfile, Resume, MoodRecord, ScheduleEvent, TaskItem
"""
import uuid
from datetime import datetime, date as date_type

from sqlalchemy import (
    Boolean, Column, Date, DateTime,
    ForeignKey, Integer, JSON, String, Text,
)
from sqlalchemy.orm import relationship

from .database import Base


# ================================================================== #
#  User                                                                #
# ================================================================== #
class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username        = Column(String(64),  unique=True, nullable=False)
    email           = Column(String(128), unique=True, nullable=False)
    phone           = Column(String(20),  nullable=True)
    hashed_password = Column(String(256), nullable=False)
    real_name       = Column(String(64),  nullable=True)
    gender          = Column(String(10),  nullable=True)
    school          = Column(String(128), nullable=True)
    department      = Column(String(128), nullable=True)
    avatar_url      = Column(String(512), nullable=True)
    is_first_login  = Column(Boolean, nullable=False, default=True)
    is_active       = Column(Boolean, nullable=False, default=True)
    created_at      = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at      = Column(DateTime, nullable=False, default=datetime.utcnow,
                             onupdate=datetime.utcnow)

    profile         = relationship("UserProfile", back_populates="user",
                                   uselist=False, cascade="all, delete-orphan")
    resumes         = relationship("Resume", back_populates="user",
                                   cascade="all, delete-orphan")
    mood_records    = relationship("MoodRecord", back_populates="user",
                                   cascade="all, delete-orphan")
    schedule_events = relationship("ScheduleEvent", back_populates="user",
                                   cascade="all, delete-orphan")
    task_items      = relationship("TaskItem", back_populates="user",
                                   cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User id={self.id!r} username={self.username!r}>"


# ================================================================== #
#  UserProfile                                                         #
# ================================================================== #
class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    # Career slots (Router Agent routing basis)
    industry            = Column(String(64),  nullable=True)
    target_role         = Column(String(128), nullable=True)
    expected_salary     = Column(String(64),  nullable=True)
    core_skills         = Column(JSON, nullable=False, default=list)
    pain_points         = Column(JSON, nullable=False, default=list)
    is_profile_complete = Column(Boolean, nullable=False, default=False)

    # MBTI assessment
    mbti_type = Column(String(8),  nullable=True)
    mbti_ei   = Column(String(1),  nullable=True)
    mbti_sn   = Column(String(1),  nullable=True)
    mbti_tf   = Column(String(1),  nullable=True)
    mbti_jp   = Column(String(1),  nullable=True)
    mbti_desc = Column(Text,       nullable=True)

    # Holland career profile
    holland_code  = Column(String(4),  nullable=True)
    career_route  = Column(String(32), nullable=True)
    career_drive  = Column(String(32), nullable=True)
    holland_desc  = Column(Text, nullable=True)

    # AI persona
    ai_persona        = Column(String(32), nullable=True, default="balanced_guide")
    is_assessment_done = Column(Boolean, nullable=False, default=False)
    resume_summary    = Column(Text, nullable=True)
    assessment_state  = Column(JSON, nullable=True, default=dict)

    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow,
                        onupdate=datetime.utcnow)

    user = relationship("User", back_populates="profile")

    def get_missing_slots(self) -> list:
        slots = {
            "industry": self.industry,
            "target_role": self.target_role,
            "expected_salary": self.expected_salary,
        }
        return [k for k, v in slots.items() if not v]

    def __repr__(self):
        return (f"<UserProfile user_id={self.user_id!r} "
                f"mbti={self.mbti_type!r} persona={self.ai_persona!r}>")


# ================================================================== #
#  Resume                                                              #
# ================================================================== #
class Resume(Base):
    __tablename__ = "resumes"

    id          = Column(String(36), primary_key=True,
                         default=lambda: str(uuid.uuid4()))
    user_id     = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    filename             = Column(String(256), nullable=False)
    original_filename    = Column(String(256), nullable=True)
    file_path            = Column(String(512), nullable=False)
    parsed_text          = Column(Text, nullable=True)
    summary              = Column(Text, nullable=True)
    uploaded_at          = Column(DateTime, nullable=False, default=datetime.utcnow)
    is_primary           = Column(Boolean, nullable=False, default=True)

    user = relationship("User", back_populates="resumes")


# ================================================================== #
#  MoodRecord                                                          #
# ================================================================== #
MOOD_STATE_CHOICES = ("mood_great", "mood_tired", "mood_stressed")


class MoodRecord(Base):
    __tablename__ = "mood_records"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    user_id     = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    record_date = Column(Date, nullable=False, default=date_type.today)
    mood_state  = Column(String(16), nullable=False)
    ai_cheer_up_message = Column(Text, nullable=True)
    created_at  = Column(DateTime, nullable=False, default=datetime.utcnow)

    user = relationship("User", back_populates="mood_records")


# ================================================================== #
#  ScheduleEvent                                                       #
# ================================================================== #
class ScheduleEvent(Base):
    __tablename__ = "schedule_events"

    id         = Column(String(36), primary_key=True,
                        default=lambda: str(uuid.uuid4()))
    user_id    = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    title      = Column(String(256), nullable=False)
    event_date = Column(Date, nullable=False)
    event_type = Column(String(32), nullable=False, default="general")
    mood       = Column(String(16), nullable=True)
    note       = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    user = relationship("User", back_populates="schedule_events")


# ================================================================== #
#  TaskItem                                                            #
# ================================================================== #
class TaskItem(Base):
    __tablename__ = "task_items"

    id       = Column(String(36), primary_key=True,
                      default=lambda: str(uuid.uuid4()))
    user_id  = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                      nullable=False, index=True)
    title    = Column(String(256), nullable=False)
    category = Column(String(32), nullable=False, default="general")
    status   = Column(String(16), nullable=False, default="todo")
    priority = Column(Integer, default=2)
    due_date = Column(Date, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    user = relationship("User", back_populates="task_items")

