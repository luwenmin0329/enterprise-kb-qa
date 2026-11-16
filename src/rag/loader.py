"""
Markdown 文档加载器（解析 B 的 M2-4 数据格式：YAML front matter + 正文）

把 B 的 md 文档解析为 chunker.chunk_document 的入参 dict。
front matter 边界：文件开头 `---` 到下一个 `---`（YAML 块，pyyaml 解析）。

字段约定（与 B 已对齐）：
- 必需：doc_id / endpoint / allowed_roles / version —— 缺失抛 ValueError（带文件路径）
- 可选：title / source —— 缺失给默认值（title 默认 doc_id，source 默认 ""）
- 透传：resource / is_active / created_at / updated_at 等 B 侧扩展字段
  （解析到就透传，chunker / pipeline 用不到但不丢信息）

对应文档：SDD 3.4.2 文档入库；与 B 对齐的模拟数据格式（M2-4）
"""
import os
import re
from pathlib import Path

import yaml

from src.utils.logger import get_logger

logger = get_logger("rag")

_REQUIRED_FIELDS = ("doc_id", "endpoint", "allowed_roles", "version")
_PASSTHROUGH_FIELDS = ("resource", "is_active", "created_at", "updated_at")
# 开头 --- 行，YAML 块（非贪婪），结束 --- 行，正文（含正文里的 --- 分隔线，不影响匹配）
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)


def _split_frontmatter(raw: str, path: str) -> tuple[dict, str]:
    """切出 (front matter dict, 正文)。格式不对 / YAML 解析失败抛 ValueError（带路径）。"""
    m = _FRONTMATTER_RE.match(raw)
    if m is None:
        raise ValueError(f"{path}: 未找到 front matter（文件应以 --- 开头，YAML 块以 --- 结束）")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"{path}: front matter YAML 解析失败: {e}") from e
    if not isinstance(meta, dict):
        raise ValueError(f"{path}: front matter 不是 key-value 映射")
    return meta, m.group(2)


def load_markdown(path: str) -> dict:
    """解析单个 md 文件 → chunk_document 入参 dict。

    必需字段（doc_id / endpoint / allowed_roles / version）缺失或为空抛 ValueError；
    title 缺失默认 doc_id，source 缺失默认 ""；
    B 侧扩展字段（resource / is_active / created_at / updated_at）透传。
    """
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    meta, content = _split_frontmatter(raw, path)

    missing = [k for k in _REQUIRED_FIELDS if meta.get(k) in (None, "", [])]
    if missing:
        raise ValueError(f"{path}: front matter 缺少必需字段 {missing}")

    doc: dict = {
        "doc_id": str(meta["doc_id"]),
        "title": str(meta.get("title") or meta["doc_id"]),
        "content": content,
        "source": str(meta.get("source") or ""),
        "allowed_roles": [str(r) for r in meta["allowed_roles"]],
        "endpoint": str(meta["endpoint"]),
        "version": str(meta["version"]),
    }
    for extra in _PASSTHROUGH_FIELDS:
        if extra in meta:
            doc[extra] = meta[extra]
    return doc


def load_directory(dir_path: str) -> list[dict]:
    """递归读取目录下所有 .md 文件 → doc dict 列表（按路径排序，结果稳定）。

    单个文件解析失败：记 ERROR 日志并跳过（不中断整批，便于一次性暴露所有坏文件），
    最后汇总 WARNING；目录不存在抛 FileNotFoundError。
    """
    if not os.path.isdir(dir_path):
        raise FileNotFoundError(f"目录不存在: {dir_path}")

    docs: list[dict] = []
    bad_count = 0
    for p in sorted(Path(dir_path).rglob("*.md")):
        try:
            docs.append(load_markdown(str(p)))
        except ValueError as e:
            bad_count += 1
            logger.error("load_markdown 失败，跳过: %s", e)
    if bad_count:
        logger.warning("load_directory: %d 个文件解析失败，已跳过（详见上方 ERROR 日志）", bad_count)
    logger.info("load_directory: %s → %d 篇文档", dir_path, len(docs))
    return docs
