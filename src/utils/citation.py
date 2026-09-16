"""
引用生成模块（M3-10~12；C 的前端渲染引用块用）

- build_references：检索结果 → reference_list（追加到 State.reference_list）
- source_label：来源 + 版本的人读标签（生成 prompt 里标注出处用）

reference_list 每项字段约定（与 C 对齐，2026-09-16）：
    {chunk_id, doc_id, source, version, snippet}
- source / version：文档来源与版本号（员工端回答强制引用的依据）
- snippet：内容前 80 字（前端 hover / 展开用）
"""
from src.utils.logger import get_logger

logger = get_logger("rag")

_SNIPPET_LEN = 80


def source_label(chunk: dict) -> str:
    """「来源名 v版本」的人读标签。source 形如 confluence://after_sales_sop，去协议前缀。"""
    source = str(chunk.get("source", "")).split("://", 1)[-1]
    version = str(chunk.get("version", ""))
    return f"{source} v{version}" if version else source


def build_references(results: list[dict], max_refs: int = 3) -> list[dict]:
    """检索结果 → reference_list（最多 max_refs 项，保序）。"""
    refs = []
    for r in results[:max_refs]:
        content = str(r.get("content", ""))
        refs.append({
            "chunk_id": r.get("chunk_id", ""),
            "doc_id": r.get("doc_id", ""),
            "source": r.get("source", ""),
            "version": r.get("version", ""),
            "snippet": content[:_SNIPPET_LEN],
        })
    return refs
