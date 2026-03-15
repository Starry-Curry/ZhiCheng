"""
modules.py — 四大模块 Demo 数据接口（行业咨询/职位匹配/学习专区/求职实战）
数据全部为 Mock，接口结构写好供后续对接真实数据。
"""

from fastapi import APIRouter, Depends

from ..auth.dependencies import get_current_user
from ..models import User

router = APIRouter(prefix="/api", tags=["功能模块"])


# ================================================================== #
#  行业咨询                                                            #
# ================================================================== #

@router.get("/industry/list", summary="行业分区列表")
def industry_list(current_user: User = Depends(get_current_user)):
    return [
        {"id": "it", "name": "互联网/IT", "icon": "💻", "hot": True, "sub": ["互联网大厂", "初创科技", "AI/大模型", "云计算", "网络安全"]},
        {"id": "finance", "name": "金融", "icon": "📊", "hot": True, "sub": ["投行/IBD", "量化/对冲基金", "银行", "保险精算", "金融科技"]},
        {"id": "consulting", "name": "咨询", "icon": "🏛️", "hot": False, "sub": ["管理咨询（MBB）", "IT咨询", "战略咨询"]},
        {"id": "manufacturing", "name": "制造业", "icon": "🏭", "hot": False, "sub": ["新能源", "半导体", "汽车", "消费电子"]},
    ]


@router.get("/industry/{sector_id}/articles", summary="行业资讯列表")
def industry_articles(sector_id: str, current_user: User = Depends(get_current_user)):
    articles = {
        "it": [
            {"id": 1, "title": "2026年春招：大厂算法岗盘点与薪资分析", "date": "2026-03-05", "reads": 12400, "summary": "各大厂春招算法岗位详细薪资对比，附面试重点整理..."},
            {"id": 2, "title": "AI大模型落地：2026年最值得关注的10个方向", "date": "2026-03-04", "reads": 8900, "summary": "从RAG到Agent，盘点最具就业潜力的大模型应用方向..."},
            {"id": 3, "title": "字节跳动后端面试高频题汇总（2025届真题）", "date": "2026-03-03", "reads": 25600, "summary": "包含系统设计、场景题、数据库优化等核心考点..."},
        ],
        "finance": [
            {"id": 4, "title": "2026年量化私募招聘全景：薪资vs技术要求", "date": "2026-03-06", "reads": 6700, "summary": "主流量化机构的招聘要求、薪资结构和面试流程全面梳理..."},
            {"id": 5, "title": "投行实习：高盛/摩根VS国内顶级券商，哪个更适合你", "date": "2026-03-04", "reads": 9300, "summary": "从名气、工作强度、转正率多维对比，帮你做决策..."},
        ],
    }
    return articles.get(sector_id, [])


# ================================================================== #
#  职位匹配                                                            #
# ================================================================== #

@router.get("/jobs/recommendations", summary="推荐岗位列表")
def job_recommendations(current_user: User = Depends(get_current_user)):
    return [
        {"id": 1, "company": "字节跳动", "role": "后端开发（实习）", "salary": "250-300/天", "location": "北京", "match": 92, "deadline": "2026-04-01", "logo": "🏢", "tags": ["Go", "分布式"], "description": "负责字节核心业务后端开发，千万级并发场景..."},
        {"id": 2, "company": "招商证券", "role": "量化研究员（校招）", "salary": "25k-35k/月", "location": "上海", "match": 87, "deadline": "2026-03-31", "logo": "📈", "tags": ["Python", "因子研究"], "description": "量化策略研究，参与CTA/多因子策略开发..."},
        {"id": 3, "company": "蚂蚁集团", "role": "算法工程师（实习）", "salary": "300-350/天", "location": "杭州", "match": 85, "deadline": "2026-04-15", "logo": "🐜", "tags": ["ML", "推荐系统"], "description": "支付宝推荐系统优化，亿级用户数据..."},
        {"id": 4, "company": "腾讯", "role": "数据分析师（校招）", "salary": "22k-30k/月", "location": "深圳", "match": 82, "deadline": "2026-03-25", "logo": "🎮", "tags": ["SQL", "A/B测试"], "description": "游戏业务数据分析，用户行为建模..."},
        {"id": 5, "company": "中金公司", "role": "IBD 投行部（校招）", "salary": "面议", "location": "北京", "match": 75, "deadline": "2026-03-20", "logo": "💰", "tags": ["金融建模", "路演"], "description": "参与IPO/并购重组项目，客户接触机会..."},
        {"id": 6, "company": "华为", "role": "软件开发工程师（校招）", "salary": "20k-28k/月", "location": "深圳", "match": 78, "deadline": "2026-04-10", "logo": "📱", "tags": ["C++", "嵌入式"], "description": "终端操作系统核心开发，鸿蒙生态..."},
    ]


# ================================================================== #
#  学习专区                                                            #
# ================================================================== #

@router.get("/learning/resources", summary="学习资源列表")
def learning_resources(current_user: User = Depends(get_current_user)):
    return {
        "categories": ["算法面试", "系统设计", "金融基础", "职场软技能", "简历优化"],
        "featured": [
            {"id": 1, "title": "LeetCode Hot100 系统攻略", "type": "course", "duration": "30小时", "level": "中级", "tags": ["算法", "数据结构"], "progress": 45, "icon": "📚"},
            {"id": 2, "title": "系统设计面试：从入门到大厂", "type": "course", "duration": "20小时", "level": "高级", "tags": ["系统设计", "分布式"], "progress": 20, "icon": "🏗️"},
            {"id": 3, "title": "量化金融 Python 实战", "type": "course", "duration": "15小时", "level": "中级", "tags": ["Python", "量化", "金融"], "progress": 0, "icon": "📊"},
            {"id": 4, "title": "简历亮点挖掘工作坊", "type": "workshop", "duration": "3小时", "level": "入门", "tags": ["简历", "求职技巧"], "progress": 0, "icon": "✍️"},
        ],
        "articles": [
            {"id": 5, "title": "如何在面试中清晰表达项目经历（STAR法则）", "type": "article", "readTime": "8分钟", "tags": ["面试技巧"]},
            {"id": 6, "title": "校招HR最看重的简历细节 Top10", "type": "article", "readTime": "6分钟", "tags": ["简历"]},
        ],
    }


@router.get("/learning/progress", summary="学习进度总览")
def learning_progress(current_user: User = Depends(get_current_user)):
    return {
        "overall_progress": 38,
        "streak_days": 7,
        "total_hours": 42,
        "this_week_hours": 8,
        "badges": ["坚持7天", "算法入门", "系统设计新手"],
    }


# ================================================================== #
#  求职实战                                                            #
# ================================================================== #

@router.get("/practice/overview", summary="求职实战模块总览")
def practice_overview(current_user: User = Depends(get_current_user)):
    return {
        "modules": [
            {
                "id": "mock_interview",
                "title": "模拟面试",
                "desc": "AI 1v1 模拟真实面试场景，实时反馈表现",
                "icon": "🎙️",
                "status": "available",
                "sessions_done": 3,
            },
            {
                "id": "resume_optimize",
                "title": "简历生成与优化",
                "desc": "基于你的画像，AI 生成个性化简历并给出优化建议",
                "icon": "📄",
                "status": "available",
                "sessions_done": 1,
            },
            {
                "id": "ppt_generator",
                "title": "求职 PPT 生成",
                "desc": "上传文档/想法，AI 一键生成专业求职展示 PPT",
                "icon": "🖥️",
                "status": "available",
                "sessions_done": 1,
            },
        ]
    }


@router.get("/practice/mock-interview", summary="模拟面试题目（Mock）")
def mock_interview(current_user: User = Depends(get_current_user)):
    return {
        "session_id": "mock-001",
        "role": "后端开发工程师",
        "company_type": "互联网大厂",
        "questions": [
            {"id": 1, "type": "behavioral", "question": "请介绍一下你最有挑战性的项目经历，遇到了什么困难，是如何解决的？"},
            {"id": 2, "type": "technical", "question": "Redis 和 Memcached 的核心区别是什么？在什么场景下选择 Redis？"},
            {"id": 3, "type": "system_design", "question": "请设计一个短链接生成系统，需要支持每秒 10 万次请求。"},
            {"id": 4, "type": "algorithm", "question": "手写一个 LRU 缓存，要求 get 和 put 时间复杂度均为 O(1)。"},
        ],
    }


@router.get("/practice/resume-tips", summary="简历优化建议（Mock）")
def resume_tips(current_user: User = Depends(get_current_user)):
    return {
        "overall_score": 72,
        "tips": [
            {"type": "error", "section": "项目经历", "content": "缺少量化数据，建议将'优化了系统性能'改为'将接口响应时间从500ms优化至80ms，提升84%'"},
            {"type": "warning", "section": "技能栏", "content": "技能过多且缺乏层次，建议分为'精通/熟练/了解'三档"},
            {"type": "suggestion", "section": "自我描述", "content": "建议添加与目标岗位匹配的关键词，如'高并发''分布式''微服务'"},
        ],
    }


@router.get("/practice/ppt-templates", summary="PPT 模板列表（Mock）")
def ppt_templates(current_user: User = Depends(get_current_user)):
    return [
        {"id": 1, "name": "互联网求职展示", "preview": "🖥️", "desc": "简洁科技风，适合技术岗位投递", "status": "coming_soon"},
        {"id": 2, "name": "金融行业自我介绍", "preview": "📊", "desc": "专业商务风，适合金融/咨询岗", "status": "coming_soon"},
        {"id": 3, "name": "项目经历展示", "preview": "🚀", "desc": "突出技术亮点，适合项目路演", "status": "coming_soon"},
    ]
