"""
文档入库管线（M2-14 步 5）

- ingest_documents：原始文档 → chunk_document → 批量编码 → VectorStore.add
  （所有 chunk 一次 encode_texts，逐条调用太慢）
- load_or_create_store：索引目录已有完整文件则 load，否则 new
- 路径默认 settings.vector_store_path，相对路径基于项目根目录

与 B 的协作（已确认 claude-read.md 问题 12）：
B 的 scripts/ingest_documents.py 只做参数解析，入库逻辑调用本模块 ingest_documents。

对应文档：SDD 3.4.2 文档入库 / SDD-SUPPLEMENT 13.2 入库接口契约
"""
import os

from src.config.settings import BASE_DIR, settings
from src.rag.chunker import chunk_document
from src.rag.embedding import EmbeddingClient
from src.rag.vector_store import VectorStore
from src.utils.logger import get_logger

logger = get_logger("rag")


def _resolve_path(path: str) -> str:
    """相对路径基于项目根目录（与 settings 中其他路径的约定一致）。"""
    if not os.path.isabs(path):
        return str(BASE_DIR / path)
    return path


def ingest_documents(docs: list[dict], store: VectorStore | None = None) -> VectorStore:
    """文档入库：docs → chunk_document → 批量编码 → store.add。

    docs 元素格式与 chunker.chunk_document 的 doc 约定一致
    （doc_id / title / content / source / allowed_roles / endpoint / version）。

    批量编码：所有 chunk 一次 encode_texts，不逐条调用（慢，见 embedding.py）。
    无有效 chunk 时直接返回传入的 store（不触发模型加载）。
    """
    store = store if store is not None else VectorStore()

    chunks: list[dict] = []
    for doc in docs:
        chunks.extend(chunk_document(doc))
    if not chunks:
        logger.warning("ingest_documents: 无有效 chunk，跳过编码与入库")
        return store

    client = EmbeddingClient()
    vectors = client.encode_texts([c["content"] for c in chunks])  # 一次批量编码
    store.add(vectors, chunks)
    logger.info("ingest_documents: %d 篇文档 → %d chunks 入库", len(docs), len(chunks))
    return store


def load_or_create_store(path: str | None = None) -> VectorStore:
    """索引目录已含 index.faiss + metadata.json → load；否则返回空 VectorStore（不自动落盘）。"""
    path = _resolve_path(path or settings.vector_store_path)
    if os.path.exists(os.path.join(path, "index.faiss")) and os.path.exists(os.path.join(path, "metadata.json")):
        logger.info("加载已有向量索引: %s", path)
        return VectorStore.load(path)
    logger.info("创建新的空向量库: %s", path)
    return VectorStore()
