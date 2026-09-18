# -*- coding: utf-8 -*-
"""反馈接口（SDD 5.2.6）：提交反馈 / 反馈列表

TODO(联调)：反馈记录落 B 的 user_feedback 表；列表联调反馈管理页。
"""
from typing import List

from fastapi import APIRouter, Depends, Query

from .. import demo_data as dd
from .. import demo_engine
from ..response import ApiException, ok
from ..schemas.feedback import FeedbackSubmitRequest, FeedbackItem
from .auth import require_admin

router = APIRouter(prefix="/api/feedback", tags=["反馈"])


@router.post("/submit", summary="提交反馈")
def submit_feedback(req: FeedbackSubmitRequest):
    """提交反馈（SDD 5.2.6）：chat_id 必须存在"""
    if not any(c["chat_id"] == req.chat_id for c in dd.CHAT_LOGS):
        raise ApiException(code=5002, message=f"问答记录不存在：{req.chat_id}", http_status=404)
    feedback_id = dd.next_id("feedback_id")
    dd.FEEDBACKS.append({
        "feedback_id": feedback_id, "chat_id": req.chat_id, "user_id": "anonymous",
        "feedback_type": req.feedback_type, "reason": req.reason,
        "created_at": demo_engine._now(),
    })
    return ok({"feedback_id": feedback_id, "status": "submitted"})


@router.get("/list", summary="反馈列表")
def feedback_list(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    admin: dict = Depends(require_admin),
):
    """反馈列表（分页，管理员可见）"""
    total = len(dd.FEEDBACKS)
    start = (page - 1) * size
    data = dd.FEEDBACKS[start:start + size]
    return ok({"feedback_list": [FeedbackItem(**f).model_dump() for f in data], "total": total})
