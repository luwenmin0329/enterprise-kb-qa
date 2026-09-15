"""
混合检索模块（M3-1）：向量 + BM25 → RRF 融合 → 前置过滤 → Top-k（SDD 3.4.3）

流程（顺序是红线，不能变）：
    向量 Top-20 + BM25 Top-20（jieba 分词）→ RRF 融合（k=settings.rrf_k）→
    前置权限过滤（prefilter.filter_by_roles）→ 取 Top-k

关键设计：
- 端隔离：向量 / BM25 候选只保留 chunk.endpoint == 传入 endpoint 的（召回即隔离）
- 降级（SDD 13.3 同款思路）：
    - 向量库挂（检索异常）→ 纯 BM25 出候选；BM25 语料独立从 metadata.json 读，不受向量库影响
    - embedding 挂 → query 向量缓存（进程内 dict，按 query 文本）；未命中 → 纯 BM25
- 返回 (results, filtered_by_permission)，空结果语义（API 层区分错误码）：
    results=[] 且 flag=True  → 1003（权限导致为空）
    results=[] 且 flag=False → 4002（检索本身为空）
    契约详见 notes/A-rag-plan.md 4.2
- results 每项 = chunk 元数据（含 content）+ score（RRF 融合分）；
  向量通道命中过的候选额外带 vec_score（Top-1 余弦，置信度 retrieval_score 用）

对应文档：SDD 3.4.3 混合检索 / SDD 3.4.4 前置过滤 / SDD 13.3 降级
"""
import json
import os

import jieba
import numpy as np
from rank_bm25 import BM25Okapi

from src.config.constants import CANDIDATE_TOP_N, RETRIEVAL_SIM_FLOOR
from src.config.settings import BASE_DIR, settings
from src.permissions.prefilter import filter_by_roles
from src.rag.embedding import EmbeddingClient
from src.rag.pipeline import load_or_create_store
from src.rag.vector_store import VectorStore
from src.utils.logger import get_logger, log_unauthorized

logger = get_logger("rag")

# query 向量缓存（embedding 故障时的降级缓存；Demo 为进程内 dict，不落盘）
_QUERY_VEC_CACHE: dict[str, np.ndarray] = {}


def _resolve_store_path(path: str) -> str:
    """相对路径基于项目根目录（与 pipeline 的约定一致）。"""
    if not os.path.isabs(path):
        return str(BASE_DIR / path)
    return path


def _load_chunks_from_metadata() -> list[dict]:
    """从 {vector_store_path}/metadata.json 读全量 chunk（BM25 语料）。

    独立于向量索引读取——向量库挂掉时 BM25 通道仍可用（降级要求）。
    读取失败返回空列表（仅向量通道可用）。
    """
    meta_path = os.path.join(_resolve_store_path(settings.vector_store_path), "metadata.json")
    try:
        with open(meta_path, encoding="utf-8") as f:
            payload = json.load(f)
        return list(payload["metadatas"])
    except Exception as e:
        logger.warning("加载 metadata.json 失败（BM25 语料为空，仅向量通道可用）: %s", e)
        return []


def _extract_resource_id(chunk: dict) -> str:
    """chunk 来源标识 → 资源标识。B 的 source 形如 confluence://after_sales_sop，去协议前缀。"""
    source = str(chunk.get("source", ""))
    return source.split("://", 1)[-1]


class HybridRetriever:
    """混合检索器：向量库 + BM25 语料 + embedding 客户端。"""

    def __init__(
        self,
        store: VectorStore,
        chunks: list[dict] | None = None,
        embedder: EmbeddingClient | None = None,
    ) -> None:
        self.store = store
        self.chunks = chunks if chunks is not None else _load_chunks_from_metadata()
        self.embedder = embedder or EmbeddingClient()
        self._bm25: BM25Okapi | None = None  # 懒构建，import 不触发分词
        self._doc_tokens: list[set] = []     # 每篇 chunk 的分词集合（词重叠判定用）

    # ── 候选通道 ──

    def _vector_candidates(self, query: str, endpoint: str) -> list[tuple[int, dict]]:
        """向量通道候选（Top-20，已按 endpoint 隔离）。

        降级：embedding 失败 → 查 query 向量缓存；向量检索失败 → 空列表（纯 BM25）。
        """
        vec = None
        try:
            vec = self.embedder.encode_query(query)
            _QUERY_VEC_CACHE[query] = vec  # 更新缓存，供 embedding 故障时降级
        except Exception as e:
            logger.warning("embedding 调用失败，尝试 query 向量缓存: %s", e)
            vec = _QUERY_VEC_CACHE.get(query)
        if vec is None:
            return []

        try:
            # Demo 规模（57 条）直接全量取回再隔离；语料变大时换 IVF 类索引预筛
            hits = self.store.query(vec, self.store.size())
        except Exception as e:
            logger.warning("向量检索失败（向量库挂），本通道降级: %s", e)
            return []

        ranked: list[tuple[int, dict]] = []
        for h in hits:
            if h.get("endpoint") != endpoint:
                continue
            vec_score = float(h.get("score", 0.0))
            if vec_score < RETRIEVAL_SIM_FLOOR:  # 相似度过低不算命中（SDD 13.2 → 4002）
                break  # 内积检索按相似度降序，遇到第一个低于下限即可停
            # 保留向量余弦到 vec_score（置信度 retrieval_score 用），融合后统一盖 score
            ranked.append((len(ranked) + 1, {**h, "vec_score": vec_score}))
            if len(ranked) >= CANDIDATE_TOP_N:
                break
        return ranked

    def _get_bm25(self) -> BM25Okapi | None:
        """BM25 索引懒构建（jieba 分词后的语料 + 每篇的分词集合）。"""
        if self._bm25 is None:
            corpus = [jieba.lcut(str(c.get("content", ""))) for c in self.chunks]
            self._doc_tokens = [set(t) for t in corpus]
            self._bm25 = BM25Okapi(corpus) if corpus else None
        return self._bm25

    def _bm25_candidates(self, query: str, endpoint: str) -> list[tuple[int, dict]]:
        """BM25 通道候选（Top-20，已按 endpoint 隔离）。

        准入判定：与 query 存在「有效词集合重叠」才视为命中，分数只用于排序。

        「有效词」定义：jieba 分词后长度 ≥2 的词。过滤掉单字 token 的原因——
        jieba 会把 OOV 词切成单字（如「薛定谔」→ 薛/定/谔），单字参与匹配会产生
        大量虚高命中（「定」几乎出现在所有中文 chunk 里），2 字及以上才是真实词。

        为什么不用分数阈值（如 score > 0）判定命中：
        - BM25 的 idf 在小语料上为负（某词出现在全部文档时），真命中的 chunk
          总分可能是负数，按 0 截断会误杀（Demo 语料几十条，词频集中时必现）；
        - 分数大小受语料规模、文档长度影响，绝对值没有稳定的「命中/未命中」分界，
          而集合重叠是确定性的：共享 ≥1 个有效词 = 命中，否则 = 不命中。
        """
        if not query.strip() or not self.chunks:
            return []
        bm25 = self._get_bm25()
        if bm25 is None:
            return []
        query_tokens = [t for t in jieba.lcut(query) if len(t.strip()) >= 2]  # 有效词：≥2 字
        if not query_tokens:
            return []
        query_set = set(query_tokens)
        scores = bm25.get_scores(query_tokens)
        ranked: list[tuple[int, dict]] = []
        for idx in np.argsort(scores)[::-1]:
            c = self.chunks[int(idx)]
            if c.get("endpoint") != endpoint:
                continue
            if not (query_set & self._doc_tokens[int(idx)]):  # 准入：共享 ≥1 个有效词
                continue
            ranked.append((len(ranked) + 1, c))
            if len(ranked) >= CANDIDATE_TOP_N:
                break
        return ranked

    # ── 融合与过滤 ──

    @staticmethod
    def _rrf_fuse(
        vec_ranked: list[tuple[int, dict]],
        bm25_ranked: list[tuple[int, dict]],
        k: int,
    ) -> list[dict]:
        """RRF 融合：score = Σ 1/(k + rank)，rank 从 1 起；按融合分降序。

        同 chunk 出现在两个通道时合并为一项；向量通道先登记，保住 vec_score。
        """
        fused_scores: dict[str, float] = {}
        chunk_by_id: dict[str, dict] = {}
        for ranked in (vec_ranked, bm25_ranked):
            for rank, c in ranked:
                cid = c["chunk_id"]
                fused_scores[cid] = fused_scores.get(cid, 0.0) + 1.0 / (k + rank)
                chunk_by_id.setdefault(cid, c)
        return [
            {**chunk_by_id[cid], "score": round(score, 6)}
            for cid, score in sorted(fused_scores.items(), key=lambda kv: kv[1], reverse=True)
        ]

    def retrieve(
        self,
        query: str,
        user_role: str,
        endpoint: str,
        top_k: int = 5,
        user_id: str | int | None = None,
    ) -> tuple[list[dict], bool]:
        """混合检索：向量 Top-20 + BM25 Top-20 → RRF → 前置过滤 → Top-k。

        返回 (results, filtered_by_permission)：
        - results：通过前置过滤的 Top-k；每项 = chunk 元数据 + score（RRF 分），
          向量通道命中过的候选额外带 vec_score
        - filtered_by_permission：本次召回是否剔除过越权 chunk（逐条写越权日志）
        """
        vec_ranked = self._vector_candidates(query, endpoint)
        bm25_ranked = self._bm25_candidates(query, endpoint)
        if not vec_ranked and not bm25_ranked:
            logger.info("hybrid_retrieve: 两通道均无候选（query=%s endpoint=%s）", query[:30], endpoint)
            return [], False

        fused = self._rrf_fuse(vec_ranked, bm25_ranked, settings.rrf_k)
        kept, filtered = filter_by_roles(fused, user_role)
        if filtered:
            kept_ids = {c["chunk_id"] for c in kept}
            for c in fused:
                if c["chunk_id"] not in kept_ids:
                    log_unauthorized(
                        user_id=user_id,
                        user_role=user_role,
                        chunk_id=c["chunk_id"],
                        allowed_roles=list(c.get("allowed_roles", [])),
                        endpoint=endpoint,
                        resource_id=_extract_resource_id(c),
                    )
        return kept[:top_k], filtered


# ── 模块级单例与入口 ──

_retriever: HybridRetriever | None = None


def _get_retriever() -> HybridRetriever:
    global _retriever
    if _retriever is None:
        _retriever = HybridRetriever(load_or_create_store())
    return _retriever


def hybrid_retrieve(
    query: str,
    user_role: str,
    endpoint: str,
    top_k: int = 5,
    user_id: str | int | None = None,
) -> tuple[list[dict], bool]:
    """混合检索入口（Agent 层唯一入口）。返回 (results, filtered_by_permission)。

    位置参数契约：hybrid_retrieve(query, user_role, endpoint, top_k=5)。
    user_id（可选）：越权日志的用户 ID。State 里没有 user_id 字段，本参数供
    API / Agent 层拿到登录态身份后透传（写入 SQLite unauthorized_log 的 user_id 列）；
    不传时该列为空。
    """
    return _get_retriever().retrieve(query, user_role, endpoint, top_k=top_k, user_id=user_id)
