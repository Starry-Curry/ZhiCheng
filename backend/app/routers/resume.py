"""
resume.py — 简历上传 / 查询 / 删除路由
POST   /api/resume/upload   — 上传 PDF 简历（multipart/form-data）
GET    /api/resume/list     — 获取用户所有简历
DELETE /api/resume/{id}     — 删除指定简历
"""

import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ..auth.dependencies import get_current_user
from ..database import get_db
from ..models import Resume, User, UserProfile
from ..schemas import ResumeRead
from ..services.resume_parser import (
    extract_text_from_pdf,
    generate_resume_summary,
    save_upload_file,
)

router = APIRouter(prefix="/api/resume", tags=["简历管理"])
logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post("/upload", response_model=ResumeRead, status_code=status.HTTP_201_CREATED,
             summary="上传简历 PDF")
async def upload_resume(
    file: UploadFile = File(..., description="PDF 简历文件"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    上传 PDF 简历，自动完成：
    1. 文件存储到磁盘
    2. PyMuPDF 提取文本
    3. LLM 生成摘要写入 UserProfile.resume_summary
    """
    # 文件类型校验
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="只支持 PDF 格式的简历文件")

    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="文件大小不能超过 10MB")

    # 保存文件
    file_path = save_upload_file(file_bytes, file.filename, current_user.id)
    logger.info("简历文件已保存: %s", file_path)

    # 提取 PDF 文本
    parsed_text = extract_text_from_pdf(file_path)
    logger.info("PDF 文本提取完成，字符数: %d", len(parsed_text))

    # 先把旧的 is_primary 置 False
    db.query(Resume).filter(
        Resume.user_id == current_user.id,
        Resume.is_primary == True,
    ).update({"is_primary": False})

    # 创建简历记录
    resume = Resume(
        user_id=current_user.id,
        filename=file.filename,
        file_path=file_path,
        parsed_text=parsed_text,
        is_primary=True,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    # 异步生成摘要并写入 UserProfile（不阻塞响应）
    if parsed_text:
        try:
            summary = await generate_resume_summary(parsed_text)
            profile = db.query(UserProfile).filter(
                UserProfile.user_id == current_user.id
            ).first()
            if profile:
                profile.resume_summary = summary
                db.commit()
        except Exception as e:
            logger.warning("简历摘要写入失败: %s", e)

    return resume


@router.get("/list", response_model=list[ResumeRead], summary="获取所有简历")
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resumes = db.query(Resume).filter(Resume.user_id == current_user.id)\
                .order_by(Resume.uploaded_at.desc()).all()
    return resumes


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除简历")
def delete_resume(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id,
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="简历不存在")

    db.delete(resume)
    db.commit()
