# -*- coding: utf-8 -*-
"""消费者端接口（SDD 5.2.2）：/api/consumer/chat、/api/consumer/history

2026-09-16（A 联调约定）：chat 路由读 settings.use_real_agent——
true 时走 A 的 ConsumerAgent（run_consumer_agent，async），异常降级 demo_engine；
false 时走 demo_engine 规则实现。
need_human=True 时接入 demo_engine 的转人工会话（HUMAN_SESSIONS），
员工端人工工作台可查看/回复、消费者端轮询可见（转人工闭环保留）。
history 仍用 demo_engine（TODO(联调): 改查 B 的 chat_history 表）。
"""
import json
import logging
import re
from typing import List

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import demo_engine
from ..response import ok
from ..schemas.chat import ConsumerChatRequest, ConsumerChatResult, HistoryItem
from src.agents.consumer_agent import run_consumer_agent, run_consumer_agent_stream
from src.config.settings import settings

logger = logging.getLogger("api.consumer")

router = APIRouter(prefix="/api/consumer", tags=["消费者端"])

# 商城订单号格式（与 demo_engine / shop.py 一致：O + 数字串）
_ORDER_NO_RE = re.compile(r"O\d{10,}")


def _shop_order_short(query: str, consumer_id: str):
    """订单号查询短路（2026-09-20 修复）：
    Agent/B 的 MCP order 工具查的是 B 的模拟订单数据，商城真实订单在 C 侧 ShopOrder 表，
    导致用户拿商城订单号来问永远答「没有查到这笔订单」。
    提问含订单号时，先按本人 ShopOrder 直查；命中直接返回，未命中走原 Agent/demo 流程。
    """
    m = _ORDER_NO_RE.search(query or "")
    if not m:
        return None
    return demo_engine.shop_order_answer(consumer_id, m.group(0))


def _sse(obj: dict) -> str:
    """SSE 数据帧（契约 docs/stream-contract.md）"""
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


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

    # 商城订单号短路：本人 ShopOrder 直查优先（Agent/B 模拟数据不含商城真实订单）
    shop_ans = _shop_order_short(req.query, req.consumer_id)
    if shop_ans:
        demo_engine._log_chat(
            req.consumer_id, "消费者", "consumer", req.session_id,
            req.query, shop_ans, 0.9, [], ["shop_order"],
        )
        return ok(ConsumerChatResult(
            answer=shop_ans, confidence=0.9, need_human=False,
        ).model_dump())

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


class HumanEndRequest(BaseModel):
    """消费者主动结束转人工会话（2026-09-18）"""
    session_id: str = Field(..., min_length=1, max_length=64)
    consumer_id: str = Field(..., min_length=1, max_length=64)


@router.post("/human-end", summary="消费者结束转人工会话")
def human_end(req: HumanEndRequest):
    """消费者主动结束人工会话（2026-09-18）：仅本人可结束，结束后回到正常 AI 问答。"""
    ended = demo_engine.consumer_end_human_session(req.session_id, req.consumer_id)
    return ok({"ended": ended})


@router.post("/chat/stream", summary="消费者问答（流式 SSE）")
async def chat_stream(req: ConsumerChatRequest):
    """流式问答（2026-09-20，契约 docs/stream-contract.md）。

    settings.use_real_agent=true → 走 A 的 run_consumer_agent_stream 事件流
    （status/token/done/error，SSE 逐字输出）；异常降级同步结果。
    会话已在人工服务中 / use_real_agent=false → 降级同步结果
    （单 token 全量 + done，前端无需分支）。
    """
    async def event_source():
        # 转人工短路（与同步版一致）：会话已在人工服务中 → 直接走人工通道
        if req.session_id in demo_engine.HUMAN_SESSIONS:
            result = demo_engine._enter_human(req.session_id, req.consumer_id, req.query)
            demo_engine._log_chat(
                req.consumer_id, "消费者", "consumer", req.session_id,
                req.query, result["answer"], result["confidence"], [], [],
            )
            yield _sse({"type": "token", "content": result["answer"]})
            yield _sse({"type": "done", "state": {
                "answer": result["answer"], "confidence": result["confidence"],
                "need_human": True, "intent": "", "target_agent": "",
                "tools_called": [], "reference_list": [],
                "transferred": True,  # C 扩展：真转人工标记（前端据此启动轮询）
            }})
            return

        # 商城订单号短路：本人 ShopOrder 直查优先（与同步版一致）
        shop_ans = _shop_order_short(req.query, req.consumer_id)
        if shop_ans:
            demo_engine._log_chat(
                req.consumer_id, "消费者", "consumer", req.session_id,
                req.query, shop_ans, 0.9, [], ["shop_order"],
            )
            yield _sse({"type": "token", "content": shop_ans})
            yield _sse({"type": "done", "state": {
                "answer": shop_ans, "confidence": 0.9,
                "need_human": False, "intent": "订单查询", "target_agent": "",
                "tools_called": ["shop_order"], "reference_list": [],
                "transferred": False,
            }})
            return

        if settings.use_real_agent:
            try:
                async for event in run_consumer_agent_stream(
                    req.query,
                    session_id=req.session_id,
                    consumer_id=req.consumer_id,
                ):
                    # done 且 need_human → 接入转人工闭环（员工端人工工作台可见）
                    if event.get("type") == "done" and (event.get("state") or {}).get("need_human"):
                        demo_engine._enter_human(req.session_id, req.consumer_id, req.query)
                        event["state"]["transferred"] = True  # C 扩展：真转人工标记
                    yield _sse(event)
                return
            except Exception as e:
                logger.warning("ConsumerAgent stream 失败，降级同步: %s", e)

        result = await run_in_threadpool(
            demo_engine.consumer_chat, req.query, req.session_id, req.consumer_id,
        )
        need_human = bool(result.get("need_human", False))
        answer = result["answer"]
        # demo 引擎 need_human 有两类：真转人工（_enter_human 已创建会话，话术含"已为您接入"）
        # 与低置信兜底（未创建会话，仅引导）——仅前者标 transferred，避免误启动轮询
        transferred = need_human and (
            "已为您接入人工客服" in answer or "正在为您跟进" in answer
        )
        yield _sse({"type": "token", "content": answer})
        yield _sse({"type": "done", "state": {
            "answer": answer, "confidence": result["confidence"],
            "need_human": need_human, "intent": "", "target_agent": "",
            "tools_called": [], "reference_list": [],
            "transferred": transferred,
        }})

    return StreamingResponse(event_source(), media_type="text/event-stream")
