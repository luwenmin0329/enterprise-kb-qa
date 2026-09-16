# -*- coding: utf-8 -*-
"""Agent 路由联调测试（2026-09-16，A 联调约定）。

覆盖 USE_REAL_AGENT=true 时两条路由的 Agent 分支：
- 员工 /api/employee/chat → dispatch（售后：RAG doc004 + 工单 T20260001 + tools 转 List[str] + chat_id）
- 员工 agent 异常 → 降级 demo_engine（不 500）
- 消费者 /api/consumer/chat → run_consumer_agent（物流：B 真实订单；need_human=False）
- 消费者投诉 → need_human=True → 接入 HUMAN_SESSIONS（员工端人工工作台可见，转人工闭环保留）

无 DeepSeek key（.env 由 A 负责），意图识别/生成用 fake LLM（monkeypatch chat_completion）。
"""
import json

import pytest

from src.api import demo_engine
from src.config.settings import settings


@pytest.fixture()
def use_real_agent(monkeypatch):
    """开启 USE_REAL_AGENT（测试内生效，结束后还原）。"""
    monkeypatch.setattr(settings, "use_real_agent", True)
    yield


def _patch_employee_llm(monkeypatch, intent: str = "售后纠纷", answer: str = "已按《商品破损赔付SOP》处理。"):
    fake = _make_fake(intent, answer)
    monkeypatch.setattr("src.llm.chat_completion", fake)
    monkeypatch.setattr("src.agents.employee_agent.dispatcher.chat_completion", fake)


def _patch_consumer_llm(monkeypatch, intent: str, params: dict, answer: str = "已为您查询到物流信息。"):
    fake = _make_fake(intent, answer, params)
    monkeypatch.setattr("src.llm.chat_completion", fake)
    monkeypatch.setattr("src.agents.consumer_agent.graph.chat_completion", fake)


def _make_fake(intent: str, answer: str, params: dict | None = None):
    """fake chat_completion：json_mode=True → 意图 JSON；否则 → 固定生成文本。"""

    def fake(messages, json_mode=False, temperature=0.1):
        if json_mode:
            data = {"intent": intent, "confidence": 0.9}
            if params is not None:
                data["params"] = params
            return json.dumps(data, ensure_ascii=False), None
        return answer, None

    return fake


# ── 员工端 ──


def test_employee_chat_via_agent(client, use_real_agent, monkeypatch):
    """USE_REAL_AGENT=true：员工售后走 dispatch → doc004 + T20260001 + tools(List[str]) + chat_id"""
    _patch_employee_llm(monkeypatch, "售后纠纷", "已按《商品破损赔付SOP》v4.1 处理：核实破损凭证后 48 小时内补发或退款。")
    res = client.post("/api/employee/chat", json={
        "query": "客户收到商品破损怎么赔付", "user_role": "客服", "session_id": "sess_ag1"})
    assert res.status_code == 200
    data = res.json()["data"]
    assert set(data.keys()) == {"answer", "reference_list", "confidence", "tools_called", "chat_id"}
    assert any(r.get("doc_id") == "doc004" for r in data["reference_list"]), "agent RAG 应命中 doc004"
    assert any(r.get("ticket_id") == "T20260001" for r in data["reference_list"]), "agent 工单工具应返回 T20260001"
    assert data["tools_called"], "agent tools_called 非空"
    assert all(isinstance(t, str) for t in data["tools_called"]), "tools_called 契约 List[str]（转 tool 名）"
    assert isinstance(data["chat_id"], int)


def test_employee_chat_agent_fallback_to_demo(client, use_real_agent, monkeypatch):
    """USE_REAL_AGENT=true 但 Agent 抛异常 → 降级 demo_engine，不 500"""

    def boom(messages, json_mode=False, temperature=0.1):
        raise RuntimeError("LLM 服务不可用")

    monkeypatch.setattr("src.llm.chat_completion", boom)
    monkeypatch.setattr("src.agents.employee_agent.dispatcher.chat_completion", boom)
    res = client.post("/api/employee/chat", json={
        "query": "客户收到商品破损怎么赔付", "user_role": "客服", "session_id": "sess_ag2"})
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["chat_id"] and isinstance(data["chat_id"], int)
    assert data["reference_list"], "降级 demo_engine 应正常返回引用"


# ── 消费者端 ──


def test_consumer_chat_via_agent_logistics(client, use_real_agent, monkeypatch):
    """USE_REAL_AGENT=true：消费者物流走 run_consumer_agent → B 真实订单物流（need_human=False）"""
    _patch_consumer_llm(monkeypatch, "物流", {"order_id": "O20260001"}, "您的订单 O20260001 当前运输中。")
    res = client.post("/api/consumer/chat", json={
        "query": "物流到哪了", "session_id": "sess_ag3", "consumer_id": "C0001"})
    assert res.status_code == 200
    data = res.json()["data"]
    assert set(data.keys()) == {"answer", "confidence", "need_human"}
    assert data["need_human"] is False
    assert data["confidence"] > 0.5, "工具路径成功置信度应为 0.9"
    assert "O20260001" in data["answer"]


def test_consumer_chat_agent_human_handoff_kept(client, use_real_agent, monkeypatch):
    """USE_REAL_AGENT=true：投诉 → need_human=True → 接入 HUMAN_SESSIONS（转人工闭环保留）"""
    _patch_consumer_llm(monkeypatch, "投诉", {}, "您的诉求我们非常重视，已为您转接人工客服～")
    res = client.post("/api/consumer/chat", json={
        "query": "我要投诉", "session_id": "sess_ag4", "consumer_id": "cons_002"})
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["need_human"] is True
    # 会话已接入人工（员工端工作台可见）
    s = demo_engine.HUMAN_SESSIONS.get("sess_ag4")
    assert s is not None, "need_human 会话应接入 HUMAN_SESSIONS"
    assert s["consumer_id"] == "cons_002"
    assert s["status"] in ("waiting", "serving")
