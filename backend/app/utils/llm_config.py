"""
llm_config.py — 阿里百炼千问系列大模型统一配置
职责：
  1. 从环境变量读取 API Key 和模型名
  2. 封装对话 LLM（ChatOpenAI 适配阿里百炼 OpenAI 兼容接口）
  3. 封装嵌入模型（用于 ChromaDB 向量化）
  4. 对外暴露单例对象，避免重复初始化

阿里百炼 OpenAI 兼容接口说明：
  Base URL : https://dashscope.aliyuncs.com/compatible-mode/v1
  认证方式 : Bearer Token (即 DASHSCOPE_API_KEY)
  兼容模型 : qwen-plus / qwen-max / qwen-turbo / qwen-long 等
"""

import os
from functools import lru_cache
from typing import List

from dotenv import load_dotenv
from langchain_core.embeddings import Embeddings
from langchain_openai import ChatOpenAI
from openai import OpenAI

load_dotenv(encoding='utf-8')

# ------------------------------------------------------------------ #
#  基础配置读取                                                         #
# ------------------------------------------------------------------ #
DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")
LLM_MODEL_NAME: str = os.getenv("LLM_MODEL_NAME", "qwen-plus")
EMBEDDING_MODEL_NAME: str = os.getenv("EMBEDDING_MODEL_NAME", "text-embedding-v3")
LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.7"))
LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "2048"))

# 阿里百炼 OpenAI 兼容接口的 Base URL
DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


# ------------------------------------------------------------------ #
#  LLM 工厂函数（lru_cache 保证全局单例）                               #
# ------------------------------------------------------------------ #

@lru_cache(maxsize=1)
def get_llm(
    temperature: float = LLM_TEMPERATURE,
    model: str = LLM_MODEL_NAME,
    streaming: bool = False,
) -> ChatOpenAI:
    """
    获取对话 LLM 实例（全局单例）。
    streaming=True 时启用流式输出，供 FastAPI StreamingResponse 使用。

    Args:
        temperature: 采样温度，越高越有创意，越低越保守
        model:       模型名称，默认 qwen-plus
        streaming:   是否开启流式输出

    Returns:
        ChatOpenAI: 已配置好的 LLM 对象
    """
    if not DASHSCOPE_API_KEY:
        raise EnvironmentError(
            "DASHSCOPE_API_KEY 未设置！请在 .env 中配置阿里百炼 API Key。"
        )

    return ChatOpenAI(
        model=model,
        temperature=temperature,
        max_tokens=LLM_MAX_TOKENS,
        streaming=streaming,
        openai_api_key=DASHSCOPE_API_KEY,
        openai_api_base=DASHSCOPE_BASE_URL,
        # 请求超时：普通对话 60s，避免网络波动导致无限等待
        request_timeout=60,
    )


class _DashScopeEmbeddings(Embeddings):
    """
    自定义嵌入类，直接通过 openai 客户端调用 DashScope 嵌入 API。
    绕开 langchain_openai 的 tiktoken 批处理逻辑，避免 input.contents 格式错误。
    """

    def __init__(self, model: str, api_key: str, base_url: str):
        self._model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        response = self._client.embeddings.create(
            model=self._model,
            input=texts,
            encoding_format="float",
        )
        return [item.embedding for item in response.data]

    def embed_query(self, text: str) -> List[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def get_embedding_model() -> _DashScopeEmbeddings:
    """
    获取文本嵌入模型实例（全局单例）。
    用于将对话文本向量化后存入 ChromaDB，实现语义检索（RAG）。

    Returns:
        OpenAIEmbeddings: 已配置好的嵌入模型对象
    """
    if not DASHSCOPE_API_KEY:
        raise EnvironmentError(
            "DASHSCOPE_API_KEY 未设置！请在 .env 中配置阿里百炼 API Key。"
        )

    return _DashScopeEmbeddings(
        model=EMBEDDING_MODEL_NAME,
        api_key=DASHSCOPE_API_KEY,
        base_url=DASHSCOPE_BASE_URL,
    )
