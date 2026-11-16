# -*- coding: utf-8 -*-
"""临时 Demo 引擎（内存版）——API 独立运行的问答实现

重要说明（本文件为成员 C 的【临时实现】）：
- 消费者问答：规则式意图识别 + 固定答案，替代品为 A 的 `src/agents/consumer_agent`（M3-8）。
- 员工问答：规则式路由 + 固定答案，替代品为 A 的 `src/agents/employee_agent`（M3-9~12）。
- 检索与引用：直接查内存 demo_data，替代品为 A 的 `src/rag/retriever.py` 混合检索 + 前置过滤。
- 工具调用：直接返回内存数据，替代品为 B 的 `src/mcp_tools/` 四类工具（M2-8~11）。
联调时只需把各函数体替换为对 A/B 模块的调用，保持入参/出参契约不变（SDD-SUPPLEMENT 13.2）。
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any, Dict, List, Optional

from . import demo_data as dd
from .response import ApiException
from src.mcp_tools._data import load_confluence_docs, load_coupons, load_orders, load_products, load_tickets
from src.mcp_tools.registry import call_tool
# 只读 C 侧商城订单表（ShopOrder/ShopOrderItem，src/db/models.py，B 建表 C 查）
from src.db.models import ShopOrder, ShopOrderItem
from src.db.session import get_db

logger = logging.getLogger("zhida.api.demo_engine")

# 文档检索最低相关分（校准 2026-09-15）：真实命中 ≥0.185，噪声 ≤0.148（如运营误命中商品资料库）
_DOC_MIN_SCORE = 0.16

# 商城订单号格式：O + 年月日时分秒 + 4 位随机（与 shop.py 创建规则一致）
_ORDER_NO_RE = re.compile(r"O\d{10,}")

# ---------- 转人工会话（Demo 内存；2026-09-16：员工端可查看并回复，形成人工客服接入闭环） ----------
# key: session_id；value: {session_id, consumer_id, consumer_name, status, staff, staff_id, messages[]}
HUMAN_SESSIONS: Dict[str, Dict[str, Any]] = {}
_HUMAN_STAFF = "小安"
_HUMAN_STAFF_ID = "K001"
_HUMAN_KEYWORDS = ["转人工", "人工客服", "找人工", "接人工", "人工服务", "人工坐席", "人工服务"]


def _call_tool_sync(tool_name: str, **params) -> Dict[str, Any]:
    """同步包装 B 的 MCP 工具统一入口（registry.call_tool 为 async）。

    说明：FastAPI 同步路由在 threadpool 中执行（本文件被同步路由调用），
    线程内无运行中的事件循环，asyncio.run 安全；pytest 同步用例同理。
    TODO(联调): A 的 Agent 层接入后改 await call_tool，移除本包装。
    """
    return asyncio.run(call_tool(tool_name, **params))


def _b_consumer_id(consumer_id: str) -> str:
    """消费者ID → B 订单数据格式（cons_00X → C000X）。

    TODO(联调): 登录体系统一为 B 的 consumer01→C0001 后移除本映射。
    """
    if consumer_id.startswith("cons_0") and len(consumer_id) == 8:
        return "C000" + consumer_id[-1]
    return consumer_id


def shop_order_answer(consumer_id: str, order_no: str) -> Optional[str]:
    """查 C 侧商城真实订单（ShopOrder 表）——按 consumer_id → user_id 归属。

    背景（2026-09-20 修复）：商城下单写 ShopOrder 表，而 AI 客服走 B 的 MCP
    order.get_logistics（查 B 的模拟订单数据 data/raw/orders），两边数据源不通，
    导致用户在商城下的真实订单号被回答「没有查到这笔订单」。
    本函数只读 ShopOrder（B 建表、C 查），命中返回本人订单状态话术；
    不存在/非本人/查询异常返回 None（由调用方回退原 Agent/demo 流程）。
    """
    user = next((u for u in dd.USERS if u.get("consumer_id") == consumer_id), None)
    if user is None:
        return None
    uid = user["user_id"]
    try:
        with get_db() as session:
            order = (
                session.query(ShopOrder)
                .filter(ShopOrder.order_id == order_no, ShopOrder.user_id == uid)
                .first()
            )
            if order is None:
                return None
            items = (
                session.query(ShopOrderItem)
                .filter(ShopOrderItem.order_id == order_no).all()
            )
            names = "、".join(
                (i.name or i.goods_id) + (f"x{i.qty}" if (i.qty or 1) > 1 else "")
                for i in items[:3]
            ) or "商品"
            if len(items) > 3:
                names += " 等"
            status_map = {"pending": "待支付", "paid": "已支付 · 待发货", "cancelled": "已取消"}
            st = status_map.get(order.status, order.status or "")
            return (
                f"亲，查到您的订单 {order.order_id}（{names}）：当前{st}，"
                f"合计 ¥{float(order.total_amount or 0):g}，共 {order.item_count} 件；"
                f"收货人 {order.receiver or '—'}。如需催发货或申请退款，告诉我～"
            )
    except Exception as e:  # noqa: BLE001 —— 只读兜底，异常不阻断主流程
        logger.warning("查商城真实订单失败 consumer=%s order=%s: %s", consumer_id, order_no, e)
        return None

# ---------- 通用 ----------

def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _log_chat(user_id: str, user_role: str, endpoint: str, session_id: str,
              query: str, answer: str, confidence: float,
              reference_list: List[Dict], tools_called: List[str]) -> int:
    """写入内存问答日志（SDD 2.3 约束8；TODO(联调): 落库 B 的 chat_history 表）"""
    chat_id = dd.next_id("chat_id")
    dd.CHAT_LOGS.append({
        "chat_id": chat_id, "user_id": user_id, "user_role": user_role, "endpoint": endpoint,
        "session_id": session_id, "query": query, "answer": answer, "confidence": confidence,
        "reference_list": reference_list, "tools_called": tools_called, "created_at": _now(),
    })
    return chat_id


def log_unauthorized(user_id: str, user_role: str, resource: str,
                     chunk_id: str = "", allowed_roles: Optional[List[str]] = None) -> None:
    """记录越权尝试日志（SDD 8.4 / SDD-SUPPLEMENT 3.3；
    TODO(联调): A 的 prefilter 在 RAG 层执行过滤并调用本函数，或统一落 B 的日志表）"""
    dd.UNAUTHORIZED_LOGS.append({
        "user_id": user_id, "user_role": user_role, "chunk_id": chunk_id,
        "allowed_roles": allowed_roles or [], "resource": resource, "timestamp": _now(),
    })
    logger.warning("越权尝试: user=%s role=%s resource=%s chunk=%s",
                   user_id, user_role, resource, chunk_id)


# ---------- 消费者端（替代品：A 的 ConsumerAgent，M3-8；本轮已接入 B 的 MCP 工具数据） ----------

_CONSUMER_INTENTS: List[Dict[str, Any]] = [
    {"intent": "售前咨询", "keywords": ["尺码", "大小", "码", "适合", "材质", "颜色", "多少钱", "价格", "有货"],
     "base_confidence": 0.88, "need_human": False},
    {"intent": "物流查询", "keywords": ["物流", "快递", "发货", "到货", "什么时候到", "配送", "到哪"],
     "base_confidence": 0.85, "need_human": False},
    {"intent": "退换货", "keywords": ["退货", "换货", "退款", "退换", "不喜欢"],
     "base_confidence": 0.78, "need_human": False},
    {"intent": "价保", "keywords": ["价保", "保价", "降价", "差价", "退差价"],
     "base_confidence": 0.74, "need_human": False},
    {"intent": "优惠券", "keywords": ["优惠券", "券", "满减", "折扣券", "用不了"],
     "base_confidence": 0.7, "need_human": False},
]


def _match_product(query: str) -> Optional[Dict[str, Any]]:
    """按查询文本匹配 B 商品库：名称子串（≥2 字）/ 名称包含 / 尺码命中 加权打分。"""
    products = load_products()
    best, best_score = None, 0
    q = query.strip()
    for p in products:
        name = p.get("name", "")
        score = 0
        if name:
            if name in q:
                score += 10
            for i in range(len(q) - 1):
                if q[i:i + 2] in name:
                    score += 1
        sizes = (p.get("params") or {}).get("size_chart") or {}
        for size in sizes:
            if isinstance(size, str) and size and size in q:
                score += 5
        if score > best_score:
            best, best_score = p, score
    return best if best_score >= 2 else None


def _consumer_presale(query: str) -> tuple:
    """售前咨询：调 B 的 product.get_product，返回真实商品/尺码信息（SDD 14.3 案例1）。"""
    p = _match_product(query)
    if p is None:
        # 未匹配到具体商品 → 查消费者公开文档（尺码指南等）
        doc = _call_tool_sync("confluence", user_role="消费者", endpoint="consumer",
                              action="search_document", query=query, top_k=1)
        if doc["code"] == 0 and doc["data"]["total"] > 0 \
                and doc["data"]["items"][0].get("score", 0) >= _DOC_MIN_SCORE:
            d = doc["data"]["items"][0]
            return (f"根据《{d['title']} {d['version']}》：{d['snippet']}。"
                    "如需进一步了解具体商品，请告诉我商品名称～", ["search_document"])
        return "您好，这款商品支持多尺码可选，材质与颜色详情可在商品页查看，可以放心下单哦～", []

    r = _call_tool_sync("product", user_role="消费者", endpoint="consumer",
                        action="get_product", product_id=p["product_id"])
    if r["code"] != 0:
        return "您好，商品信息暂时无法获取，请稍后再试～", ["get_product"]
    d = r["data"]
    params = d.get("params") or {}
    chart = params.get("size_chart") or {}
    wanted = next((k for k in chart if isinstance(k, str) and k in query), None)
    if wanted and isinstance(chart.get(wanted), dict):
        row = "、".join(f"{kk}{vv}" for kk, vv in chart[wanted].items())
        size_desc = f"，{wanted} 码参考 {row}"
    elif chart:
        size_desc = "，尺码 " + "、".join(str(k) for k in chart.keys()) + " 可选"
    else:
        size_desc = ""
    price = d.get("price", 0)
    return (f"「{d.get('name', '')}」（{d.get('spec', '')}）售价 ¥{price}，"
            f"材质 {params.get('material', '详情页查看')}，{params.get('color', '多色可选')}"
            f"{size_desc}，当前有货可下单～", ["get_product"])


def _consumer_logistics(query: str, consumer_id: str) -> tuple:
    """物流查询：返回消费者全部订单的物流信息（每个订单一行）。"""
    b_cid = _b_consumer_id(consumer_id)
    orders = [o for o in load_orders() if o.get("consumer_id") == b_cid]
    if not orders:
        return "您的账号暂无订单，如有疑问请联系客服～", []
    lines = [f"您当前共有 {len(orders)} 个订单的物流信息："]
    tools = []
    for idx, order in enumerate(orders, 1):
        r = _call_tool_sync("order", user_role="消费者", endpoint="consumer", consumer_id=b_cid,
                            action="get_logistics", order_id=order["order_id"])
        tools.append("get_logistics")
        if r["code"] != 0:
            lines.append(f"{idx}. {order.get('order_id')}（{order.get('product_name', '')}）：物流信息暂不可用")
            continue
        d = r["data"]
        trace = d.get("logistics_trace") or []
        last = trace[-1].get("status", "暂无轨迹") if trace else "暂无轨迹"
        company = d.get("logistics_company") or "平台配送"
        status = d.get("logistics_status", "未知")
        lines.append(f"{idx}. {d.get('order_id')}（{order.get('product_name', '')}）【{status}】{company} 运单号 {d.get('tracking_no', '—')}，最新：{last}")
    return "\n".join(lines), tools


def _consumer_doc_answer(query: str) -> tuple:
    """退换货/价保：查 B 消费者公开文档（confluence.search_document，过相关分阈值）"""
    r = _call_tool_sync("confluence", user_role="消费者", endpoint="consumer",
                        action="search_document", query=query, top_k=1)
    if r["code"] == 0 and r["data"]["total"] > 0 \
            and r["data"]["items"][0].get("score", 0) >= _DOC_MIN_SCORE:
        d = r["data"]["items"][0]
        return f"根据《{d['title']} {d['version']}》：{d['snippet']}", ["search_document"]
    return "该问题已为您转接人工客服，请稍候～", []


def _consumer_coupon(query: str) -> tuple:
    """优惠券：检索消费者可见规则文档 + 列出当前生效券（B 真实数据），不再一律转人工。

    修复：此前优惠券意图被写死返回「转接人工客服」，导致券类问题全部人工。
    现在组合：① 消费者可见文档（平台活动规则-消费者须知等）；② 当前生效券清单（load_coupons）。
    """
    parts: List[str] = []
    tools: List[str] = []

    # ① 消费者可见文档检索（过相关分阈值）
    r = _call_tool_sync("confluence", user_role="消费者", endpoint="consumer",
                        action="search_document", query=query, top_k=1)
    if r["code"] == 0 and r["data"]["total"] > 0 \
            and r["data"]["items"][0].get("score", 0) >= _DOC_MIN_SCORE:
        d = r["data"]["items"][0]
        parts.append(f"根据《{d['title']} {d['version']}》：{d['snippet']}")
        tools.append("search_document")

    # ② 当前生效券清单（B 的 coupons.json，状态=生效中）
    active = [c for c in load_coupons() if c.get("status") == "生效中"]
    if active:
        lines = []
        for c in active[:5]:
            name = c.get("coupon_name") or c.get("coupon_id", "")
            if c.get("type") == "满减" and c.get("threshold"):
                name = f"{name}（满{c['threshold']:g}减{c.get('discount', 0):g}）"
            if not c.get("stackable"):
                name += "，不可叠加"
            lines.append(name)
        parts.append("当前生效的优惠券：" + "；".join(lines))
        tools.append("list_coupons")

    if parts:
        return "，".join(parts) + "。若仍未解决您的问题，可回复“转人工”联系客服～", tools
    return "优惠券相关问题已为您转接人工客服，请稍候～", []


def _consumer_display_name(consumer_id: str) -> str:
    """消费者ID → 展示名（反查 demo 用户表；未命中原样返回）"""
    for u in dd.USERS:
        if u.get("consumer_id") == consumer_id:
            return u.get("username", consumer_id)
    return consumer_id


def _enter_human(session_id: str, consumer_id: str, query: str) -> Dict[str, Any]:
    """消费者转人工：创建/续接人工会话，返回人工客服接入提示或客服最近回复。"""
    sess = HUMAN_SESSIONS.get(session_id)
    now = _now()
    if sess is None:
        HUMAN_SESSIONS[session_id] = {
            "session_id": session_id,
            "consumer_id": consumer_id,
            "consumer_name": _consumer_display_name(consumer_id),
            "status": "waiting",
            "staff": _HUMAN_STAFF,
            "staff_id": _HUMAN_STAFF_ID,
            "messages": [{"from": "consumer", "text": query, "ts": now}],
        }
        answer = (f"已为您接入人工客服 {_HUMAN_STAFF}（工号 {_HUMAN_STAFF_ID}），"
                  f"请描述您的问题，我会尽快为您跟进～")
    else:
        sess["messages"].append({"from": "consumer", "text": query, "ts": now})
        last_staff = next((m for m in reversed(sess["messages"]) if m["from"] == "staff"), None)
        if last_staff:
            answer = f"客服{_HUMAN_STAFF}：{last_staff['text']}"
        else:
            answer = f"客服{_HUMAN_STAFF}：正在为您跟进，请稍候～"
    return {"answer": answer, "confidence": 0.5, "need_human": True}


def human_sessions_list() -> List[Dict[str, Any]]:
    """转人工会话列表（员工端工作台）：按最后消息时间倒序"""
    items: List[Dict[str, Any]] = []
    for s in HUMAN_SESSIONS.values():
        msgs = s["messages"]
        items.append({
            "session_id": s["session_id"],
            "consumer_id": s["consumer_id"],
            "consumer_name": s["consumer_name"],
            "status": s["status"],
            "staff": s.get("staff", ""),
            "message_count": len(msgs),
            "last_message": msgs[-1]["text"] if msgs else "",
            "last_ts": msgs[-1]["ts"] if msgs else "",
        })
    items.sort(key=lambda x: x["last_ts"], reverse=True)
    return items


def human_session_messages(session_id: str) -> Optional[Dict[str, Any]]:
    """员工端查看单个转人工会话的消息明细"""
    s = HUMAN_SESSIONS.get(session_id)
    if s is None:
        return None
    return {k: s.get(k) for k in ("session_id", "consumer_id", "consumer_name", "status", "staff", "messages")}


def staff_reply(session_id: str, staff_name: str, text: str) -> bool:
    """员工回复消费者（转人工会话）；成功返回 True"""
    s = HUMAN_SESSIONS.get(session_id)
    if s is None:
        return False
    s["messages"].append({"from": "staff", "text": text, "ts": _now(), "staff": staff_name})
    s["status"] = "serving"
    return True


def end_human_session(session_id: str, staff_name: str) -> bool:
    """员工结束人工会话（2026-09-17）：会话从工作台移除。

    结束后的会话：员工端列表不再展示；消费者端再发消息不再短路人工通道，
    回到正常 AI 问答（HUMAN_SESSIONS 中已不存在）。
    """
    sess = HUMAN_SESSIONS.pop(session_id, None)
    if sess is None:
        return False
    logger.info("人工会话已结束 session_id=%s staff=%s consumer=%s",
                session_id, staff_name, sess.get("consumer_id", ""))
    return True


def consumer_human_replies(session_id: str, consumer_id: str) -> Optional[List[Dict[str, Any]]]:
    """消费者轮询取人工客服新回复；会话不存在或非本人返回 None"""
    s = HUMAN_SESSIONS.get(session_id)
    if s is None or s["consumer_id"] != consumer_id:
        return None
    return [m for m in s["messages"] if m["from"] == "staff"]


def consumer_end_human_session(session_id: str, consumer_id: str) -> bool:
    """消费者主动结束人工会话（2026-09-18，与员工端 end_human_session 对称）。

    仅本人可结束（校验归属）；结束后消费者再发消息回到正常 AI 问答通道。
    """
    sess = HUMAN_SESSIONS.get(session_id)
    if sess is None:
        return False
    if sess["consumer_id"] != consumer_id:
        return False
    HUMAN_SESSIONS.pop(session_id, None)
    logger.info("消费者结束人工会话 session_id=%s consumer=%s", session_id, consumer_id)
    return True


def consumer_chat(query: str, session_id: str, consumer_id: str) -> Dict[str, Any]:
    """消费者问答（规则意图识别 + B 的 MCP 工具真实数据；TODO(联调): A 的 consumer_agent 交付后整体替换）"""
    q = query.strip()
    # 投诉/纠纷 → 直接转人工（SDD 3.2.1 分支逻辑）
    complaint_words = ["投诉", "差评", "举报", "欺诈", "假货", "维权"]
    if any(w in q for w in complaint_words):
        answer = "非常抱歉给您带来不好的体验，正在为您转接人工客服，请稍候～"
        _log_chat(consumer_id, "消费者", "consumer", session_id, query, answer, 0.2, [], [])
        return {"answer": answer, "confidence": 0.2, "need_human": True}

    # 转人工接入（2026-09-16）：命中转人工关键词 或 会话已处于人工服务中 → 走人工客服通道
    # 员工端工作台可查看转人工会话并回复（/api/employee/human-sessions、/human-reply）
    if any(w in q for w in _HUMAN_KEYWORDS) or session_id in HUMAN_SESSIONS:
        result = _enter_human(session_id, consumer_id, q)
        _log_chat(consumer_id, "消费者", "consumer", session_id, query,
                  result["answer"], result["confidence"], [], [])
        return result

    handlers = {
        "售前咨询": lambda: _consumer_presale(q),
        "物流查询": lambda: _consumer_logistics(q, consumer_id),
        "退换货": lambda: _consumer_doc_answer("退换货政策"),
        "价保": lambda: _consumer_doc_answer("价保规则"),
        "优惠券": lambda: _consumer_coupon(q),
    }
    for item in _CONSUMER_INTENTS:
        if any(kw in q for kw in item["keywords"]):
            answer, tools = handlers[item["intent"]]()
            confidence = item["base_confidence"]
            _log_chat(consumer_id, "消费者", "consumer", session_id, query, answer, confidence, [], tools)
            return {"answer": answer, "confidence": confidence, "need_human": item["need_human"]}

    # 未识别意图：给出可咨询范围引导（不直接甩「转接人工」，减少无效人工转接）
    answer = ("抱歉，我暂时没有理解您的问题～您可以咨询：商品尺码/价格、物流配送、"
              "退换货、价保、优惠券等；如需人工客服请回复“转人工”。")
    _log_chat(consumer_id, "消费者", "consumer", session_id, query, answer, 0.3, [], [])
    return {"answer": answer, "confidence": 0.3, "need_human": True}


def consumer_history(consumer_id: str, session_id: str) -> List[Dict[str, Any]]:
    """消费者历史（TODO(联调): 改查 B 的 chat_history 表，按 consumer_id/session_id 过滤）"""
    return [c for c in dd.CHAT_LOGS
            if c["endpoint"] == "consumer" and c["user_id"] == consumer_id
            and (not session_id or c["session_id"] == session_id)][-50:]


def consumer_can_access_order(consumer_id: str, order_id: str) -> bool:
    """消费者订单归属校验（SDD 6.4 / 3.5.3：消费者只能查自己的订单）。

    说明：Demo 阶段在数据层做归属判断；TODO(联调): 真实校验在 B 的 order_tool + A 的 consumer_auth。
    """
    order = next((o for o in dd.ORDERS if o["order_id"] == order_id), None)
    if order is None:
        return False
    return order["consumer_id"] == consumer_id


# ---------- 员工端（替代品：A 的总调度 Agent + 三个业务 Agent，M3-9~12） ----------

_EMPLOYEE_ROUTING: List[Dict[str, Any]] = [
    {"intent": "售后纠纷", "target_agent": "售后纠纷Agent",
     "keywords": ["破损", "赔付", "赔偿", "工单", "纠纷", "客诉", "退款", "退货", "补发"],
     "tools": ["search_document", "search_ticket"], "base_confidence": 0.82},
    {"intent": "运营规则", "target_agent": "运营规则Agent",
     "keywords": ["活动", "报名", "上架", "违规", "处罚", "优惠券配置", "叠加", "券配置"],
     "tools": ["search_document", "get_coupon"], "base_confidence": 0.86},
    {"intent": "新人培训", "target_agent": "新人培训Agent",
     "keywords": ["培训", "怎么操作", "学习", "流程", "手册", "入职", "不会"],
     "tools": ["search_document"], "base_confidence": 0.76},
]


def _employee_dispute(query: str, user_role: str) -> tuple:
    """售后纠纷：检索 B 的售后文档 + 历史工单（真实案例与方案）"""
    doc = _call_tool_sync("confluence", user_role=user_role, endpoint="employee",
                          action="search_document", query=query, top_k=3)
    tic = _call_tool_sync("ticket", user_role=user_role, endpoint="employee",
                          action="search_ticket", query=query, top_k=3)
    parts: List[str] = []
    refs: List[Dict[str, Any]] = []
    # 文档需过相关分阈值（防弱相关检索污染答案，如运营误命中商品资料库 0.148）
    if doc["code"] == 0 and doc["data"]["total"] > 0 \
            and doc["data"]["items"][0].get("score", 0) >= _DOC_MIN_SCORE:
        d = doc["data"]["items"][0]
        parts.append(f"根据《{d['title']} {d['version']}》：{d['snippet']}")
        refs.append({"doc_id": d["doc_id"], "source": d["source"], "version": d["version"]})
    if tic["code"] == 0 and tic["data"]["total"] > 0:
        t = tic["data"]["items"][0]
        parts.append(f"同类工单 {t['ticket_id']}（{t['dispute_type']}）处理结果：{t['result']}（{t['solution']}）")
        refs.append({"ticket_id": t["ticket_id"], "solution": t["solution"]})
    return "；".join(parts), refs, ["search_document", "search_ticket"]


def _employee_operation(query: str, user_role: str) -> tuple:
    """运营规则：检索运营/券规则文档 + 生效中券批次（含叠加口径）"""
    doc = _call_tool_sync("confluence", user_role=user_role, endpoint="employee",
                          action="search_document", query=query, top_k=3)
    parts: List[str] = []
    refs: List[Dict[str, Any]] = []
    tools: List[str] = ["search_document"]
    if doc["code"] == 0 and doc["data"]["total"] > 0 \
            and doc["data"]["items"][0].get("score", 0) >= _DOC_MIN_SCORE:
        d = doc["data"]["items"][0]
        parts.append(f"根据《{d['title']} {d['version']}》：{d['snippet']}")
        refs.append({"doc_id": d["doc_id"], "source": d["source"], "version": d["version"]})
    if "券" in query:
        coupon = next((c for c in load_coupons() if c.get("status") == "生效中"), None)
        if coupon:
            r = _call_tool_sync("product", user_role=user_role, endpoint="employee",
                                action="get_coupon", coupon_id=coupon["coupon_id"])
            if r["code"] == 0:
                cd = r["data"]
                parts.append(f"当前生效券：{cd['coupon_name']}（满{cd['threshold']}减{cd['discount']}，"
                             f"{'可叠加' if cd['stackable'] else '不可叠加'}）")
                refs.append({"coupon_id": cd["coupon_id"], "coupon_name": cd["coupon_name"]})
                tools.append("get_coupon")
    return "；".join(parts), refs, tools


def _employee_training(query: str, user_role: str) -> tuple:
    """新人培训：检索培训手册文档"""
    doc = _call_tool_sync("confluence", user_role=user_role, endpoint="employee",
                          action="search_document", query=query, top_k=3)
    parts: List[str] = []
    refs: List[Dict[str, Any]] = []
    if doc["code"] == 0 and doc["data"]["total"] > 0 \
            and doc["data"]["items"][0].get("score", 0) >= _DOC_MIN_SCORE:
        d = doc["data"]["items"][0]
        parts.append(f"建议先学习《{d['title']} {d['version']}》：{d['snippet']}")
        refs.append({"doc_id": d["doc_id"], "source": d["source"], "version": d["version"]})
    return "；".join(parts), refs, ["search_document"]


def _filter_references(reference_list: List[Dict], user_role: str, user_id: str) -> List[Dict]:
    """按角色过滤引用（RAG 前置过滤的防御层；数据源改为 B 的文档/工单加载器）。

    注：无 doc_id/ticket_id 的引用（券/商品）已在工具层按角色校验过，此处直接放行。
    """
    docs = {d["doc_id"]: d for d in load_confluence_docs()}
    tickets = {t["ticket_id"]: t for t in load_tickets()}
    allowed = []
    for ref in reference_list:
        key = ref.get("doc_id") or ref.get("ticket_id")
        if not key:
            allowed.append(ref)
            continue
        src = docs.get(key) or tickets.get(key)
        roles = (src or {}).get("allowed_roles", [])
        if user_role in roles:
            allowed.append(ref)
        else:
            log_unauthorized(user_id, user_role, key, chunk_id=f"{key}_chunk_0", allowed_roles=roles)
    return allowed


def employee_chat(query: str, user_role: str, session_id: str, user_id: str = "employee") -> Dict[str, Any]:
    """员工问答（规则意图识别 + B 的 MCP 工具真实数据；TODO(联调): A 的 employee 总调度 + 业务 Agent 交付后整体替换）"""
    if user_role not in ("客服", "运营", "新人", "管理员"):
        raise ApiException(code=1001, message=f"未知角色：{user_role}", http_status=400)

    q = query.strip()
    hit = None
    for item in _EMPLOYEE_ROUTING:
        if any(kw in q for kw in item["keywords"]):
            hit = item
            break
    if hit is None:
        # 未识别 → 返回人工选择（SDD 3.2.2 路由置信度低分支）
        answer = "未能识别问题类型，请选择：售后纠纷 / 运营规则 / 新人培训。"
        chat_id = _log_chat(user_id, user_role, "employee", session_id, query, answer, 0.25, [], [])
        return {"answer": answer, "reference_list": [], "confidence": 0.25, "tools_called": [],
                "chat_id": chat_id}

    if hit["intent"] == "售后纠纷":
        answer_raw, refs, tools = _employee_dispute(q, user_role)
    elif hit["intent"] == "运营规则":
        answer_raw, refs, tools = _employee_operation(q, user_role)
    else:
        answer_raw, refs, tools = _employee_training(q, user_role)

    # 权限前置过滤：按角色过滤引用（越权引用剔除并记日志，SDD-SUPPLEMENT 3.4）
    reference_list = _filter_references(refs, user_role, user_id)
    if not reference_list:
        # 过滤后为空 → 无权限（错误码 1003 而非 4002）
        raise ApiException(code=1003, message="无权限访问相关内容", http_status=403)

    answer = answer_raw or "未能识别问题类型，请选择：售后纠纷 / 运营规则 / 新人培训。"
    chat_id = _log_chat(user_id, user_role, "employee", session_id, query, answer,
                        hit["base_confidence"], reference_list, tools)
    return {"answer": answer, "reference_list": reference_list,
            "confidence": hit["base_confidence"], "tools_called": tools, "chat_id": chat_id}


def employee_history(user_id: str, session_id: str) -> List[Dict[str, Any]]:
    """员工历史（TODO(联调): 改查 B 的 chat_history 表）"""
    return [c for c in dd.CHAT_LOGS
            if c["endpoint"] == "employee" and (not user_id or c["user_id"] == user_id)
            and (not session_id or c["session_id"] == session_id)][-50:]


# ---------- 后台统计（SDD 3.7.3 / 5.2.7） ----------

def stats_overview(date_range: str = "7d") -> Dict[str, Any]:
    """统计概览：问答总量 / 置信度分布 / 差评数"""
    logs = dd.CHAT_LOGS
    total = len(logs)
    conf = {"high": sum(1 for c in logs if c["confidence"] > 0.7),
            "mid": sum(1 for c in logs if 0.4 <= c["confidence"] <= 0.7),
            "low": sum(1 for c in logs if c["confidence"] < 0.4)}
    bad = sum(1 for f in dd.FEEDBACKS if f["feedback_type"] == "错误")
    return {"total_chats": total, "confidence_dist": conf, "bad_feedback_count": bad, "date_range": date_range}


def stats_top_questions(top_n: int = 10) -> List[Dict[str, Any]]:
    """高频问题 TOP-N"""
    from collections import Counter
    counter = Counter(c["query"] for c in dd.CHAT_LOGS)
    return [{"query": q, "count": n} for q, n in counter.most_common(top_n)]


def stats_tool_usage() -> List[Dict[str, Any]]:
    """工具调用统计"""
    from collections import Counter
    counter = Counter()
    for c in dd.CHAT_LOGS:
        for t in c.get("tools_called", []):
            counter[t] += 1
    return [{"tool": t, "count": n} for t, n in counter.most_common()]
