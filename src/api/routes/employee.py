# -*- coding: utf-8 -*-
"""员工端接口（SDD 5.2.3）：/api/employee/chat、/api/employee/history

Demo 说明：chat 由 demo_engine 规则式实现（M4-5 依赖的 A 侧总调度 + 业务 Agent 未交付）。
TODO(联调)：chat 改调 A 的 src/agents/employee_agent；history 改查 B 的 chat_history 表。
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query

from .. import demo_engine
from ..response import ok
from ..schemas.chat import EmployeeChatRequest, EmployeeChatResult, HistoryItem
from .auth import get_current_user_optional

router = APIRouter(prefix="/api/employee", tags=["员工端"])


@router.post("/chat", summary="员工问答")
def chat(req: EmployeeChatRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    """员工问答：返回 answer / reference_list / confidence / tools_called（SDD 5.2.3）

    权限：user_role 以 body 为准（SDD 契约），若有 token 则用 token 中的 user_id 记录日志。
    TODO(联调)：真实实现应强制校验 token 角色与 body 角色一致（A 的权限模块）。
    """
    user_id = str(user.get("user_id")) if user else f"demo_{req.user_role}"
    result = demo_engine.employee_chat(req.query, req.user_role, req.session_id, user_id=user_id)
    return ok(EmployeeChatResult(**result).model_dump())


@router.get("/history", summary="员工历史")
def history(
    user_id: str = Query("", description="用户ID，可空"),
    session_id: str = Query("", description="会话ID，可空"),
):
    """员工历史（SDD 5.2.3）"""
    data = demo_engine.employee_history(user_id, session_id)
    return ok({"history_list": [HistoryItem(**c).model_dump() for c in data]})
