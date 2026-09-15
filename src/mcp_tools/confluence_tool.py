# -*- coding: utf-8 -*-
"""
Confluence 文档工具（M2-8）

资源：after_sales_sop / platform_rules / coupon_rules / training_manual /
      operation_review / consumer_public（文档级，见 front matter resource）
对应文档：SDD 6.1（员工端文档检索）/ 6.4（消费者端）/ 3.4.3（召回后权限过滤）/ 12.2（越权测试）

设计要点：
- 类级 resource_id=None：文档权限是文档级的（每篇 allowed_roles 不同），
  在 _run 内按文档 allowed_roles 二次校验（SDD 8.3「MCP 内部二次校验」）；
- 管理员对全部文档可见（SDD 3.5.1：可访问全部资源）；
- 检索为 Demo 本地打分（2-gram 覆盖率，标题加权），向量检索由 A 的 RAG（M3-1）负责，
  本工具是 MCP 数据源，返回 source/version 供引用（SDD 6.1）；
- 空结果返回 {"total": 0, "message": "未找到相关文档"}（SDD 13.2，不编造）。

actions：
    search_document(query, top_k=5)   关键词检索（仅可见文档）
    get_document(doc_id)              取单篇（越权 → 1003）
    list_documents()                  按角色列出可见文档
"""
from src.config.constants import ROLE_ADMIN
from src.mcp_tools._data import load_confluence_docs
from src.mcp_tools.base_tool import BaseTool, NotFoundError, ParamError, PermissionDenied


def _bigrams(text: str) -> set[str]:
    """字符 2-gram（中文检索启发式；不用 jieba，依赖未装）。"""
    text = "".join(text.split())
    return {text[i:i + 2] for i in range(len(text) - 1)}


def _score(query: str, doc: dict) -> float:
    """标题加权 2-gram 覆盖率打分（0~1）。"""
    qb = _bigrams(query)
    if not qb:
        return 0.0
    title_hit = len(qb & _bigrams(doc["title"]))
    body_hit = len(qb & _bigrams(doc["content"]))
    return (2 * title_hit + body_hit) / (2 * len(qb) + len(qb))


def _visible(doc: dict, user_role: str) -> bool:
    """文档可见性：管理员全可见；否则 allowed_roles 需包含该角色（与 rbac 推导一致）。"""
    if user_role == ROLE_ADMIN:
        return True
    return doc["is_active"] and user_role in doc.get("allowed_roles", [])


class ConfluenceTool(BaseTool):
    """Confluence 知识库文档工具。"""

    tool_name = "confluence"
    description = "检索/查询 Confluence 知识库文档（售后SOP、平台规则、券规则、培训手册等）"
    input_schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["search_document", "get_document", "list_documents"]},
            "query": {"type": "string", "max_length": 100},
            "doc_id": {"type": "string", "max_length": 50},
            "top_k": {"type": "integer", "min": 1, "max": 20},
        },
        "required": ["action"],
    }
    requires_role = True
    resource_id = None  # 文档级权限在 _run 内校验

    async def _run(self, action: str, user_role: str = "", query: str | None = None,
                   doc_id: str | None = None, top_k: int = 5, **kwargs) -> dict:
        if action == "search_document":
            if not query:
                raise ParamError("参数错误：缺少必填参数 query")
            return self._search(query, top_k, user_role)
        if action == "get_document":
            if not doc_id:
                raise ParamError("参数错误：缺少必填参数 doc_id")
            return self._get(doc_id, user_role)
        if action == "list_documents":
            return self._list(user_role)
        raise ParamError(f"参数错误：不支持的 action {action}")

    # ── actions ──

    def _search(self, query: str, top_k: int, user_role: str) -> dict:
        docs = [d for d in load_confluence_docs() if _visible(d, user_role)]
        scored = sorted((( _score(query, d), d) for d in docs), key=lambda x: x[0], reverse=True)
        items = []
        for score, d in scored[:top_k]:
            if score <= 0:
                continue
            items.append({
                "doc_id": d["doc_id"],
                "title": d["title"],
                "category": d["category"],
                "source": d["source"],
                "version": d["version"],
                "snippet": d["content"][:120].replace("\n", " "),
                "score": round(score, 3),
            })
        if not items:
            return {"total": 0, "items": [], "message": "未找到相关文档"}
        return {"total": len(items), "items": items, "message": "ok"}

    def _get(self, doc_id: str, user_role: str) -> dict:
        doc = next((d for d in load_confluence_docs() if d["doc_id"] == doc_id), None)
        if doc is None:
            raise NotFoundError(f"文档不存在：{doc_id}")
        if not _visible(doc, user_role):
            raise PermissionDenied(f"无权访问文档 {doc_id}（角色 {user_role}）")
        return {
            "doc_id": doc["doc_id"],
            "title": doc["title"],
            "category": doc["category"],
            "source": doc["source"],
            "version": doc["version"],
            "endpoint": doc["endpoint"],
            "allowed_roles": doc["allowed_roles"],
            "content": doc["content"],
        }

    def _list(self, user_role: str) -> dict:
        items = [{
            "doc_id": d["doc_id"],
            "title": d["title"],
            "category": d["category"],
            "source": d["source"],
            "version": d["version"],
        } for d in load_confluence_docs() if _visible(d, user_role)]
        return {"total": len(items), "items": items, "message": "ok"}
