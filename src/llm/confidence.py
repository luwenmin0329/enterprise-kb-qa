"""
置信度计算（M3-4）

confidence = 0.4 * retrieval_score + 0.3 * coverage_score + 0.3 * consistency_score

三分量定义（权重/阈值配置见 constants.py / settings.py）：
- retrieval_score：Top-1 的向量余弦相似度（归一化向量内积，天然 [0,1]，仍做截断防御）。
  向量通道降级（纯 BM25）时结果无 vec_score → 记 0（保守，压低置信度）。
- coverage_score：min(len(results), top_k) / top_k（命中片段数 / 预期片段数）
- consistency_score：Top-3 片段两两 jieba 分词后 Jaccard 相似度取平均（已确认
  claude-read.md 问题 7）；不足 2 个片段记 0。

分级（SDD 3.4.5）：>0.7 高 / 0.4~0.7 中 / <0.4 低；
低置信度：消费者端转人工、员工端提示人工复核（Agent 层处理）。

对应文档：SDD 3.4.5 置信度设计
"""
import jieba

from src.config.constants import (
    CONFIDENCE_LEVEL_HIGH,
    CONFIDENCE_LEVEL_LOW,
    CONFIDENCE_LEVEL_MID,
    CONSISTENCY_TOP_N,
    WEIGHT_CONSISTENCY,
    WEIGHT_COVERAGE,
    WEIGHT_RETRIEVAL,
)
from src.config.settings import settings


def retrieval_score(results: list[dict]) -> float:
    """Top-1 向量余弦相似度，截断到 [0,1]。

    results[0].get("vec_score") 由 retriever 在向量通道命中时写入；
    向量通道降级或 results 为空 → 0.0。
    """
    if not results:
        return 0.0
    score = results[0].get("vec_score", 0.0)
    return max(0.0, min(1.0, float(score)))


def coverage_score(results: list[dict], top_k: int) -> float:
    """覆盖率：min(len(results), top_k) / top_k（预期片段数 = top_k）。"""
    if top_k <= 0:
        return 0.0
    return min(len(results), top_k) / top_k


def consistency_score(results: list[dict], top_n: int = CONSISTENCY_TOP_N) -> float:
    """一致性：Top-N 片段两两 jieba 分词 Jaccard 相似度的平均。

    - 不足 2 个片段 → 0.0（无从比较，保守）
    - 单个片段分词为空 → 该片段的配对比记 0（避免除零）
    """
    top = results[:top_n]
    if len(top) < 2:
        return 0.0
    token_sets = [set(jieba.lcut(str(c.get("content", "")))) for c in top]
    pairs = 0
    total = 0.0
    for i in range(len(top)):
        for j in range(i + 1, len(top)):
            pairs += 1
            inter = token_sets[i] & token_sets[j]
            union = token_sets[i] | token_sets[j]
            total += len(inter) / len(union) if union else 0.0
    return total / pairs


def calc_confidence(retrieval: float, coverage: float, consistency: float) -> float:
    """置信度加权合成（权重来自 constants.py）。"""
    return WEIGHT_RETRIEVAL * retrieval + WEIGHT_COVERAGE * coverage + WEIGHT_CONSISTENCY * consistency


def confidence_level(score: float) -> str:
    """分级：>confidence_high 高 / confidence_mid~confidence_high 中 / <confidence_mid 低。"""
    if score > settings.confidence_high:
        return CONFIDENCE_LEVEL_HIGH
    if score >= settings.confidence_mid:
        return CONFIDENCE_LEVEL_MID
    return CONFIDENCE_LEVEL_LOW


def evaluate(results: list[dict], top_k: int) -> dict:
    """一次算完三分量 + 合成 + 分级（Agent 层调用入口）。

    返回 {confidence, level, retrieval_score, coverage_score, consistency_score}
    """
    r = retrieval_score(results)
    c = coverage_score(results, top_k)
    s = consistency_score(results)
    conf = calc_confidence(r, c, s)
    return {
        "confidence": round(conf, 4),
        "level": confidence_level(conf),
        "retrieval_score": round(r, 4),
        "coverage_score": round(c, 4),
        "consistency_score": round(s, 4),
    }
