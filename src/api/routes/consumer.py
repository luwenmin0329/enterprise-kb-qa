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
import re
import logging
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

# ── C 扩展（2026-09-20）：我的订单/优惠券短路 ──
def _resolve_user_id(consumer_id: str) -> int | None:
    """consumer_id → 数值 user_id（越权日志用；查不到返回 None）。"""
    from src.api import demo_data as dd
    u = next((u for u in dd.USERS if u.get("consumer_id") == consumer_id), None)
    return u["user_id"] if u else None


def _my_orders_short(consumer_id: str) -> str:
    """消费者问'我的订单'时直接查 ShopOrder 表，列出最近订单。"""
    from src.api import demo_data as dd
    from src.db.models import ShopOrder, ShopOrderItem
    from src.db.session import get_db
    user = next((u for u in dd.USERS if u.get("consumer_id") == consumer_id), None)
    if not user:
        return ""
    uid = user["user_id"]
    status_map = {"pending": "待支付", "paid": "已支付·待发货", "cancelled": "已取消"}
    try:
        with get_db() as session:
            rows = (session.query(ShopOrder)
                    .filter(ShopOrder.user_id == uid)
                    .order_by(ShopOrder.created_at.desc())
                    .limit(5).all())
            if not rows:
                return "亲，您还没有订单哦～去逛逛吧～"
            lines = [f"亲，您最近有 {len(rows)} 笔订单："]
            for o in rows:
                items = (session.query(ShopOrderItem)
                         .filter(ShopOrderItem.order_id == o.order_id).all())
                names = "、".join((i.name or i.goods_id) for i in items[:2]) or "商品"
                if len(items) > 2:
                    names += " 等"
                st = status_map.get(o.status, o.status)
                lines.append(f"\n• {o.order_id}（{names}）¥{o.total_amount:.2f} {st}")
            return "\n".join(lines)
    except Exception as e:
        logger.warning("my_orders_short 失败: %s", e)
        return ""


def _my_coupons_short(consumer_id: str) -> str:
    """消费者问'我的优惠券'时直接查 ShopCouponClaim 表。"""
    from src.api import demo_data as dd
    from src.db.models import ShopCouponClaim
    from src.db.session import get_db
    from src.mcp_tools._data import load_coupons
    user = next((u for u in dd.USERS if u.get("consumer_id") == consumer_id), None)
    if not user:
        return ""
    uid = user["user_id"]
    try:
        coupon_by_id = {c.get("coupon_id"): c for c in load_coupons()}
        with get_db() as session:
            claims = (session.query(ShopCouponClaim)
                      .filter(ShopCouponClaim.user_id == uid)
                      .order_by(ShopCouponClaim.claimed_at.desc())
                      .limit(10).all())
            if not claims:
                return "亲，您还没有领取优惠券哦～去领券中心看看吧～"
            lines = [f"亲，您有 {len(claims)} 张优惠券："]
            for cl in claims:
                c = coupon_by_id.get(cl.coupon_id, {})
                name = c.get("coupon_name", cl.coupon_id)
                discount = c.get("discount", 0)
                threshold = c.get("threshold", 0)
                if c.get("type") == "折扣券":
                    desc = f"{discount}折"
                else:
                    desc = f"减{discount}元"
                if threshold:
                    desc += f"（满{threshold}可用）"
                lines.append(f"\n• {name}：{desc}")
            return "\n".join(lines)
    except Exception as e:
        logger.warning("my_coupons_short 失败: %s", e)
        return ""


def _detect_self_query(query: str) -> str:
    """识别'我的订单/我的优惠券'类查询，返回 'orders' / 'coupons' / ''。"""
    q = query.strip()
    if not q:
        return ""
    if re.search(r'我的.*券|我.*券|优惠券.*我|我的优惠', q):
        return "coupons"
    if re.search(r'我的.*订单|我.*订单|订单列表|我的单', q):
        return "orders"
    return ""


def _extract_products(answer: str) -> list:
    # C 2026-09-20：去除 AI 自动演绎的商品卡片，购物车卡片由前端本地生成
    return []
    """从 AI 回答文本中提取命中的商品，返回卡片数据列表。"""
    from src.mcp_tools._data import load_products
    if not answer:
        return []
    products = load_products()
    found = []
    seen = set()
    for p in products:
        pid = p.get("product_id", "")
        name = p.get("name", "")
        if pid in seen or name in seen:
            continue
        # 匹配商品编号或名称（回答中提到）
        if pid and pid in answer:
            found.append({
                "product_id": pid, "name": name,
                "price": p.get("price", 0),
                "image_url": p.get("image_url", ""),
                "spec": p.get("spec", ""),
            })
            seen.add(pid)
            seen.add(name)
        elif name and len(name) >= 4 and name in answer:
            found.append({
                "product_id": pid, "name": name,
                "price": p.get("price", 0),
                "image_url": p.get("image_url", ""),
                "spec": p.get("spec", ""),
            })
            seen.add(pid)
            seen.add(name)
    return found[:3]  # 最多 3 个卡片


router = APIRouter(prefix="/api/consumer", tags=["消费者端"])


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

    # 物流查询短路（2026-09-20）：消费者问"我的物流/物流到哪了"时，
    # 直接走 demo_engine 查全部订单物流，不走 Agent（Agent 会反问订单号）
    if any(w in req.query for w in ["我的物流", "物流到哪", "我的快递", "我的包裹", "查物流", "物流信息"]):
        result = await run_in_threadpool(
            demo_engine._consumer_logistics, req.query, req.consumer_id,
        )
        demo_engine._log_chat(
            req.consumer_id, "消费者", "consumer", req.session_id,
            req.query, result[0], 0.8, result[1], [],
        )
        return ok(ConsumerChatResult(
            answer=result[0], confidence=0.8, need_human=False,
        ).model_dump())

    if settings.use_real_agent:
        try:
            final = await run_consumer_agent(
                req.query,
                session_id=req.session_id,
                consumer_id=req.consumer_id,
                user_id=_resolve_user_id(req.consumer_id),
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


class HumanSendRequest(BaseModel):
    session_id: str
    consumer_id: str
    query: str


class HumanEndRequest(BaseModel):
    """消费者主动结束转人工会话（2026-09-18）"""
    session_id: str = Field(..., min_length=1, max_length=64)
    consumer_id: str = Field(..., min_length=1, max_length=64)


@router.post("/human-send", summary="消费者在人工会话中发送消息")
def human_send(req: HumanSendRequest):
    """人工模式下消费者发消息：追加到 HUMAN_SESSIONS，不调 AI。
    客服回复通过 /human-replies 轮询获取。"""
    demo_engine._enter_human(req.session_id, req.consumer_id, req.query)
    return ok({"sent": True})


@router.post("/human-end", summary="消费者结束转人工会话")
def human_end(req: HumanEndRequest):
    """消费者主动结束人工会话（2026-09-18）：仅本人可结束，结束后回到正常 AI 问答。"""
    ended = demo_engine.consumer_end_human_session(req.session_id, req.consumer_id)
    return ok({"ended": ended})


@router.post("/chat/stream", summary="消费者问答（流式 SSE）")
@router.get("/chat/stream", summary="消费者问答（流式 SSE，EventSource GET）")
async def chat_stream(
    query: str = None,
    session_id: str = None,
    consumer_id: str = None,
    req: ConsumerChatRequest = None,
):
    # POST 模式：req 从 body 解析；GET/EventSource 模式：参数从 query 传入
    if req is None:
        req = ConsumerChatRequest(query=query or "", session_id=session_id or "", consumer_id=consumer_id or "")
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

        # C 扩展：我的订单/我的优惠券短路（直接查 DB，不走 Agent）
        sq = _detect_self_query(req.query)
        if sq:
            answer = _my_orders_short(req.consumer_id) if sq == "orders" else _my_coupons_short(req.consumer_id)
            if answer:
                demo_engine._log_chat(
                    req.consumer_id, "消费者", "consumer", req.session_id,
                    req.query, answer, 0.9, [], [],
                )
                yield _sse({"type": "token", "content": answer})
                yield _sse({"type": "done", "state": {
                    "answer": answer, "confidence": 0.9,
                    "need_human": False, "intent": "", "target_agent": "",
                    "tools_called": [], "reference_list": [], "transferred": False,
                    "products": _extract_products(answer),
                }})
                return

        if settings.use_real_agent:
            try:
                collected = ""  # C 兜底：累加 token，done 时检查空回答
                async for event in run_consumer_agent_stream(
                    req.query,
                    session_id=req.session_id,
                    consumer_id=req.consumer_id,
                    user_id=_resolve_user_id(req.consumer_id),
                ):
                    et = event.get("type")
                    if et == "token":
                        collected += event.get("content", "") or ""
                    # done 且 need_human → 接入转人工闭环（员工端人工工作台可见）
                    if et == "done":
                        st = event.get("state") or {}
                        # C 兜底：token 累加为空但 state.answer 有值 → 补发 token
                        if not collected and st.get("answer"):
                            yield _sse({"type": "token", "content": st["answer"]})
                            collected = st["answer"]
                        # C 兜底：answer 全空 → 补默认话术，避免前端空白
                        if not collected:
                            fallback = "抱歉，这个问题我暂时没有查到相关资料，建议您换个问法或转人工客服。"
                            yield _sse({"type": "token", "content": fallback})
                            collected = fallback
                            st["answer"] = fallback
                        else:
                            st["answer"] = collected  # 写回累加结果
                        if st.get("need_human"):
                            demo_engine._enter_human(req.session_id, req.consumer_id, req.query)
                            st["transferred"] = True  # C 扩展：真转人工标记
                    if event.get("type") == "done":
                        # C 扩展：从累加的回答文本提取商品卡片
                        st = event.get("state", {})
                        st["products"] = _extract_products(collected)
                        event["state"] = st
                    yield _sse(event)
                # C 兜底：循环结束但 collected 仍为空（Agent 未发 done 事件）→ 补 fallback + done
                if not collected.strip():
                    fallback = "抱歉，这个问题我暂时没有查到相关资料，建议您换个问法或转人工客服。"
                    yield _sse({"type": "token", "content": fallback})
                    collected = fallback
                    demo_engine._log_chat(
                        req.consumer_id, "消费者", "consumer", req.session_id,
                        req.query, fallback, 0.0, [], [],
                    )
                    yield _sse({"type": "done", "state": {
                        "answer": fallback, "confidence": 0.0,
                        "need_human": False, "tools_called": [],
                        "reference_list": [], "transferred": False,
                        "products": _extract_products(fallback),
                    }})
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
            "products": _extract_products(answer),
        }})

    return StreamingResponse(event_source(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"})
