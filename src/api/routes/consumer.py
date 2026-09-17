# -*- coding: utf-8 -*-
"""消费者端接口（SDD 5.2.2）：/api/consumer/chat、/api/consumer/history
Demo 说明：chat 由 demo_engine 规则式实现（M4-4 依赖的 A 侧 ConsumerAgent 未交付）。
TODO(联调)：chat 改调 A 的 src/agents/consumer_agent；history 改查 B 的 chat_history 表。
"""
from typing import List
from fastapi import APIRouter, Query
from .. import demo_engine
from ..response import ok
from ..schemas.chat import ConsumerChatRequest, ConsumerChatResult, HistoryItem
# ==========【新增】导入消费者agent入口 ==========
from src.agents.consumer_agent import run_consumer_agent

router = APIRouter(prefix="/api/consumer", tags=["消费者端"])

@router.post("/chat", summary="消费者问答")
async def chat(req: ConsumerChatRequest):
    """消费者问答：返回 answer / confidence / need_human（SDD 5.2.2）
    need_human=True 触发转人工会话，对接 human-sessions 人工工作台闭环
    """
    # 替换demo引擎，调用A侧consumer agent
    final = await run_consumer_agent(
        req.query,
        session_id=req.session_id,
        consumer_id=req.consumer_id,
    )
    answer = str(final.get("answer") or "")
    confidence = float(final.get("confidence") or 0.0)
    need_human = bool(final.get("need_human") or False)

    return ok(ConsumerChatResult(
        answer=answer,
        confidence=confidence,
        need_human=need_human
    ).model_dump())

@router.get("/history", summary="消费者历史")
def history(
    consumer_id: str = Query(..., description="消费者ID"),
    session_id: str = Query("", description="会话ID，可空"),
):
    """消费者历史（SDD 5.2.2）"""
    data = demo_engine.consumer_history(consumer_id, session_id)
    return ok({"history_list": [HistoryItem(**c).model_dump() for c in data]})

@router.get("/human-replies", summary="消费者查询人工客服回复")
def human_replies(
    session_id: str = Query(..., description="会话ID"),
    consumer_id: str = Query(..., description="消费者ID"),
):
    """转人工后轮询取人工客服新回复（2026-09-16：人工客服接入闭环）。
    会话不存在或非本人会话 → 返回空列表（不泄漏他人会话内容）。
    """
    replies = demo_engine.consumer_human_replies(session_id, consumer_id)
    if replies is None:
        return ok({"replies": [], "serving": False})
    return ok({"replies": replies, "serving": True})


