# -*- coding: utf-8 -*-
"""消费者端接口（SDD 5.2.2）：/api/consumer/chat、/api/consumer/history

2026-09-16（A 联调约定）：chat 路由读 settings.use_real_agent——
true 时走 A 的 ConsumerAgent（run_consumer_agent，async），异常降级 demo_engine；
false 时走 demo_engine 规则实现。
need_human=True 时接入 demo_engine 的转人工会话（HUMAN_SESSIONS），
员工端人工工作台可查看/回复、消费者端轮询可见（转人工闭环保留）。
history 仍用 demo_engine（TODO(联调): 改查 B 的 chat_history 表）。
"""
import logging
from typing import List

from fastapi import APIRouter, Query
from starlette.concurrency import run_in_threadpool

from .. import demo_engine
from ..response import ok
from ..schemas.chat import ConsumerChatRequest, ConsumerChatResult, HistoryItem
from src.agents.consumer_agent import run_consumer_agent
from src.config.settings import settings

logger = logging.getLogger("api.consumer")

router = APIRouter(prefix="/api/consumer", tags=["消费者端"])


@router.post("/chat", summary="消费者问答")
async def chat(req: ConsumerChatRequest):
    """消费者问答（A 联调约定，2026-09-16）：

    settings.use_real_agent=true → 走 A 的 ConsumerAgent（run_consumer_agent，async）；异常降级 demo_engine。
    settings.use_real_agent=false → demo_engine 规则实现。
    返回：answer / confidence / need_human（SDD 5.2.2）。
    need_human=True 时接入转人工会话（HUMAN_SESSIONS），员工端可查看并回复（闭环保留）。
    """
    # 转人工短路（2026-09-17 修复）：会话已在人工服务中 → 直接走人工通道。
    # 此前转人工后用户消息仍过 Agent（无 key 时意图识别失败再次转人工、有 key 时可能被
    # 识别成普通意图导致 need_human=False），员工端看不到后续消息、前端重复弹"正在转接"。
    if req.session_id in demo_engine.HUMAN_SESSIONS:
        result = demo_engine._enter_human(req.session_id, req.consumer_id, req.query)
        demo_engine._log_chat(
            req.consumer_id, "消费者", "consumer", req.session_id,
            req.query, result["answer"], result["confidence"], [], [],
        )
        return ok(ConsumerChatResult(**result).model_dump())

    if settings.use_real_agent:
        try:
            final = await run_consumer_agent(
                req.query,
                session_id=req.session_id,
                consumer_id=req.consumer_id,
            )
            answer = str(final.get("answer") or "")
            confidence = float(final.get("confidence") or 0.0)
            need_human = bool(final.get("need_human") or False)
            if need_human:
                # 转人工闭环衔接：接入 HUMAN_SESSIONS（员工端人工工作台可见并回复）
                h = demo_engine._enter_human(req.session_id, req.consumer_id, req.query)
                answer = h["answer"]
                confidence = h["confidence"]
            # 保持历史记录契约（agent 不落库，路由层补）
            demo_engine._log_chat(
                req.consumer_id, "消费者", "consumer", req.session_id,
                req.query, answer, confidence, [], [],
            )
            return ok(ConsumerChatResult(
                answer=answer, confidence=confidence, need_human=need_human,
            ).model_dump())
        except Exception as e:
            logger.warning("ConsumerAgent 失败，降级 demo_engine: %s", e)

    # demo_engine 内部用 asyncio.run 同步包装 B 的 MCP 工具，在 async 路由的事件循环中会冲突，
    # 故降级/默认调用放入线程池执行（线程拥有独立事件循环）。
    result = await run_in_threadpool(
        demo_engine.consumer_chat, req.query, req.session_id, req.consumer_id,
    )
    # 用 schema 校验 Demo 引擎输出，保证返回契约
    return ok(ConsumerChatResult(**result).model_dump())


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
