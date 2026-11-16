# -*- coding: utf-8 -*-
"""员工端接口测试（SDD 12.1 员工部分 + 12.3 置信度分支 + 前置过滤 1003）

说明（2026-09-16）：conftest 已强制测试环境 use_real_agent=False（demo_engine 回归基线）；
A 的 Agent 路由链路由 test_agent_router.py 单独覆盖。
"""
from .. import assert_envelope  # noqa: F401


def test_employee_chat_success(client):
    """员工售后纠纷：返回 answer + reference_list + confidence + tools_called + chat_id（SDD 5.2.3）

    联调后：引用来自 B 真实数据（doc004 商品破损赔付SOP v4.1 / 工单 T20260001 商品破损·已退款）。
    """
    res = client.post("/api/employee/chat", json={
        "query": "客户收到商品破损怎么赔付", "user_role": "客服", "session_id": "sess_e1"})
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    data = body["data"]
    assert set(data.keys()) == {"answer", "reference_list", "confidence", "tools_called", "chat_id"}
    assert data["reference_list"], "员工端回答必须附引用（SDD 2.3 约束3）"
    assert any(r.get("doc_id") == "doc004" for r in data["reference_list"])
    assert any(r.get("ticket_id") == "T20260001" for r in data["reference_list"])
    assert data["tools_called"]
    assert isinstance(data["chat_id"], int)


def test_employee_chat_unknown_intent_low_confidence(client):
    """未识别意图 → 低置信度 + 提示人工选择（SDD 3.2.2 路由置信度低分支）"""
    body = client.post("/api/employee/chat", json={
        "query": "今天天气怎么样", "user_role": "客服", "session_id": "sess_e2"}).json()
    assert_envelope(body)
    assert body["data"]["confidence"] < 0.4
    assert "请选择" in body["data"]["answer"]


def test_employee_chat_permission_denied_1003(client):
    """运营人员查售后SOP（after_sales_sop 不含运营）→ 前置过滤后为空 → 1003（SDD-SUPPLEMENT 3.4）"""
    res = client.post("/api/employee/chat", json={
        "query": "客户商品破损怎么赔付", "user_role": "运营", "session_id": "sess_e3"})
    assert res.status_code == 403
    assert_envelope(res.json(), code=1003)


def test_employee_chat_unknown_role_1001(client):
    """未知角色 → 1001 参数错误"""
    res = client.post("/api/employee/chat", json={
        "query": "随便问问", "user_role": "黑客", "session_id": "sess_e4"})
    assert res.status_code == 400
    assert_envelope(res.json(), code=1001)


def test_employee_chat_partial_filter_keeps_authorized_refs(client):
    """客服问运营规则：coupon_rules 文档 + 生效券保留；越权（platform_rules 等）被剔除"""
    from src.mcp_tools._data import load_confluence_docs

    body = client.post("/api/employee/chat", json={
        "query": "优惠券叠加不生效怎么处理", "user_role": "客服", "session_id": "sess_e5"}).json()
    assert_envelope(body)
    refs = body["data"]["reference_list"]
    doc_ids = [r["doc_id"] for r in refs if "doc_id" in r]
    coupon_ids = [r.get("coupon_id") for r in refs if "coupon_id" in r]
    assert doc_ids, "客服可访问的券规则文档应保留"
    assert "CP2026006" in coupon_ids, "生效中券（满500减80 大家电）应作为引用保留"
    # 前置过滤后不残留越权文档（platform_rules 等对客服不可见）
    visible = {d["doc_id"] for d in load_confluence_docs() if "客服" in d["allowed_roles"]}
    assert all(doc in visible for doc in doc_ids)


def test_employee_history(client):
    """员工历史（SDD 5.2.3）：强制鉴权 + 仅返回本人记录（员工间不可互访）

    覆盖：① 未登录 → 1002；② 伪造他人 user_id → 仍只返回本人；③ 本人能看到自己的历史。
    """
    # ① 未登录：强制鉴权，401/1002
    res = client.get("/api/employee/history", params={"user_id": "", "session_id": ""})
    assert res.status_code == 401
    assert_envelope(res.json(), code=1002)

    # 登录 kefu_001 拿 token
    login = client.post("/api/auth/login", json={"username": "kefu_001", "password": "123456"})
    assert login.status_code == 200
    token = login.json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ② 正常请求：只返回 kefu_001 自己的记录
    res = client.get("/api/employee/history", params={"session_id": ""}, headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    items = body["data"]["history_list"]
    assert isinstance(items, list)
    assert items, "kefu_001 应有种子历史（客户收到商品破损怎么处理）"
    assert all(it["user_id"] == "kefu_001" for it in items), "历史必须全部属于当前员工本人"
    assert all(it["query"] != "平台活动怎么报名" for it in items), "不得包含其他员工（yunying_001）的历史"

    # ③ 伪造他人 user_id 也无法互访：结果与不带 user_id 完全一致
    res2 = client.get("/api/employee/history",
                      params={"user_id": "yunying_001", "session_id": ""}, headers=headers)
    assert res2.status_code == 200
    items2 = res2.json()["data"]["history_list"]
    assert [it["chat_id"] for it in items2] == [it["chat_id"] for it in items], "伪造 user_id 不影响返回（以 token 为准）"


def test_employee_human_sessions(client):
    """转人工会话工作台（2026-09-16）：未登录拒绝；登录后可看列表、消息明细并回复消费者"""
    # ① 未登录 → 1002（强制鉴权）
    res = client.get("/api/employee/human-sessions")
    assert res.status_code == 401
    assert_envelope(res.json(), code=1002)

    login = client.post("/api/auth/login", json={"username": "kefu_001", "password": "123456"})
    assert login.status_code == 200
    token = login.json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # ② 造一个转人工会话（消费者端已转人工）
    from src.api.demo_engine import consumer_chat
    consumer_chat("转人工", "sess_h_emp", "cons_003")

    # ③ 员工端列表可见（含消费者信息、最后消息、状态）
    res2 = client.get("/api/employee/human-sessions", headers=headers)
    assert res2.status_code == 200
    items = res2.json()["data"]["items"]
    assert items, "应有转人工会话"
    hit = next(s for s in items if s["session_id"] == "sess_h_emp")
    assert hit["consumer_id"] == "cons_003"
    assert hit["status"] in ("waiting", "serving")
    assert hit["message_count"] >= 1

    # ④ 消息明细：包含消费者消息
    res3 = client.get("/api/employee/human-session",
                      params={"session_id": "sess_h_emp"}, headers=headers)
    assert res3.status_code == 200
    data = res3.json()["data"]
    assert data["session_id"] == "sess_h_emp"
    assert any(m["from"] == "consumer" and m["text"] == "转人工" for m in data["messages"])

    # ⑤ 员工回复 → 保存成功，状态变服务中
    res4 = client.post("/api/employee/human-reply", json={
        "session_id": "sess_h_emp", "text": "您好，已收到您的问题，正在为您处理～"}, headers=headers)
    assert res4.status_code == 200
    assert_envelope(res4.json())
    assert res4.json()["data"]["saved"] is True

    # 回复后消息明细含客服消息（员工身份按 token 取 kefu_001）
    res5 = client.get("/api/employee/human-session",
                      params={"session_id": "sess_h_emp"}, headers=headers)
    staff_msgs = [m for m in res5.json()["data"]["messages"] if m["from"] == "staff"]
    assert staff_msgs, "应有员工回复消息"
    assert staff_msgs[-1]["staff"] == "kefu_001"

    # ⑥ 不存在的会话 → 404/1004
    res6 = client.post("/api/employee/human-reply", json={
        "session_id": "sess_nope", "text": "测试"}, headers=headers)
    assert res6.status_code == 404
    assert_envelope(res6.json(), code=1004)
