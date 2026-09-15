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

import logging
import time
from typing import Any, Dict, List, Optional

from . import demo_data as dd
from .response import ApiException

logger = logging.getLogger("zhida.api.demo_engine")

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


# ---------- 消费者端（替代品：A 的 ConsumerAgent，M3-8） ----------

_CONSUMER_INTENTS: List[Dict[str, Any]] = [
    {"intent": "售前咨询", "keywords": ["尺码", "大小", "码", "适合", "材质", "颜色", "多少钱", "价格", "有货"],
     "answer": "您好～这款商品支持 M/L 码，黑色和白色都有现货，材质为纯棉，可以放心下单哦。",
     "confidence": 0.88, "tools": ["get_product"], "need_human": False},
    {"intent": "物流查询", "keywords": ["物流", "快递", "发货", "到货", "什么时候到", "配送", "到哪"],
     "answer": "您的订单已发货，预计明天下午送达，请留意物流更新～",
     "confidence": 0.85, "tools": ["get_logistics"], "need_human": False},
    {"intent": "退换货", "keywords": ["退货", "换货", "退款", "退换", "不喜欢"],
     "answer": "亲，商品支持 7 天无理由退换货。您可以在订单页发起申请，审核通过后寄回即可，运费按政策承担。",
     "confidence": 0.78, "tools": ["search_document"], "need_human": False},
    {"intent": "价保", "keywords": ["价保", "保价", "降价", "差价", "退差价"],
     "answer": "本店支持 15 天价保，若商品降价，您可凭订单申请差价退还。",
     "confidence": 0.74, "tools": ["search_document"], "need_human": False},
    {"intent": "优惠券", "keywords": ["优惠券", "券", "满减", "折扣券", "用不了"],
     "answer": "正在为您转接人工客服，请稍候～",
     "confidence": 0.35, "tools": [], "need_human": True},
]


def consumer_chat(query: str, session_id: str, consumer_id: str) -> Dict[str, Any]:
    """消费者问答（Demo 规则版；TODO(联调): 调用 A 的 consumer_agent，入参含 query/session_id/consumer_id/context）"""
    q = query.strip()
    # 投诉/纠纷 → 直接转人工（SDD 3.2.1 分支逻辑）
    complaint_words = ["投诉", "差评", "举报", "欺诈", "假货", "维权"]
    if any(w in q for w in complaint_words):
        answer = "非常抱歉给您带来不好的体验，正在为您转接人工客服，请稍候～"
        _log_chat(consumer_id, "消费者", "consumer", session_id, query, answer, 0.2, [], [])
        return {"answer": answer, "confidence": 0.2, "need_human": True}

    hit = None
    for item in _CONSUMER_INTENTS:
        if any(kw in q for kw in item["keywords"]):
            hit = item
            break
    if hit is None:
        # 未识别意图：低置信度转人工（SDD 3.1.1）
        answer = "正在为您转接人工客服，请稍候～"
        _log_chat(consumer_id, "消费者", "consumer", session_id, query, answer, 0.2, [], [])
        return {"answer": answer, "confidence": 0.2, "need_human": True}

    answer, confidence, need_human = hit["answer"], hit["confidence"], hit["need_human"]
    _log_chat(consumer_id, "消费者", "consumer", session_id, query, answer, confidence, [], hit["tools"])
    return {"answer": answer, "confidence": confidence, "need_human": need_human}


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
     "answer": "根据《商品破损赔付处理SOP v3.2》，客户收到破损商品应核对订单后全额赔付并补发。同类工单 ticket_1001 处理结果为已解决。",
     "reference_list": [{"doc_id": "doc_001", "source": "confluence://after_sales_sop", "version": "v3.2"},
                        {"ticket_id": "ticket_1001", "solution": "全额赔付并补发"}],
     "tools": ["search_document", "search_ticket", "get_product"],
     "resources": ["after_sales_sop", "ticket_public"], "confidence": 0.82},
    {"intent": "运营规则", "target_agent": "运营规则Agent",
     "keywords": ["活动", "报名", "上架", "违规", "处罚", "优惠券配置", "叠加", "券配置"],
     "answer": "根据《优惠券叠加使用规则 v2.1》，满减券与折扣券可叠加，但叠加上限以券模板配置为准；活动报名规则见《平台活动报名规则 v1.4》。",
     "reference_list": [{"doc_id": "doc_002", "source": "confluence://coupon_rules", "version": "v2.1"},
                        {"doc_id": "doc_003", "source": "confluence://platform_rules", "version": "v1.4"}],
     "tools": ["search_document", "get_coupon"],
     "resources": ["coupon_rules", "platform_rules", "coupon_config"], "confidence": 0.86},
    {"intent": "新人培训", "target_agent": "新人培训Agent",
     "keywords": ["培训", "怎么操作", "学习", "流程", "手册", "入职", "不会"],
     "answer": "建议先学习《新人培训手册·售后基础 v1.0》，从退款处理流程开始，再结合售后SOP逐步上手。",
     "reference_list": [{"doc_id": "doc_004", "source": "confluence://training_manual", "version": "v1.0"}],
     "tools": ["search_document"],
     "resources": ["training_manual", "after_sales_sop"], "confidence": 0.76},
]


def _filter_references(reference_list: List[Dict], user_role: str, user_id: str) -> List[Dict]:
    """按角色过滤引用（模拟 RAG 前置过滤；TODO(联调): 改调 A 的 retriever.hybrid_retrieve）"""
    allowed = []
    for ref in reference_list:
        doc_id = ref.get("doc_id") or ref.get("ticket_id", "")
        doc = next((d for d in dd.DOCS if d["doc_id"] == doc_id), None)
        ticket = next((t for t in dd.TICKETS if t["ticket_id"] == doc_id), None)
        roles = (doc or ticket or {}).get("allowed_roles", [])
        if user_role in roles:
            allowed.append(ref)
        else:
            log_unauthorized(user_id, user_role, doc_id, chunk_id=f"{doc_id}_chunk_0", allowed_roles=roles)
    return allowed


def employee_chat(query: str, user_role: str, session_id: str, user_id: str = "employee") -> Dict[str, Any]:
    """员工问答（Demo 规则版；TODO(联调): 调用 A 的 employee 总调度 + 业务 Agent，入参含 query/user_role/session_id/context）"""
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

    # 权限前置过滤：按角色过滤引用（越权引用剔除并记日志）
    reference_list = _filter_references(hit["reference_list"], user_role, user_id)
    if not reference_list:
        # 过滤后为空 → 无权限（SDD-SUPPLEMENT 3.4：错误码 1003 而非 4002）
        raise ApiException(code=1003, message="无权限访问相关内容", http_status=403)

    chat_id = _log_chat(user_id, user_role, "employee", session_id, query, hit["answer"],
                        hit["confidence"], reference_list, hit["tools"])
    return {"answer": hit["answer"], "reference_list": reference_list,
            "confidence": hit["confidence"], "tools_called": hit["tools"], "chat_id": chat_id}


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
