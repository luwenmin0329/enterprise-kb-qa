"""
检索前置权限过滤（M3-2）

在 RRF 融合后、取 Top-k 前执行（SDD 3.4.4）：
剔除 allowed_roles 不含 user_role 的候选 chunk。
返回 (保留候选, filtered_by_permission)。

红线（CLAUDE.md 关键设计约束）：
- 必须「RRF 融合 → 前置过滤 → 取 Top-k」；先取 Top-k 再过滤是错的
  （越权 chunk 会顶掉合法候选，导致漏召回）
- 越权 chunk 的日志由调用方（retriever）逐条调用 logger.log_unauthorized 记录
"""
from src.utils.logger import get_logger

logger = get_logger("rag")


def filter_by_roles(candidates: list[dict], user_role: str) -> tuple[list[dict], bool]:
    """按角色过滤候选 chunk。

    参数：
        candidates：RRF 融合后的候选列表（每项含 allowed_roles）
        user_role：constants.py 的 ROLE_* 简称

    返回：
        (kept, filtered_by_permission)
        kept：allowed_roles 含 user_role 的候选（保持原顺序）
        filtered_by_permission：是否剔除了至少一个越权候选。
            API 层据此区分 1003（权限导致为空）与 4002（检索本身为空），
            见 notes/A-rag-plan.md 4.2 的 hybrid_retrieve 契约。
    """
    kept: list[dict] = []
    dropped = False
    for c in candidates:
        if user_role in c.get("allowed_roles", []):
            kept.append(c)
        else:
            dropped = True
    if dropped:
        logger.info(
            "filter_by_roles: user_role=%s 剔除 %d 个越权候选",
            user_role, len(candidates) - len(kept),
        )
    return kept, dropped
