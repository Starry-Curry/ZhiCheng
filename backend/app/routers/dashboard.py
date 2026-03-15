"""
dashboard.py — Dashboard 主页数据接口
news / jobs / calendar / tasks 仍为 Mock；
stats（能力雷达）读取用户真实 core_skills（由 Summarizer Agent 从对话中提取写库）。
"""

from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth.dependencies import get_current_user
from ..database import get_db
from ..models import User, UserProfile

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _skill_score(skill: str) -> int:
    """基于技能名生成确定性分数 55~80，避免所有轴显示同一数值。"""
    return 55 + (sum(ord(c) for c in skill) % 26)


@router.get("/news", summary="行业资讯（Mock）")
def get_news(current_user: User = Depends(get_current_user)):
    return [
        {"id": 1, "title": "2025 届秋招：互联网大厂 HC 整体回暖，算法/数据岗需求最旺", "source": "脉脉职言", "date": "2026-03-06", "tag": "IT", "hot": True},
        {"id": 2, "title": "高盛、摩根士丹利2025实习项目开放申请，截止日期3月31日", "source": "华尔街见闻", "date": "2026-03-05", "tag": "金融", "hot": True},
        {"id": 3, "title": "字节跳动春招开启，后端/前端/产品均有大量录用计划", "source": "Boss直聘", "date": "2026-03-04", "tag": "IT", "hot": False},
        {"id": 4, "title": "量化私募2026年校招 CTA 策略研究员薪资中位数突破30万", "source": "海龟量化圈", "date": "2026-03-03", "tag": "金融", "hot": False},
        {"id": 5, "title": "AI 工程师供需比达1:12，大模型方向竞争相对较小", "source": "CSDN", "date": "2026-03-02", "tag": "IT", "hot": False},
    ]


@router.get("/jobs", summary="推荐 Offer（Mock）")
def get_jobs(current_user: User = Depends(get_current_user)):
    return [
        {"id": 1, "company": "字节跳动", "role": "后端开发工程师（实习）", "salary": "250-300元/天", "match": 92, "location": "北京", "logo": "🏢", "tags": ["Go", "分布式", "大流量"]},
        {"id": 2, "company": "招商证券", "role": "量化研究员（校招）", "salary": "25k-35k", "match": 87, "location": "上海", "logo": "📈", "tags": ["Python", "统计", "因子研究"]},
        {"id": 3, "company": "蚂蚁集团", "role": "算法工程师（实习）", "salary": "300-350元/天", "match": 85, "location": "杭州", "logo": "🐜", "tags": ["机器学习", "推荐系统", "Python"]},
        {"id": 4, "company": "平安科技", "role": "数据分析师（校招）", "salary": "18k-25k", "match": 80, "location": "深圳", "logo": "🛡️", "tags": ["SQL", "数据挖掘", "BI"]},
    ]


@router.get("/calendar", summary="日历事件（Mock）")
def get_calendar(current_user: User = Depends(get_current_user)):
    today = date.today()
    return [
        {"date": str(today - timedelta(days=3)), "type": "mood", "mood": "干劲满满", "title": "心情打卡"},
        {"date": str(today - timedelta(days=2)), "type": "study", "title": "完成 LeetCode 5题"},
        {"date": str(today - timedelta(days=1)), "type": "mood", "mood": "有点疲惫", "title": "心情打卡"},
        {"date": str(today), "type": "interview", "title": "字节跳动一面（16:00）"},
        {"date": str(today + timedelta(days=2)), "type": "deadline", "title": "招商证券简历截止"},
        {"date": str(today + timedelta(days=5)), "type": "study", "title": "系统设计复习"},
        {"date": str(today + timedelta(days=7)), "type": "interview", "title": "蚂蚁集团HR面"},
    ]


@router.get("/tasks", summary="任务规划（Mock）")
def get_tasks(current_user: User = Depends(get_current_user)):
    return {
        "summary": {"total": 12, "done": 5, "in_progress": 3, "todo": 4},
        "items": [
            {"id": 1, "title": "刷完 LeetCode Hot100", "category": "skill", "status": "in_progress", "progress": 60, "priority": 1},
            {"id": 2, "title": "完善项目经历（分布式缓存项目）", "category": "skill", "status": "in_progress", "progress": 40, "priority": 1},
            {"id": 3, "title": "投递字节跳动后端实习", "category": "application", "status": "done", "progress": 100, "priority": 2},
            {"id": 4, "title": "背诵系统设计八股文", "category": "study", "status": "todo", "progress": 0, "priority": 2},
            {"id": 5, "title": "准备量化研究员笔试", "category": "application", "status": "todo", "progress": 0, "priority": 3},
        ],
    }


@router.get("/stats", summary="能力雷达图数据（来自对话提取的真实技能）")
def get_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user.id
    ).first()

    core_skills: list = []
    if profile and profile.core_skills:
        raw = profile.core_skills
        core_skills = raw if isinstance(raw, list) else []

    # 每个技能生成一个确定性得分，最多展示 6 个维度
    radar = [
        {"subject": skill, "value": _skill_score(skill)}
        for skill in core_skills[:6]
    ]

    # 等级判定
    skill_count = len(core_skills)
    if skill_count >= 5 and profile and profile.is_profile_complete:
        level, percentile = "进阶候选人", 68
    elif skill_count >= 2:
        level, percentile = "成长候选人", 45
    else:
        level, percentile = "初级候选人", 20

    return {
        "radar": radar,
        "level": level,
        "percentile": percentile,
    }
