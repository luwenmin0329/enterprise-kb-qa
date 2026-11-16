# -*- coding: utf-8 -*-
"""商城接口测试（M5-7 联调：对接 B 的 data/raw 真实数据）

2026-09-15 新增（C 侧 Demo）：个人资料 / 收货地址 / 订单 + 模拟支付 全链路用例。
"""
import pytest

from .. import assert_envelope  # noqa: F401


# ---------- 游客公开接口 ----------

def test_shop_home(client):
    """首页聚合：分类 / 热门标签 / 热卖商品 / 公告（SDD 5.2 统一返回格式）"""
    res = client.get("/api/shop/home")
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    data = body["data"]
    # B 数据 20 个商品、5 类目；热卖取前 4 件（与设计稿热销1~4号一致）
    assert data["categories"], "分类应从 B 商品数据推导"
    assert data["hot_tags"], "热门标签"
    assert data["announcement"]
    assert len(data["hot_goods"]) == 4
    assert all(g.get("sales_text") for g in data["hot_goods"])
    assert all("id" in g and "price" in g for g in data["hot_goods"])


def test_shop_goods_search_keyword(client):
    """商品搜索：关键词命中真实商品（连衣裙 → P0001）"""
    res = client.get("/api/shop/goods/search", params={"keyword": "连衣裙"})
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    data = body["data"]
    assert data["total"] >= 1
    assert any(item["id"] == "P0001" for item in data["items"])


def test_shop_goods_search_category(client):
    """商品搜索：按分类精确筛选（3C数码）"""
    res = client.get("/api/shop/goods/search", params={"category": "3C数码", "page_size": 50})
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    items = body["data"]["items"]
    assert items, "3C数码类目应存在商品"
    assert all(item["category"] == "3C数码" for item in items)


def test_shop_goods_search_pagination(client):
    """商品搜索：分页参数生效"""
    res = client.get("/api/shop/goods/search", params={"page": 1, "page_size": 5})
    body = res.json()
    assert_envelope(body)
    assert len(body["data"]["items"]) <= 5
    assert body["data"]["page"] == 1 and body["data"]["page_size"] == 5


def test_shop_coupon_list_only_active(client):
    """优惠券列表：仅返回生效中的券（B 数据 10 个中 3 个生效中）"""
    res = client.get("/api/shop/coupon/list")
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    items = body["data"]["items"]
    assert body["data"]["total"] == 3
    assert all(item["status"] == "生效中" for item in items)
    assert any(item["coupon_id"] == "CP2026006" for item in items)


# ---------- 鉴权依赖 ----------

@pytest.fixture(scope="module")
def consumer_token(client):
    """注册独立消费者测试账号（避免污染 consumer_001 的订单/地址数据），返回 Bearer token"""
    uname = "t_consumer_001"
    res = client.post("/api/auth/register", json={"username": uname, "password": "123456"})
    if res.status_code != 200:
        # 账号已存在（重复跑测试）：直接登录
        res = client.post("/api/auth/login", json={"username": uname, "password": "123456"})
    assert res.status_code == 200
    body = res.json()
    assert_envelope(body)
    token = body["data"]["token"]
    _clean_shop_data(token)  # 幂等：清掉上次运行残留的 profile/地址/订单
    return f"Bearer {token}"


def _clean_shop_data(token: str) -> None:
    """清理测试账号残留数据（SQLite 持久化：重复跑测试时 user_id 会复用到同一账号）。

    从 token 解出 user_id，删除 shop_user_profile / shop_address / shop_order / shop_order_item
    四张表中该用户的数据，保证用例从干净状态开始（不依赖表结构实现细节，仅按主键外键删）。
    """
    import base64

    # JWT payload 段（HS256 的 payload 是明文 base64url）
    try:
        payload_seg = token.split(".")[1]
        payload_seg += "=" * (-len(payload_seg) % 4)
        payload = __import__("json").loads(base64.urlsafe_b64decode(payload_seg))
        user_id = payload["user_id"]
    except Exception:
        return  # 解不出就不清理，交由断言暴露

    from src.db.models import ShopAddress, ShopOrder, ShopOrderItem, ShopUserProfile
    from src.db.session import get_session_factory

    session = get_session_factory()()
    try:
        order_ids = [oid for (oid,) in session.query(ShopOrder.order_id)
                     .filter(ShopOrder.user_id == user_id).all()]
        if order_ids:
            session.query(ShopOrderItem).filter(ShopOrderItem.order_id.in_(order_ids)).delete()
        session.query(ShopOrder).filter(ShopOrder.user_id == user_id).delete()
        session.query(ShopAddress).filter(ShopAddress.user_id == user_id).delete()
        session.query(ShopUserProfile).filter(ShopUserProfile.user_id == user_id).delete()
        session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()


def test_shop_requires_auth(client):
    """订单/地址/个人资料接口必须登录（未带 token → 1002）"""
    for method, path in [
        ("get", "/api/shop/user/profile"),
        ("get", "/api/shop/address/list"),
        ("get", "/api/shop/order/list"),
        ("post", "/api/shop/order/create"),
    ]:
        kwargs = {"json": {}} if method == "post" else {}
        res = getattr(client, method)(path, **kwargs)
        body = res.json()
        assert body["code"] == 1002, f"{path} 未登录应返回 1002"


# ---------- 个人资料 ----------

def test_shop_profile_default_then_update(client, consumer_token):
    """个人资料：未设置时返回默认模板；PUT 后可回读"""
    headers = {"Authorization": consumer_token}

    res = client.get("/api/shop/user/profile", headers=headers)
    body = res.json()
    assert_envelope(body)
    assert body["data"]["nickname"] == ""
    assert body["data"]["avatar_color"] == "#1677ff"

    res = client.put("/api/shop/user/profile", headers=headers,
                     json={"nickname": "测试昵称", "gender": "男", "bio": "pytest 写入"})
    assert res.status_code == 200
    assert res.json()["data"]["saved"] is True

    res = client.get("/api/shop/user/profile", headers=headers)
    data = res.json()["data"]
    assert data["nickname"] == "测试昵称"
    assert data["gender"] == "男"
    assert data["bio"] == "pytest 写入"


# ---------- 收货地址 ----------

def test_shop_address_crud_and_default(client, consumer_token):
    """地址：新增（首条自动默认）→ 再增（非默认）→ 设默认 → 删除默认后自动升默认"""
    headers = {"Authorization": consumer_token}

    res = client.post("/api/shop/address", headers=headers, json={
        "receiver": "张三", "phone": "13800000001",
        "province": "广东省", "city": "深圳市", "district": "南山区",
        "detail": "pytest 路 1 号", "tag": "公司",
    })
    assert res.status_code == 200
    a1 = res.json()["data"]
    assert a1["is_default"] is True  # 首条自动默认

    res = client.post("/api/shop/address", headers=headers, json={
        "receiver": "李四", "phone": "13800000002",
        "province": "广东省", "city": "广州市", "district": "天河区",
        "detail": "pytest 路 2 号", "tag": "家",
    })
    a2 = res.json()["data"]
    assert a2["is_default"] is False

    # 设 a2 为默认
    res = client.put(f"/api/shop/address/{a2['address_id']}/default", headers=headers, json={})
    assert res.status_code == 200
    assert res.json()["data"]["default_address_id"] == a2["address_id"]

    # 删除默认 a2 → a1 自动升默认
    res = client.delete(f"/api/shop/address/{a2['address_id']}", headers=headers)
    assert res.status_code == 200
    res = client.get("/api/shop/address/list", headers=headers)
    items = res.json()["data"]["items"]
    assert items[0]["address_id"] == a1["address_id"]
    assert items[0]["is_default"] is True

    # 越权访问他人地址：不存在的 id → 1004
    res = client.delete("/api/shop/address/99999", headers=headers)
    assert res.json()["code"] == 1004


# ---------- 订单 + 模拟支付 ----------

def test_shop_order_full_flow(client, consumer_token):
    """订单全链路：创建（价格来自 B 数据）→ 列表含明细 → 详情 → 支付 → 重复支付失败 → 取消 → 状态机"""
    headers = {"Authorization": consumer_token}

    # 建地址
    res = client.post("/api/shop/address", headers=headers, json={
        "receiver": "王五", "phone": "13800000003",
        "province": "广东省", "city": "深圳市", "district": "福田区",
        "detail": "pytest 路 3 号",
    })
    addr_id = res.json()["data"]["address_id"]

    # 创建订单：P0001(连衣裙,259) x2 + P0002(牛仔裤,189) x1 = 707
    res = client.post("/api/shop/order/create", headers=headers, json={
        "address_id": addr_id,
        "remark": "周末配送",
        "items": [{"goods_id": "P0001", "qty": 2}, {"goods_id": "P0002", "qty": 1}],
    })
    assert res.status_code == 200
    order = res.json()["data"]
    assert order["status"] == "pending"
    assert order["total_amount"] == 707.0
    assert order["item_count"] == 3
    assert order["remark"] == "周末配送"
    assert order["receiver"] == "王五"
    order_id = order["order_id"]

    # 订单列表含明细
    res = client.get("/api/shop/order/list", headers=headers)
    items = res.json()["data"]["items"]
    assert any(o["order_id"] == order_id and len(o.get("items", [])) == 2 for o in items)

    # 详情
    res = client.get(f"/api/shop/order/{order_id}", headers=headers)
    detail = res.json()["data"]
    assert detail["item_count"] == 3
    assert any(g["goods_id"] == "P0001" and g["qty"] == 2 for g in detail["items"])
    assert all(g["image_url"] for g in detail["items"]), "订单明细应带主图 URL"

    # 模拟支付
    res = client.post(f"/api/shop/order/pay/{order_id}", headers=headers, json={})
    assert res.json()["data"]["status"] == "paid"

    # 重复支付失败
    res = client.post(f"/api/shop/order/pay/{order_id}", headers=headers, json={})
    assert res.json()["code"] == 1001

    # 已支付订单不可取消
    res = client.post(f"/api/shop/order/cancel/{order_id}", headers=headers, json={})
    assert res.json()["code"] == 1001

    # 再下一单并取消
    res = client.post("/api/shop/order/create", headers=headers, json={
        "address_id": addr_id,
        "items": [{"goods_id": "P0003", "qty": 1}],
    })
    o2 = res.json()["data"]
    res = client.post(f"/api/shop/order/cancel/{o2['order_id']}", headers=headers, json={})
    assert res.json()["data"]["status"] == "cancelled"

    # 越权查询他人订单：不存在/他人订单 → 1004
    res = client.get("/api/shop/order/NO_SUCH_ORDER", headers=headers)
    assert res.json()["code"] == 1004
