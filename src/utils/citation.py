"""
引用生成模块（M3-10~12；C 的前端渲染引用块用）

- build_references：检索结果 → 文档引用（追加到 State.reference_list）
- build_ticket_references：工单结果 → 工单引用（无 doc_id / version，前端据此判别为工单卡片）
- source_label：来源中文标签 + 版本的人读标签（生成 prompt 里标注出处用）
- SOURCE_LABELS：资源标识 → 中文标签映射（未列出的来源回退到标识本身）

文档引用每项字段约定（与 C 对齐，2026-09-16）：
    {chunk_id, doc_id, source, version, snippet, source_label?}
- source：去协议前缀后的来源标识（confluence://after_sales_sop → after_sales_sop）
- source_label：中文标签（如「售后SOP」），可选字段，前端暂不读，详情弹窗可用
- snippet：内容前 80 字（前端点击详情用）

工单引用每项字段约定：
    {ticket_id, solution, dispute_type, result}
- 不加 doc_id / version：C 的 CitationCard 用「doc_id 是否存在」判别文档/工单卡片
"""
from src.utils.logger import get_logger

logger = get_logger("rag")

_SNIPPET_LEN = 80

# 资源标识 → 中文标签（与 constants.py 的 RESOURCE_* 对应；前端详情展示用）
SOURCE_LABELS = {
    "after_sales_sop": "售后SOP",
    "platform_rules": "平台规则",
    "coupon_rules": "券使用规则",
    "coupon_config": "券模板配置",
    "ticket_public": "公开工单",
    "ticket_sensitive": "敏感工单",
    "operation_review": "运营复盘",
    "training_manual": "培训手册",
    "product_data": "商品资料",
    "redemption_stats": "核销统计",
    "consumer_public": "消费者公开规则",
}


def _source_id(source: str) -> str:
    """去协议前缀（confluence://after_sales_sop → after_sales_sop）。"""
    return str(source).split("://", 1)[-1]


def source_label(chunk: dict) -> str:
    """「中文标签 v版本」的人读标签，如「售后SOP v4.1」。

    version 已带 v/V 前缀（如 "v4.1"）时不再加前缀，避免出现 "vv4.1"。
    """
    source_id = _source_id(str(chunk.get("source", "")))
    label = SOURCE_LABELS.get(source_id, source_id)
    version = str(chunk.get("version", ""))
    if not version:
        return label
    if version[0] in ("v", "V"):
        return f"{label} {version}"
    return f"{label} v{version}"


def build_references(results: list[dict], max_refs: int = 3) -> list[dict]:
    """检索结果 → 文档引用列表（最多 max_refs 项，保序）。

    source 去协议前缀；来源在 SOURCE_LABELS 里时附加 source_label 中文标签。
    """
    refs = []
    for r in results[:max_refs]:
        content = str(r.get("content", ""))
        source_id = _source_id(str(r.get("source", "")))
        ref = {
            "chunk_id": r.get("chunk_id", ""),
            "doc_id": r.get("doc_id", ""),
            "source": source_id,
            "version": r.get("version", ""),
            "snippet": content[:_SNIPPET_LEN],
        }
        label = SOURCE_LABELS.get(source_id)
        if label:
            ref["source_label"] = label  # 可选字段：中文标签，前端暂不读
        refs.append(ref)
    return refs


def build_ticket_references(ticket_items: list[dict], max_refs: int = 3) -> list[dict]:
    """工单结果 → 工单引用列表（最多 max_refs 项，按 ticket_id 去重、保序）。

    每项 {ticket_id, solution, dispute_type, result}：
    - 无 doc_id / version 键 → C 的 CitationCard 判别为工单卡片
    - solution 为副文本，dispute_type / result 供点击详情展示
    - 空 ticket_id 的条目跳过（避免空卡片）
    """
    refs = []
    seen: set[str] = set()
    for t in ticket_items:
        tid = str(t.get("ticket_id", ""))
        if not tid or tid in seen:
            continue
        seen.add(tid)
        refs.append({
            "ticket_id": tid,
            "solution": str(t.get("solution", "")),
            "dispute_type": str(t.get("dispute_type", "")),
            "result": str(t.get("result", "")),
        })
        if len(refs) >= max_refs:
            break
    return refs
