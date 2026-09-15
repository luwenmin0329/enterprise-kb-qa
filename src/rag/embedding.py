"""
Embedding 向量化封装（M2-13 步 4）

- 模型：BAAI/bge-large-zh-v1.5（中文向量，输出 1024 维）
- 加载方式可配置（settings 读取，不写死）：
    settings.embedding_model_path 非空 → 优先从本地路径加载（网络受限时用）
    否则按 settings.embedding_model 在线下载（sentence-transformers 自动缓存）
- bge 系列官方检索规范：query 编码前加前缀「为这个句子生成表示以用于检索相关文章：」，
  文档 chunk 不加前缀。encode_texts 按文档处理（不加），encode_query 单独加前缀（步 6 用）

对应文档：SDD 3.4.2 / SDD-SUPPLEMENT 1.3
"""
import numpy as np
from sentence_transformers import SentenceTransformer

from src.config.settings import settings
from src.utils.logger import get_logger

logger = get_logger("rag")

# bge 系列官方建议的 query 前缀（检索时 query 加，文档 chunk 不加）
BGE_QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："


class EmbeddingClient:
    """bge-large 向量化客户端。模型懒加载、只加载一次。"""

    def __init__(self) -> None:
        self._model: SentenceTransformer | None = None

    def _load_model(self) -> SentenceTransformer:
        if self._model is None:
            if settings.embedding_model_path:
                # 方案B：本地模型路径优先（网络受限环境）
                logger.info("从本地路径加载 embedding 模型: %s", settings.embedding_model_path)
                self._model = SentenceTransformer(settings.embedding_model_path)
            else:
                # 方案A：在线模型名，首次运行自动下载（约 1.3GB，之后走本地缓存）
                logger.info("在线加载 embedding 模型: %s（首次需下载，约 1.3GB）", settings.embedding_model)
                self._model = SentenceTransformer(settings.embedding_model)
        return self._model

    def encode_texts(self, texts: list[str]) -> np.ndarray:
        """批量编码文档 chunk（不加 query 前缀）。

        返回 shape (len(texts), 1024) 的 float32 数组，已做 L2 归一化
        （步 5/6 向量检索用内积即可等价余弦相似度）。texts 不能为空。
        """
        if not texts:
            raise ValueError("encode_texts: texts 不能为空")
        model = self._load_model()
        return model.encode(texts, normalize_embeddings=True)

    def encode_query(self, query: str) -> np.ndarray:
        """编码检索 query：按 bge 官方规范加前缀（步 6 混合检索用）。

        返回 shape (1024,) 的 float32 数组，已归一化。
        """
        model = self._load_model()
        return model.encode([BGE_QUERY_PREFIX + query], normalize_embeddings=True)[0]
