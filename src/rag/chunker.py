"""
文档预处理 + 分块模块（M2-13 步 4）

- clean_text：去 HTML 标签 / 连续空行 / 常见页眉页脚（页码、分隔线）
- chunk_text：按字符滑窗分块（chunk_size=500 / overlap=50，已确认按字符不按 token，
  见 claude-read.md 问题 3）
- build_chunk_metadata：绑定 chunk 元数据（步 6 的前置权限过滤、端隔离、引用来源都要用）
- chunk_document：原始文档 → chunk 列表（步 5 ingest 管线的上游）

对应文档：SDD 3.4.2 文档预处理与分块
"""
import re

from src.config.settings import settings
from src.utils.logger import get_logger

logger = get_logger("rag")

# chunk_id 规则：{doc_id}_chunk{序号:03d}，同文档序号从 001 递增，稳定可追溯
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_PAGE_FOOTER_RE = re.compile(r"第\s*\d+\s*页(?:\s*共\s*\d+\s*页)?")
_SEPARATOR_LINE_RE = re.compile(r"^\s*[=\-*_]{3,}\s*$", re.MULTILINE)
_BLANK_LINES_RE = re.compile(r"\n{3,}")


def clean_text(text: str) -> str:
    """清洗文档文本。

    处理项（Demo 启发式实现）：
    - 去除 HTML 标签（<p>、<div> 等）
    - 去除常见页脚模式：页码（「第 X 页 共 Y 页」）、整行分隔线（--- / ===）
    - 行首尾去空白，连续空行折叠为单个空行

    其余页面残留杂质（如固定页眉文案）待真实数据到位后按需补充。
    """
    if not text:
        return ""
    text = _HTML_TAG_RE.sub("", text)
    text = _PAGE_FOOTER_RE.sub("", text)
    text = _SEPARATOR_LINE_RE.sub("", text)
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(lines)
    text = _BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    chunk_size: int = settings.chunk_size,
    overlap: int = settings.chunk_overlap,
) -> list[str]:
    """按字符滑窗分块，相邻块共享 overlap 个字符。

    参数默认值来自 settings（chunk_size=500 / overlap=50，已确认）；
    测试可用小值覆盖。尾部剩余不足 overlap+1 时不再切块——
    此时剩余文本已完整包含在前一块的 overlap 区间内，切了反而是重复块。
    """
    if chunk_size <= 0 or overlap < 0:
        raise ValueError(f"chunk_size={chunk_size}, overlap={overlap} 非法")
    if overlap >= chunk_size:
        raise ValueError(f"overlap={overlap} 必须小于 chunk_size={chunk_size}")
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
        if len(text) - start <= overlap:
            break
    return chunks


def build_chunk_metadata(
    doc_id: str,
    seq: int,
    content: str,
    source: str,
    allowed_roles: list[str],
    endpoint: str,
    version: str,
) -> dict:
    """绑定 chunk 元数据，返回 7 字段 dict。

    字段：chunk_id / doc_id / content / source / allowed_roles / endpoint / version
    - chunk_id 规则：{doc_id}_chunk{seq:03d}（seq 从 1 开始）
    - allowed_roles：constants.py 的 ROLE_* 简称列表（前置权限过滤的依据）
    - endpoint：consumer / employee（端隔离依据）
    """
    return {
        "chunk_id": f"{doc_id}_chunk{seq:03d}",
        "doc_id": doc_id,
        "content": content,
        "source": source,
        "allowed_roles": allowed_roles,
        "endpoint": endpoint,
        "version": version,
    }


def chunk_document(doc: dict) -> list[dict]:
    """一篇原始文档 → chunk 列表。

    入参 doc 约定（与 B 的模拟文档、tests/fixtures/*.md 的 frontmatter 一致）：
        {
            "doc_id": str,               # 文档唯一 ID
            "title": str,                # 文档标题（当前不参与分块，仅保留约定）
            "content": str,              # 正文（可含 markdown / html 杂质）
            "source": str,               # 来源（如 after_sales_sop）
            "allowed_roles": list[str],  # 允许角色（ROLE_* 简称）
            "endpoint": str,             # consumer / employee
            "version": str,              # 文档版本号
        }
    流程：clean_text(content) → chunk_text → 逐块 build_chunk_metadata（序号从 1 递增）。
    """
    doc_id = str(doc["doc_id"])
    text = clean_text(str(doc.get("content", "")))
    pieces = chunk_text(text)
    chunks = [
        build_chunk_metadata(
            doc_id=doc_id,
            seq=seq,
            content=piece,
            source=str(doc.get("source", "")),
            allowed_roles=list(doc.get("allowed_roles", [])),
            endpoint=str(doc.get("endpoint", "")),
            version=str(doc.get("version", "")),
        )
        for seq, piece in enumerate(pieces, start=1)
    ]
    logger.info("chunk_document doc_id=%s 清洗后 %d 字 → %d 个 chunk", doc_id, len(text), len(chunks))
    return chunks
