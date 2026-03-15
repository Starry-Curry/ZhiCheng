"""
chroma_store.py — ChromaDB 向量存储封装（长时记忆 RAG 层）
职责：
  1. 初始化持久化 ChromaDB 客户端
  2. 提供 add_memory()：将对话摘要/核心事件向量化后存入
  3. 提供 search_memory()：根据当前用户输入检索相关历史记忆
  4. 每位用户使用独立的 Collection，避免记忆污染

ChromaDB Collection 命名规则：
  user_{user_id_无连字符}   例：user_550e8400e29b41d4a716446655440000

Metadata 设计：
  - user_id   : 归属用户
  - timestamp : 写入时间（ISO 格式字符串）
  - topic     : 记忆主题标签，如 "面试经历", "情绪事件", "职业规划"
"""

import os
import uuid
from datetime import datetime
from typing import Optional

import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv
from langchain_community.vectorstores import Chroma
from langchain.schema import Document

from ..utils.llm_config import get_embedding_model

load_dotenv(encoding='utf-8')

# ChromaDB 本地持久化路径
CHROMA_PERSIST_PATH: str = os.getenv("CHROMA_PERSIST_PATH", "./chroma_db")


class ChromaMemoryStore:
    """
    ChromaDB 长时记忆存储封装类。
    每个用户对应一个独立 Collection，通过 Metadata 过滤实现精准检索。

    使用示例：
        store = ChromaMemoryStore()
        store.add_memory(user_id="xxx", text="用户提到面试阿里失败了", topic="面试经历")
        results = store.search_memory(user_id="xxx", query="最近一次面试", top_k=3)
    """

    def __init__(self):
        # 初始化持久化客户端，数据会写入磁盘，重启后不丢失
        self._client = chromadb.PersistentClient(
            path=CHROMA_PERSIST_PATH,
            settings=Settings(anonymized_telemetry=False),  # 关闭匿名数据上报
        )
        # 缓存各用户的 LangChain Chroma 实例，避免重复初始化
        self._stores: dict[str, Chroma] = {}

    def _get_store(self, user_id: str) -> Chroma:
        """
        获取或创建指定用户的向量存储实例。
        Collection 名称中移除连字符，符合 ChromaDB 命名规范。

        Args:
            user_id: 用户 UUID

        Returns:
            Chroma: LangChain 封装的向量存储对象
        """
        if user_id not in self._stores:
            # Collection 名称：user_ + UUID（去掉连字符）
            collection_name = f"user_{user_id.replace('-', '')}"
            self._stores[user_id] = Chroma(
                collection_name=collection_name,
                embedding_function=get_embedding_model(),
                client=self._client,
            )
        return self._stores[user_id]

    def add_memory(
        self,
        user_id: str,
        text: str,
        topic: str = "general",
        extra_metadata: Optional[dict] = None,
    ) -> str:
        """
        将一条记忆文本向量化后存入对应用户的 Collection。

        Args:
            user_id:        用户 ID
            text:           要存储的文本内容（对话摘要/核心事件）
            topic:          记忆主题标签，便于后续过滤
            extra_metadata: 额外的 Metadata 字段（可选）

        Returns:
            str: 新写入的 Document ID
        """
        store = self._get_store(user_id)

        # 构造 Metadata
        metadata = {
            "user_id": user_id,
            "timestamp": datetime.utcnow().isoformat(),
            "topic": topic,
        }
        if extra_metadata:
            metadata.update(extra_metadata)

        # 构造 LangChain Document
        doc_id = str(uuid.uuid4())
        document = Document(
            page_content=text,
            metadata=metadata,
        )

        # 写入向量库（自动完成嵌入）
        store.add_documents(documents=[document], ids=[doc_id])
        return doc_id

    def search_memory(
        self,
        user_id: str,
        query: str,
        top_k: int = 3,
        topic_filter: Optional[str] = None,
    ) -> list[str]:
        """
        根据 query 检索与当前对话最相关的历史记忆片段。
        Companion Agent 在生成回复前调用此方法，将记忆内容注入 Prompt。

        Args:
            user_id:      用户 ID
            query:        查询文本（通常是用户当前输入）
            top_k:        返回最相关的前 K 条，默认 3
            topic_filter: 按主题标签过滤（可选），如只检索 "面试经历"

        Returns:
            list[str]: 相关记忆文本列表（纯文本，已去掉 Metadata）
        """
        store = self._get_store(user_id)

        # 构造 Chroma 过滤条件（where 参数）
        where_filter = {"user_id": user_id}
        if topic_filter:
            where_filter["topic"] = topic_filter

        try:
            docs = store.similarity_search(
                query=query,
                k=top_k,
                filter=where_filter,
            )
            return [doc.page_content for doc in docs]
        except Exception:
            # 当 Collection 为空（新用户）时，ChromaDB 会抛异常，直接返回空列表
            return []

    def delete_user_memory(self, user_id: str) -> None:
        """
        删除指定用户的所有记忆（GDPR 数据删除场景）。

        Args:
            user_id: 用户 ID
        """
        collection_name = f"user_{user_id.replace('-', '')}"
        try:
            self._client.delete_collection(collection_name)
            # 同时清除本地缓存
            self._stores.pop(user_id, None)
        except Exception:
            pass  # Collection 不存在时静默忽略


# ------------------------------------------------------------------ #
#  全局单例，供所有 Agent 直接 import 使用                              #
# ------------------------------------------------------------------ #
chroma_store = ChromaMemoryStore()
