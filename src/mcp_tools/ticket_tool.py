# -*- coding: utf-8 -*-
"""
工单工具（M2-9）

资源：ticket_public（客服/管理员）/ ticket_sensitive（仅管理员）
对应文档：SDD 6.2（售后纠纷 Agent 工单检索）/ 3.5.2（工单资源权限）/ 12.2（越权测试）/ 12.4（空结果）

设计要点：
- 类级 resource_id=None：工单权限按工单级 allowed_roles / is_sensitive 在 _run 内校验；
- 敏感工单（is_sensitive=true）仅管理员可见，客服检索时被剔除、直接 get 返回 1003；
- 返回含 solution（处理方案），供售后纠纷 Agent 引用（SDD 6.2）；
- 空结果返回 {"total": 0, "message": "未找到同类案例"}（SDD 12.4）。

[SDD 8.4 审计 2026-09-15 C 侧补丁，2026-09-17 B 复核优化]
- get_ticket 越权：走基类 PermissionDenied + 单条 unauthorized_log（已有，不变）；
- search_ticket 静默过滤：属正常 RBAC 行为，非"越权访问尝试"，原补丁逐条写审计
  导致每次客服搜索产生 50 条重复日志（日志膨胀）。B 复核后改为：过滤数 > 0 时
  仅写一条汇总审计（resource_id=ticket_sensitive，备注过滤数量），避免膨胀。

actions：
    search_ticket(dispute_type=None, query=None, top_k=5)
    get_ticket(ticket_id)
"""
import logging

from src.config.constants import RESOURCE_TICKET_PUBLIC, RESOURCE_TICKET_SENSITIVE, ROLE_ADMIN
from src.db.models import UnauthorizedLog
from src.db.session import get_db
from src.mcp_tools._data import load_tickets
from src.mcp_tools.base_tool import BaseTool, NotFoundError, ParamError, PermissionDenied
from src.mcp_tools.confluence_tool import _bigrams

logger = logging.getLogger("zhida.mcp.ticket")


def _score_text(query: str, *parts: str) -> float:
    """对工单文本（纠纷类型+描述）做 2-gram 覆盖率打分（0~1）。"""
    qb = _bigrams(query)
    if not qb:
        return 0.0
    text = "\n".join(parts)
    return len(qb & _bigrams(text)) / len(qb)


def _ticket_visible(ticket: dict, user_role: str) -> bool:
    if user_role == ROLE_ADMIN:
        return True
    if ticket.get("is_sensitive"):
        return False
    return user_role in ticket.get("allowed_roles", [])


class TicketTool(BaseTool):
    """工单检索工具。"""

    tool_name = "ticket"
    description = "检索/查询历史工单（含处理方案，售后纠纷 Agent 用）"
    input_schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["search_ticket", "get_ticket"]},
            "dispute_type": {"type": "string", "max_length": 50},
            "query": {"type": "string", "max_length": 100},
            "top_k": {"type": "integer", "min": 1, "max": 20},
            "ticket_id": {"type": "string", "max_length": 50},
        },
        "required": ["action"],
    }
    requires_role = True
    resource_id = None  # 工单级权限在 _run 内校验

    async def _run(self, action: str, user_role: str = "", dispute_type: str | None = None,
                   query: str | None = None, top_k: int = 5, ticket_id: str | None = None,
                   **kwargs) -> dict:
        if action == "search_ticket":
            return self._search(dispute_type, query, top_k, user_role)
        if action == "get_ticket":
            if not ticket_id:
                raise ParamError("参数错误：缺少必填参数 ticket_id")
            return self._get(ticket_id, user_role)
        raise ParamError(f"参数错误：不支持的 action {action}")

    # ── actions ──

    def _search(self, dispute_type: str | None, query: str | None, top_k: int, user_role: str) -> dict:
        visible = []
        filtered_count = 0
        for t in load_tickets():
            if _ticket_visible(t, user_role):
                visible.append(t)
            else:
                filtered_count += 1

        # SDD 8.4：search 静默过滤属正常 RBAC，仅写一条汇总审计（避免逐条膨胀）
        if filtered_count > 0:
            self._log_search_filter_summary(filtered_count, user_role)

        if dispute_type:
            visible = [t for t in visible if t.get("dispute_type") == dispute_type]

        if query:
            scored = sorted((( _score_text(query, t.get("dispute_type", ""), t.get("description", "")), t)
                             for t in visible), key=lambda x: x[0], reverse=True)
            candidates = [t for s, t in scored if s > 0][:top_k]
        else:
            candidates = visible[:top_k]

        items = [{
            "ticket_id": t["ticket_id"],
            "dispute_type": t.get("dispute_type", ""),
            "description": t.get("description", ""),
            "solution": t.get("solution", ""),
            "result": t.get("result", ""),
        } for t in candidates]
        if not items:
            return {"total": 0, "items": [], "message": "未找到同类案例"}
        return {"total": len(items), "items": items, "message": "ok"}

    def _log_search_filter_summary(self, filtered_count: int, user_role: str) -> None:
        """SDD 8.4 越权审计：search 静默过滤写一条汇总日志（非逐条）。

        说明：保持「静默过滤、不抛异常」的既有行为；user_id 由 Agent 层经 _run 透传后填入（当前为空）。
        """
        logger.info("search_ticket 静默过滤 %d 条无权工单: user_role=%s", filtered_count, user_role)
        try:
            with get_db() as db:
                db.add(UnauthorizedLog(
                    user_id=None,
                    user_role=user_role,
                    resource_id=RESOURCE_TICKET_SENSITIVE,
                    endpoint="employee",
                    tool_name="ticket",
                ))
        except Exception as e:
            logger.warning("unauthorized_log 入库失败（不影响业务）: %s", e)

    def _get(self, ticket_id: str, user_role: str) -> dict:
        ticket = next((t for t in load_tickets() if t["ticket_id"] == ticket_id), None)
        if ticket is None:
            raise NotFoundError(f"工单不存在：{ticket_id}")
        if not _ticket_visible(ticket, user_role):
            raise PermissionDenied(f"无权访问工单 {ticket_id}（角色 {user_role}）")
        return {
            "ticket_id": ticket["ticket_id"],
            "dispute_type": ticket.get("dispute_type", ""),
            "description": ticket.get("description", ""),
            "solution": ticket.get("solution", ""),
            "result": ticket.get("result", ""),
            "is_sensitive": ticket.get("is_sensitive", False),
            "created_at": ticket.get("created_at", ""),
        }
