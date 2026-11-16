"""
FAISS 向量库封装（M2-14 步 5）

- IndexFlatIP：内积索引。向量必须 L2 归一化后再 add（embedding.py 已保证归一化），
  此时内积 = 余弦相似度，query 返回的 score 即相似度（越接近 1 越相关）
- 元数据与索引行一一对应，随索引一起持久化
- 持久化布局（选 JSON：中文可读、便于人工排查；元数据含 content 正文）：
    {path}/index.faiss    FAISS 索引二进制
    {path}/metadata.json  元数据列表（utf-8，ensure_ascii=False）

对应文档：SDD 4.2 向量存储设计 / SDD 3.4.3 混合检索（步 6 的上游）
"""
import json
import os

import faiss
import numpy as np

from src.utils.logger import get_logger

logger = get_logger("rag")

_INDEX_FILE = "index.faiss"
_METADATA_FILE = "metadata.json"
_METADATA_VERSION = 1


class VectorStore:
    """FAISS 向量库封装：add / query / save / load / size。"""

    def __init__(self) -> None:
        self._index: faiss.IndexFlatIP | None = None
        self._metadatas: list[dict] = []  # 与索引行一一对应

    @property
    def dim(self) -> int:
        """当前索引向量维度；空库为 0。"""
        return self._index.d if self._index is not None else 0

    def add(self, embeddings: np.ndarray, metadatas: list[dict]) -> None:
        """批量添加向量与元数据。

        embeddings: shape (n, dim) 的 L2 归一化向量（自动转 float32 连续内存）
        metadatas: 长度 n 的 dict 列表（chunk 元数据，见 chunker.build_chunk_metadata）
        """
        if len(embeddings) == 0:
            logger.warning("VectorStore.add: 空批次，跳过")
            return
        if len(embeddings) != len(metadatas):
            raise ValueError(f"embeddings({len(embeddings)}) 与 metadatas({len(metadatas)}) 长度不一致")

        vectors = np.ascontiguousarray(embeddings, dtype=np.float32)
        if self._index is None:
            self._index = faiss.IndexFlatIP(vectors.shape[1])
        if vectors.shape[1] != self.dim:
            raise ValueError(f"向量维度 {vectors.shape[1]} 与索引维度 {self.dim} 不一致")

        self._index.add(vectors)
        self._metadatas.extend(metadatas)
        logger.info("VectorStore.add: +%d 条，当前共 %d 条", len(vectors), self.size())

    def query(self, query_vec: np.ndarray, top_k: int) -> list[dict]:
        """内积检索，返回 [{**metadata, "score": float}, ...]，按 score 降序。

        query_vec: shape (dim,) 的归一化向量；top_k 超出库大小时按实际条数返回；
        空索引返回 []。
        """
        if self.size() == 0:
            return []
        q = np.ascontiguousarray(query_vec, dtype=np.float32).reshape(1, -1)
        if q.shape[1] != self.dim:
            raise ValueError(f"query 维度 {q.shape[1]} 与索引维度 {self.dim} 不一致")

        k = min(top_k, self.size())
        scores, ids = self._index.search(q, k)
        results: list[dict] = []
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0:  # 结果不足 top_k 时 FAISS 用 -1 填充
                continue
            results.append({**self._metadatas[int(idx)], "score": float(score)})
        return results

    def save(self, path: str) -> None:
        """持久化到 {path}/index.faiss + {path}/metadata.json（目录不存在则创建）。"""
        if self.size() == 0:
            raise ValueError("空索引无法保存，请先 add")
        os.makedirs(path, exist_ok=True)
        faiss.write_index(self._index, os.path.join(path, _INDEX_FILE))
        payload = {"version": _METADATA_VERSION, "metadatas": self._metadatas}
        with open(os.path.join(path, _METADATA_FILE), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        logger.info("VectorStore.save: %d 条已保存到 %s", self.size(), path)

    @classmethod
    def load(cls, path: str) -> "VectorStore":
        """从 {path} 加载索引与元数据；文件缺失抛 FileNotFoundError。"""
        index_path = os.path.join(path, _INDEX_FILE)
        meta_path = os.path.join(path, _METADATA_FILE)
        if not (os.path.exists(index_path) and os.path.exists(meta_path)):
            raise FileNotFoundError(
                f"索引文件不完整：需要 {_INDEX_FILE} 与 {_METADATA_FILE}，目录 {path}"
            )

        store = cls()
        store._index = faiss.read_index(index_path)
        with open(meta_path, encoding="utf-8") as f:
            payload = json.load(f)
        store._metadatas = payload["metadatas"]
        if store._index.ntotal != len(store._metadatas):
            raise ValueError(
                f"索引行数 {store._index.ntotal} 与元数据条数 {len(store._metadatas)} 不一致，文件可能损坏"
            )
        logger.info("VectorStore.load: %d 条已从 %s 加载", store.size(), path)
        return store

    def size(self) -> int:
        """当前向量条数。"""
        return self._index.ntotal if self._index is not None else 0
