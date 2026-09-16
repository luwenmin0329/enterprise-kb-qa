# -*- coding: utf-8 -*-
"""管理后台接口测试（SDD 12.1/12.5 + 鉴权 1002/1003 + 知识库/权限/统计/反馈）"""
from .. import assert_envelope, auth_header, login  # noqa: F401


def test_admin_requires_token_1002(client):
    """无 token 访问管理接口 → 1002 未登录（SDD 5.3）"""
    res = client.get("/api/admin/knowledge/list")
    assert res.status_code == 401
    assert_envelope(res.json(), code=1002)


def test_non_admin_forbidden_1003(client):
    """客服 token 访问管理接口 → 1003 无权限"""
    token = login(client, "kefu_001")
    res = client.get("/api/admin/stats/overview", headers=auth_header(token))
    assert res.status_code == 403
    assert_envelope(res.json(), code=1003)


def test_auth_verify_and_logout(client):
    """鉴权：verify 校验 token；logout 登出（SDD 5.2.1）"""
    token = login(client, "admin_001")
    body = client.get("/api/auth/verify", headers=auth_header(token)).json()
    assert_envelope(body)
    assert body["data"]["valid"] is True
    assert body["data"]["user_role"] == "管理员"

    body = client.post("/api/auth/logout", json={"token": token}).json()
    assert_envelope(body)
    assert body["data"]["success"] is True


def test_knowledge_upload_update_invalidate_list(client):
    """知识库管理：上传 → 列表可见 → 更新 → 失效（SDD 5.2.4 / 12.5）"""
    token = login(client, "admin_001")
    headers = auth_header(token)

    # 上传
    res = client.post("/api/admin/knowledge/upload", headers=headers,
                      data={"allowed_roles": "客服,管理员", "endpoint": "employee"},
                      files={"file": ("test_doc.md", "测试文档内容：客服退款流程", "text/markdown")})
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    doc_id = body["data"]["doc_id"]
    assert body["data"]["status"] == "uploaded"

    # 列表包含
    body = client.get("/api/admin/knowledge/list", params={"page": 1, "size": 100}, headers=headers).json()
    assert any(d["doc_id"] == doc_id for d in body["data"]["doc_list"])

    # 更新
    res = client.put("/api/admin/knowledge/update", headers=headers,
                     data={"doc_id": doc_id},
                     files={"file": ("test_doc.md", "更新后的文档内容", "text/markdown")})
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "updated"

    # 失效
    res = client.put("/api/admin/knowledge/invalidate", headers=headers, json={"doc_id": doc_id})
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "invalidated"
    body = client.get("/api/admin/knowledge/list", params={"page": 1, "size": 100}, headers=headers).json()
    doc = next(d for d in body["data"]["doc_list"] if d["doc_id"] == doc_id)
    assert doc["is_active"] is False

    # 失效不存在的文档 → 5002
    res = client.put("/api/admin/knowledge/invalidate", headers=headers, json={"doc_id": "doc_nope"})
    assert res.status_code == 404
    assert_envelope(res.json(), code=5002)


def test_role_list_and_update(client):
    """权限管理：角色列表 + 更新角色权限 + 非法资源拦截（SDD 5.2.5 / 3.5.4）"""
    token = login(client, "admin_001")
    headers = auth_header(token)

    body = client.get("/api/admin/role/list", headers=headers).json()
    assert_envelope(body)
    roles = body["data"]["role_list"]
    assert len(roles) == 5

    # 更新客服角色：新增 product_data
    res = client.put("/api/admin/role/update", headers=headers, json={
        "role_id": 2, "allowed_resources": ["after_sales_sop", "coupon_rules", "ticket_public", "product_data"]})
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "updated"
    body = client.get("/api/admin/role/list", headers=headers).json()
    role2 = next(r for r in body["data"]["role_list"] if r["role_id"] == 2)
    assert "product_data" in role2["allowed_resources"]

    # 非法资源 → 1001
    res = client.put("/api/admin/role/update", headers=headers, json={
        "role_id": 2, "allowed_resources": ["hack_resource"]})
    assert res.status_code == 400
    assert_envelope(res.json(), code=1001)


def test_stats_overview(client):
    """统计概览：total_chats / confidence_dist / bad_feedback_count（SDD 5.2.7）"""
    token = login(client, "admin_001")
    body = client.get("/api/admin/stats/overview", headers=auth_header(token)).json()
    assert_envelope(body)
    data = body["data"]
    assert data["total_chats"] > 0
    assert set(data["confidence_dist"].keys()) == {"high", "mid", "low"}
    assert data["bad_feedback_count"] >= 0


def test_stats_top_questions_and_tool_usage(client):
    """高频问题 + 工具调用统计"""
    token = login(client, "admin_001")
    headers = auth_header(token)
    body = client.get("/api/admin/stats/top_questions", params={"top_n": 5}, headers=headers).json()
    assert_envelope(body)
    assert isinstance(body["data"]["question_list"], list)

    body = client.get("/api/admin/stats/tool_usage", headers=headers).json()
    assert_envelope(body)
    assert isinstance(body["data"]["tool_stats"], list)


def test_logs_query(client):
    """日志查询：类型过滤 + 分页（SDD 5.2.7 / 8.4）"""
    token = login(client, "admin_001")
    body = client.get("/api/admin/logs", params={"page": 1, "size": 5, "filters": "unauthorized"},
                      headers=auth_header(token)).json()
    assert_envelope(body)
    assert body["data"]["total"] > 0
    assert all(x["log_type"] == "unauthorized" for x in body["data"]["log_list"])


def test_feedback_submit_and_list(client):
    """反馈：提交（合法/非法类型/不存在chat_id） + 列表（SDD 5.2.6）"""
    # 先产生一条对话拿 chat_id
    body = client.post("/api/employee/chat", json={
        "query": "客户商品破损怎么赔付", "user_role": "客服", "session_id": "sess_fb"}).json()
    chat_id = body["data"]["chat_id"]

    res = client.post("/api/feedback/submit", json={"chat_id": chat_id, "feedback_type": "正确", "reason": "准确"})
    assert res.status_code == 200
    assert_envelope(res.json())

    # 非法类型 → 1001（pydantic 校验）
    res = client.post("/api/feedback/submit", json={"chat_id": chat_id, "feedback_type": "还行"})
    assert res.status_code == 400
    assert_envelope(res.json(), code=1001)

    # 不存在的 chat_id → 5002
    res = client.post("/api/feedback/submit", json={"chat_id": 999999, "feedback_type": "正确"})
    assert res.status_code == 404
    assert_envelope(res.json(), code=5002)

    # 列表（管理员）
    token = login(client, "admin_001")
    body = client.get("/api/feedback/list", params={"page": 1, "size": 10}, headers=auth_header(token)).json()
    assert_envelope(body)
    assert body["data"]["total"] > 0
