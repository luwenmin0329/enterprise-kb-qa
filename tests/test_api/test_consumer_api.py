# -*- coding: utf-8 -*-
"""消费者端接口测试（SDD 12.1 问答主流程 · 消费者部分 + 统一返回格式 SDD 5.2）"""
from .. import assert_envelope, login  # noqa: F401


def test_consumer_chat_success(client):
    """消费者售前咨询：返回 answer/confidence/need_human，code=0；回答引用 B 真实商品（P0001 连衣裙）"""
    res = client.post("/api/consumer/chat", json={
        "query": "这件连衣裙有L码吗", "session_id": "sess_t1", "consumer_id": "cons_001"})
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    assert set(body["data"].keys()) == {"answer", "confidence", "need_human"}
    assert isinstance(body["data"]["answer"], str) and body["data"]["answer"]
    # 联调后：答案来自 B 的 product.get_product（P0001 女士法式碎花连衣裙，含 L 码尺码表）
    assert "连衣裙" in body["data"]["answer"]
    assert 0 <= body["data"]["confidence"] <= 1
    assert body["data"]["need_human"] is False


def test_consumer_chat_complaint_turns_human(client):
    """投诉/纠纷类 → 直接转人工（SDD 3.2.1 分支）"""
    body = client.post("/api/consumer/chat", json={
        "query": "我要投诉你们，卖假货", "session_id": "sess_t2", "consumer_id": "cons_001"}).json()
    assert_envelope(body)
    assert body["data"]["need_human"] is True
    assert "人工客服" in body["data"]["answer"]


def test_consumer_chat_coupon_answers(client):
    """优惠券类问题不再一律转人工：返回当前生效券清单（B 真实数据）+ 规则引用（2026-09-16 修复）"""
    body = client.post("/api/consumer/chat", json={
        "query": "优惠券用不了怎么办", "session_id": "sess_t3", "consumer_id": "cons_001"}).json()
    assert_envelope(body)
    assert body["data"]["need_human"] is False
    assert "优惠券" in body["data"]["answer"]
    assert "当前生效的优惠券" in body["data"]["answer"], "应列出 B 的生效券（满减/免运费）"
    assert body["data"]["confidence"] >= 0.4


def test_consumer_chat_unknown_intent_guides(client):
    """未知意图 → 引导可咨询范围（低置信，不再假装转接人工；SDD 3.1.1 分支调整）"""
    body = client.post("/api/consumer/chat", json={
        "query": "今天天气怎么样", "session_id": "sess_t3b", "consumer_id": "cons_001"}).json()
    assert_envelope(body)
    assert body["data"]["confidence"] < 0.4
    assert body["data"]["need_human"] is True
    assert "您可以咨询" in body["data"]["answer"], "应给出可咨询范围引导，而非仅'转接人工'"


def test_consumer_chat_empty_query_1001(client):
    """空 query → 1001 参数错误（SDD 5.3）"""
    res = client.post("/api/consumer/chat", json={
        "query": "", "session_id": "sess_t4", "consumer_id": "cons_001"})
    assert res.status_code == 400
    body = res.json()
    assert_envelope(body, code=1001)


def test_consumer_history(client):
    """消费者历史：返回 history_list（SDD 5.2.2）"""
    res = client.get("/api/consumer/history", params={"consumer_id": "cons_001", "session_id": ""})
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    assert isinstance(body["data"]["history_list"], list)


def test_consumer_human_handoff_loop(client):
    """转人工接入闭环（2026-09-16）：
    消费者转人工 → 创建会话 → 员工端可回复 → 消费者轮询可见（员工接口见 test_employee_api）"""
    # ① 消费者回复"转人工" → 接入提示（need_human True）
    body = client.post("/api/consumer/chat", json={
        "query": "转人工", "session_id": "sess_h1", "consumer_id": "cons_001"}).json()
    assert_envelope(body)
    assert body["data"]["need_human"] is True
    assert "人工客服" in body["data"]["answer"] and "小安" in body["data"]["answer"]

    # ② 会话已转人工：后续消息不再走 AI 意图，返回客服排队提示（same session）
    body2 = client.post("/api/consumer/chat", json={
        "query": "我的订单什么时候到", "session_id": "sess_h1", "consumer_id": "cons_001"}).json()
    assert_envelope(body2)
    assert body2["data"]["need_human"] is True
    assert "客服" in body2["data"]["answer"]

    # ③ 员工端回复后（见员工测试），消费者轮询可见
    from src.api.demo_engine import staff_reply  # 直接调引擎模拟员工回复（员工接口另有测试）
    assert staff_reply("sess_h1", "kefu_001", "您好，您的订单预计明天下午送达～")
    res = client.get("/api/consumer/human-replies",
                     params={"session_id": "sess_h1", "consumer_id": "cons_001"})
    body3 = res.json()
    assert_envelope(body3)
    assert body3["data"]["serving"] is True
    assert any("明天下午" in r["text"] for r in body3["data"]["replies"])

    # ④ 越权/不存在的会话 → 空列表（不泄漏他人会话）
    res4 = client.get("/api/consumer/human-replies",
                      params={"session_id": "sess_h1", "consumer_id": "cons_002"})
    body4 = res4.json()
    assert_envelope(body4)
    assert body4["data"]["replies"] == [] and body4["data"]["serving"] is False
    res5 = client.get("/api/consumer/human-replies",
                      params={"session_id": "sess_nope", "consumer_id": "cons_001"})
    body5 = res5.json()
    assert_envelope(body5)
    assert body5["data"]["replies"] == [] and body5["data"]["serving"] is False


def test_trace_id_header_present(client):
    """每个请求响应头带 X-Trace-Id（SDD 5.2 trace_id 可追踪）"""
    res = client.get("/health")
    assert res.headers.get("X-Trace-Id")
