"""
resume_parser.py — PDF 简历解析服务
使用 PyMuPDF（fitz）提取 PDF 文本，再调用 LLM 生成关键信息摘要写入 user_profiles。
"""

import asyncio
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

# 简历文件上传目录
UPLOAD_DIR = Path(os.getenv("RESUME_UPLOAD_DIR", "./uploads/resumes"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def extract_text_from_pdf(file_path: str) -> str:
    """
    使用 PyMuPDF (fitz) 提取 PDF 全文。
    Returns: 提取出的纯文本字符串；失败时返回空字符串。
    """
    try:
        import fitz  # pymupdf
        doc = fitz.open(file_path)
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text("text"))
        doc.close()
        return "\n".join(text_parts).strip()
    except Exception as e:
        logger.warning("PDF 文本提取失败 (%s): %s", file_path, e)
        return ""


async def generate_resume_summary(raw_text: str) -> str:
    """
    调用 LLM 将简历原始文本压缩为结构化摘要（200字内）。
    供 Companion / Profiler Agent 注入上下文使用。
    """
    if not raw_text.strip():
        return ""

    from langchain.schema import HumanMessage
    from ..utils.llm_config import get_llm

    llm = get_llm(temperature=0.0)
    prompt = f"""请从以下简历文本中提取关键信息，输出结构化摘要（不超过200字），格式如下：
教育背景：xxx
工作/实习经历：xxx
核心技能：xxx
项目经历：xxx（如有）
求职意向：xxx（如有）

【简历原文】
{raw_text[:3000]}

直接输出摘要，不要有任何前缀或说明。"""

    try:
        response = await asyncio.to_thread(llm.invoke, [HumanMessage(content=prompt)])
        return response.content.strip()
    except Exception as e:
        logger.warning("简历摘要生成失败: %s", e)
        # LLM 失败时，截取原文前 500 字作为摘要
        return raw_text[:500]


def save_upload_file(file_bytes: bytes, filename: str, user_id: str) -> str:
    """
    将上传的文件字节写入磁盘，返回相对路径。
    文件命名：{user_id}_{filename}（避免冲突）
    """
    safe_name = f"{user_id}_{filename}".replace(" ", "_")
    dest = UPLOAD_DIR / safe_name
    dest.write_bytes(file_bytes)
    return str(dest)
