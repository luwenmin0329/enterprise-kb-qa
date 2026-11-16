# -*- coding: utf-8 -*-
"""
MCP 工具数据加载器（M2-8~M2-11 支撑，B 内部模块）

职责：
- 解析 data/raw/confluence/**/*.md（YAML front matter + 正文）为文档 dict
- 读取 tickets / products / coupons / orders JSON
- 模块级缓存（数据量小，Demo 一次加载）

文档 dict 契约（供 A 的 chunker 复用，字段与 front matter / chunk 元数据对齐）：
    {doc_id, title, source, resource, version, allowed_roles, endpoint,
     is_active, category, content}
"""
import functools
import json
from pathlib import Path

from src.config.settings import BASE_DIR

DATA_DIR = BASE_DIR / "data" / "raw"
CONFLUENCE_DIR = DATA_DIR / "confluence"


# ── front matter 解析（不引 PyYAML，依赖未装）──

def parse_frontmatter(text: str) -> tuple[dict, str]:
    """解析 '---\\nkey: value\\n---\\n正文' 结构，返回 (front_matter_dict, 正文)。

    支持的 value 形态：普通字符串（去引号）、[a, b, c] 列表、true/false 布尔。
    """
    if not text.startswith("---"):
        return {}, text.strip()
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text.strip()
    fm_block = text[3:end]
    body = text[end + 4:].lstrip("\n")
    fm: dict = {}
    for line in fm_block.splitlines():
        if ":" not in line:
            continue
        key, _, raw = line.partition(":")
        key = key.strip()
        raw = raw.strip()
        if not key:
            continue
        if raw.startswith("[") and raw.endswith("]"):
            fm[key] = [x.strip() for x in raw[1:-1].split(",") if x.strip()]
        elif raw == "true":
            fm[key] = True
        elif raw == "false":
            fm[key] = False
        else:
            fm[key] = raw.strip("\"'")
    return fm, body


# ── 加载器（模块级缓存）──

@functools.lru_cache(maxsize=1)
def load_confluence_docs() -> list[dict]:
    """扫描 data/raw/confluence/**/*.md，解析 front matter + 正文。

    返回按 doc_id 稳定排序的文档列表；category = 子目录名（platform_rules 等）。
    """
    docs: list[dict] = []
    if not CONFLUENCE_DIR.exists():
        return docs
    for md in sorted(CONFLUENCE_DIR.rglob("*.md")):
        fm, body = parse_frontmatter(md.read_text(encoding="utf-8"))
        if "doc_id" not in fm:
            continue
        docs.append({
            "doc_id": str(fm["doc_id"]),
            "title": str(fm.get("title", md.stem)),
            "source": str(fm.get("source", "")),
            "resource": str(fm.get("resource", "")),
            "version": str(fm.get("version", "v1.0")),
            "allowed_roles": list(fm.get("allowed_roles", [])),
            "endpoint": str(fm.get("endpoint", "employee")),
            "is_active": bool(fm.get("is_active", True)),
            "category": md.parent.name,
            "content": body,
        })
    return docs


def _load_json(name: str) -> list[dict]:
    fp = DATA_DIR / name
    if not fp.exists():
        return []
    return json.loads(fp.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=1)
def load_tickets() -> list[dict]:
    return _load_json("tickets/tickets.json")


@functools.lru_cache(maxsize=1)
def load_products() -> list[dict]:
    return _load_json("products/products.json")


@functools.lru_cache(maxsize=1)
def load_coupons() -> list[dict]:
    return _load_json("products/coupons.json")


@functools.lru_cache(maxsize=1)
def load_orders() -> list[dict]:
    return _load_json("orders/orders.json")
