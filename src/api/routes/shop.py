# -*- coding: utf-8 -*-
"""商城接口（消费者商城页对接 B 的 data/raw 真实数据，M5-7 联调）

数据源：B 的 `src/mcp_tools/_data.py` 加载器（data/raw/products/*.json）。
- 商品/券为 B 模拟业务数据（SDD 4.3）：20 个商品 / 10 个券批次 / 5 类目。
- 首页分类/热卖商品由商品数据动态推导，不写死前端演示值。

已接入（2026-09-15）：
    GET /api/shop/home                 首页聚合：分类 / 热门标签 / 热卖商品 / 公告（游客公开）
    GET /api/shop/goods/search         商品搜索：keyword / category / page / page_size（游客公开）
    GET /api/shop/coupon/list          优惠券列表（仅生效中；游客公开）
    商品主图：main.py 挂载 /api/shop/images 静态服务，image_url 已转为可访问 URL

【本轮新增 · 订单/支付/个人设置/地址（C 侧 Demo，全部需登录）】
    GET  /api/shop/user/profile            个人资料查询（无记录返回默认模板）
    PUT  /api/shop/user/profile            保存个人资料（昵称/头像色/性别/生日/简介）
    GET  /api/shop/address/list            收货地址列表（默认地址排前）
    POST /api/shop/address                 新增收货地址
    PUT  /api/shop/address/{id}            修改收货地址
    DELETE /api/shop/address/{id}          删除收货地址
    PUT  /api/shop/address/{id}/default    设为默认地址（同用户其他地址自动取消默认）
    GET  /api/shop/order/list              订单列表（分页，按下单时间倒序）
    GET  /api/shop/order/{order_id}        订单详情（含商品明细）
    POST /api/shop/order/create            创建订单（address_id + items，价格以 B 商品数据为准）
    POST /api/shop/order/pay/{order_id}    模拟支付（pending → paid）
    POST /api/shop/order/cancel/{order_id} 取消订单（仅 pending 可取消）

数据落库：4 张 C 侧 Demo 表（shop_user_profile / shop_address / shop_order / shop_order_item，
见 src/db/models.py，负责人 C），与 B 的 SQLite 同库、init_models() 幂等建表。
后续待办（TODO(联调)）：购物车服务端化 / 券核销 / B 侧订单体系就绪后切换数据源。
"""
from __future__ import annotations

import re
import random
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from src.mcp_tools._data import load_coupons, load_products
from src.api.response import ok
from src.api.routes.auth import get_current_user
from src.api.response import ApiException
from src.db.models import ShopAddress, ShopCouponClaim, ShopOrder, ShopOrderItem, ShopUserProfile
from src.db.session import get_db

router = APIRouter(prefix="/api/shop", tags=["商城"])

# 首页静态板块（参照设计稿文案；分类与热卖商品来自 B 数据）
HOT_TAGS: List[str] = ["热销", "新品", "促销", "限时特惠", "品牌精选", "高端",
                       "性价比", "时尚", "实用", "智能", "环保", "健康"]
ANNOUNCEMENT: str = "公告：近期物流高峰期，请您耐心等待"

# 【修复：消费者端商品图片不显示】商品主图 URL 前缀
# data/raw/products/products.json 中 image_url 是相对路径（如 "images/P0001.jpg"，相对 products/ 目录）；
# main.py 已把 data/raw/products/images 挂载为 /api/shop/images 静态服务，这里统一转成可访问 URL。
IMAGE_BASE: str = "/api/shop/images"

_HOT_TOP_N = 4  # 首页热卖商品条数（与设计稿一致：热销1~4号）

# 订单状态机（C 侧 Demo）：pending 待支付 / paid 已支付 / cancelled 已取消
ORDER_STATUS_PENDING = "pending"
ORDER_STATUS_PAID = "paid"
ORDER_STATUS_CANCELLED = "cancelled"
ORDER_STATUS_TEXT = {
    ORDER_STATUS_PENDING: "待支付",
    ORDER_STATUS_PAID: "已支付 · 待发货",
    ORDER_STATUS_CANCELLED: "已取消",
}

_DEFAULT_PROFILE = {
    "nickname": "",
    "avatar_color": "#1677ff",
    "gender": "保密",
    "birthday": "",
    "bio": "",
}


def _abs_image_url(raw: str) -> str:
    """商品主图相对路径 → 前端可访问 URL。

    - 空值：原样返回空串（前端降级为渐变底色占位）
    - 已是完整 URL（http/https）或以 / 开头的站点路径：原样返回
    - 其余相对路径（如 images/P0001.jpg）：转成 /api/shop/images/<文件名>
    """
    if not raw:
        return ""
    if raw.startswith(("http://", "https://", "/")):
        return raw
    return f"{IMAGE_BASE}/{raw.rsplit('/', 1)[-1]}"


def _to_goods_item(p: Dict[str, Any]) -> Dict[str, Any]:
    """商品 → 商城展示字段（id/名称/价格/分类/规格/主图/销售文案）"""
    return {
        "id": p["product_id"],
        "name": p.get("name", ""),
        "price": p.get("price", 0),
        "category": p.get("category", ""),
        "spec": p.get("spec", ""),
        "image_url": _abs_image_url(p.get("image_url", "")),
        "stock": p.get("stock", 0),
        "params": p.get("params", {}),
    }


def _to_address_row(a: ShopAddress) -> Dict[str, Any]:
    """地址 ORM → 接口字段"""
    return {
        "address_id": a.address_id,
        "receiver": a.receiver,
        "phone": a.phone,
        "province": a.province,
        "city": a.city,
        "district": a.district,
        "detail": a.detail,
        "full": " ".join(x for x in [a.province, a.city, a.district, a.detail] if x),
        "tag": a.tag,
        "is_default": bool(a.is_default),
    }


def _to_order_row(o: ShopOrder, items: Optional[List[ShopOrderItem]] = None) -> Dict[str, Any]:
    """订单 ORM → 接口字段（含明细快照 + 主图可访问 URL）"""
    row: Dict[str, Any] = {
        "order_id": o.order_id,
        "status": o.status,
        "status_text": ORDER_STATUS_TEXT.get(o.status, o.status),
        "total_amount": o.total_amount,
        "item_count": o.item_count,
        "receiver": o.receiver,
        "phone": o.phone,
        "address_text": o.address_text,
        "remark": o.remark,
        "created_at": o.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "paid_at": o.paid_at.strftime("%Y-%m-%d %H:%M:%S") if o.paid_at else "",
        "cancelled_at": o.cancelled_at.strftime("%Y-%m-%d %H:%M:%S") if o.cancelled_at else "",
    }
    if items is not None:
        row["items"] = [{
            "goods_id": it.goods_id,
            "name": it.name,
            "price": it.price,
            "qty": it.qty,
            "spec": it.spec,
            "image_url": _abs_image_url(it.image_url),
        } for it in items]
    return row


# ================= 个人资料（个人设置页） =================

@router.get("/user/profile", summary="个人资料查询")
def get_profile(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """查询当前登录消费者的个人资料；未设置过时返回默认模板（首次进入编辑态友好）。"""
    with get_db() as session:
        row = session.get(ShopUserProfile, user["user_id"])
    profile = _DEFAULT_PROFILE | {
        "nickname": row.nickname,
        "avatar_color": row.avatar_color,
        "gender": row.gender,
        "birthday": row.birthday,
        "bio": row.bio,
    } if row else dict(_DEFAULT_PROFILE)
    profile["username"] = user.get("sub", "")
    return ok(profile)


@router.put("/user/profile", summary="保存个人资料")
def update_profile(
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """保存个人资料（upsert）：昵称 / 头像色 / 性别 / 生日 / 简介。字段缺失时保持原值。"""
    with get_db() as session:
        row = session.get(ShopUserProfile, user["user_id"])
        if row is None:
            row = ShopUserProfile(user_id=user["user_id"], **_DEFAULT_PROFILE)
            session.add(row)
        # 逐字段更新（缺失字段不覆盖）
        for key in ("nickname", "avatar_color", "gender", "birthday", "bio"):
            if key in payload:
                setattr(row, key, str(payload.get(key, "")).strip())
        session.commit()
    return ok({"saved": True})


# ================= 收货地址管理 =================

@router.get("/address/list", summary="收货地址列表")
def list_addresses(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """地址列表：默认地址排第一，其余按下单时间倒序。"""
    with get_db() as session:
        rows = (
            session.query(ShopAddress)
            .filter(ShopAddress.user_id == user["user_id"])
            .order_by(ShopAddress.is_default.desc(), ShopAddress.created_at.desc())
            .all()
        )
    return ok({"total": len(rows), "items": [_to_address_row(a) for a in rows]})


@router.post("/address", summary="新增收货地址")
def create_address(
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """新增地址。required：receiver / phone / detail；首个地址自动设为默认。"""
    receiver = str(payload.get("receiver", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    detail = str(payload.get("detail", "")).strip()
    if not receiver or not phone or not detail:
        raise ApiException(code=1001, message="收货人、手机号、详细地址为必填项", http_status=400)

    with get_db() as session:
        exists = (
            session.query(ShopAddress)
            .filter(ShopAddress.user_id == user["user_id"])
            .count()
        )
        addr = ShopAddress(
            user_id=user["user_id"],
            receiver=receiver,
            phone=phone,
            province=str(payload.get("province", "")).strip(),
            city=str(payload.get("city", "")).strip(),
            district=str(payload.get("district", "")).strip(),
            detail=detail,
            tag=str(payload.get("tag", "")).strip(),
            is_default=(exists == 0),  # 首条地址自动设为默认
        )
        session.add(addr)
        session.flush()
        row = _to_address_row(addr)
        session.commit()
    return ok(row)


@router.put("/address/{address_id}", summary="修改收货地址")
def update_address(
    address_id: int,
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """修改地址（仅本人地址）。receiver/phone/detail 为空时保留原值。"""
    with get_db() as session:
        addr = (
            session.query(ShopAddress)
            .filter(ShopAddress.address_id == address_id,
                    ShopAddress.user_id == user["user_id"])
            .first()
        )
        if addr is None:
            raise ApiException(code=1004, message="地址不存在", http_status=404)
        for key in ("receiver", "phone", "province", "city", "district", "detail", "tag"):
            if key in payload and payload.get(key) is not None:
                setattr(addr, key, str(payload.get(key, "")).strip())
        session.commit()
        return ok(_to_address_row(addr))


@router.delete("/address/{address_id}", summary="删除收货地址")
def delete_address(
    address_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """删除地址（仅本人地址）。若删除的是默认地址，剩余地址中最早的一条自动升为默认。"""
    with get_db() as session:
        addr = (
            session.query(ShopAddress)
            .filter(ShopAddress.address_id == address_id,
                    ShopAddress.user_id == user["user_id"])
            .first()
        )
        if addr is None:
            raise ApiException(code=1004, message="地址不存在", http_status=404)
        was_default = bool(addr.is_default)
        session.delete(addr)
        session.flush()
        if was_default:
            first = (
                session.query(ShopAddress)
                .filter(ShopAddress.user_id == user["user_id"])
                .order_by(ShopAddress.created_at.asc())
                .first()
            )
            if first is not None:
                first.is_default = True
        session.commit()
    return ok({"deleted": True})


@router.put("/address/{address_id}/default", summary="设为默认地址")
def set_default_address(
    address_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """设为默认：先把该用户全部地址置为非默认，再置目标为默认（事务保证唯一默认）。"""
    with get_db() as session:
        addr = (
            session.query(ShopAddress)
            .filter(ShopAddress.address_id == address_id,
                    ShopAddress.user_id == user["user_id"])
            .first()
        )
        if addr is None:
            raise ApiException(code=1004, message="地址不存在", http_status=404)
        session.query(ShopAddress).filter(ShopAddress.user_id == user["user_id"]).update(
            {ShopAddress.is_default: False}
        )
        addr.is_default = True
        session.commit()
    return ok({"default_address_id": address_id})


# ================= 订单 + 模拟支付 =================

def _product_price_map() -> Dict[str, float]:
    """B 商品数据 → {product_id: price}，创建订单时以服务端价格为准（防客户端改价）。"""
    return {p["product_id"]: p.get("price", 0) for p in load_products()}


# ================= 优惠券（领取 + 下单抵扣，2026-09-18 修复） =================
# 背景：此前优惠券页「领取」仅前端标记（页面自述半成品），下单不抵扣。
# 修复：领取落库（shop_coupon_claim 表），订单创建支持 coupon_id 校验并按券规则抵扣。


def _coupon_discount(coupon: Dict[str, Any], total: float) -> float:
    """按券规则计算抵扣金额（不超订单总额）：
    - 满减：抵扣 discount 元（满 threshold 可用）
    - 折扣：discount 为折扣率（如 0.9=9折），抵扣 total×(1-discount)
    - 免运费：discount 为运费金额（如 12 元），抵扣该金额
    """
    ctype = coupon.get("type", "满减")
    discount = float(coupon.get("discount", 0) or 0)
    if ctype == "折扣" and 0 < discount < 1:
        return round(total * (1 - discount), 2)
    return round(min(discount, total), 2)


@router.post("/coupon/claim", summary="领取优惠券（登录）")
def coupon_claim(
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """领取优惠券：
    - 券必须存在且状态为「生效中」（B 的 load_coupons()）
    - 同一用户同一券只能领一次（重复领取返回 1001）
    - 领取记录落库 shop_coupon_claim（C 侧 Demo 表）
    """
    coupon_id = str(payload.get("coupon_id", "")).strip()
    if not coupon_id:
        raise ApiException(code=1001, message="请选择要领取的优惠券", http_status=400)
    coupon = next((c for c in load_coupons() if c.get("coupon_id") == coupon_id), None)
    if coupon is None:
        raise ApiException(code=1004, message="优惠券不存在", http_status=404)
    if coupon.get("status") != "生效中":
        raise ApiException(code=1001, message="该优惠券已过期，无法领取", http_status=400)
    with get_db() as session:
        exist = (
            session.query(ShopCouponClaim)
            .filter(ShopCouponClaim.user_id == user["user_id"],
                    ShopCouponClaim.coupon_id == coupon_id)
            .first()
        )
        if exist is not None:
            raise ApiException(code=1001, message="您已领取过该优惠券", http_status=400)
        session.add(ShopCouponClaim(user_id=user["user_id"], coupon_id=coupon_id))
        session.commit()
    return ok({"coupon_id": coupon_id, "claimed": True})


@router.get("/coupon/mine", summary="我的已领优惠券（登录）")
def coupon_mine(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """我的优惠券：join B 券数据，只返回生效中的券（含抵扣规则字段）。"""
    coupon_by_id = {c.get("coupon_id"): c for c in load_coupons()}
    items: List[Dict[str, Any]] = []
    with get_db() as session:
        claims = (
            session.query(ShopCouponClaim)
            .filter(ShopCouponClaim.user_id == user["user_id"])
            .order_by(ShopCouponClaim.claimed_at.desc())
            .all()
        )
        for cl in claims:
            if cl.used:
                continue
            c = coupon_by_id.get(cl.coupon_id)
            if c is None or c.get("status") != "生效中":
                continue
            items.append({
                "coupon_id": c.get("coupon_id", ""),
                "coupon_name": c.get("coupon_name", ""),
                "type": c.get("type", ""),
                "threshold": c.get("threshold", 0),
                "discount": c.get("discount", 0),
                "scope": c.get("scope", ""),
                "claimed_at": cl.claimed_at.strftime("%Y-%m-%d %H:%M:%S") if cl.claimed_at else "",
            })
    return ok({"total": len(items), "items": items})


@router.post("/order/create", summary="创建订单（含模拟支付前状态机）")
def create_order(
    payload: Dict[str, Any],
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """创建订单：
    - items: [{goods_id, qty}] 必填且非空，价格以 B 商品数据为准
    - address_id: 必填，必须是本人地址；收货信息做快照
    - 订单初始状态 pending（待支付），随后可 pay（模拟支付）或 cancel
    """
    items = payload.get("items") or []
    if not items:
        raise ApiException(code=1001, message="订单商品不能为空", http_status=400)

    price_map = _product_price_map()
    order_items: List[Dict[str, Any]] = []
    total = 0.0
    count = 0
    for it in items:
        goods_id = str(it.get("goods_id", "")).strip()
        qty = int(it.get("qty", 1) or 1)
        if qty <= 0:
            raise ApiException(code=1001, message="商品数量必须为正整数", http_status=400)
        price = price_map.get(goods_id)
        if price is None:
            raise ApiException(code=1004, message=f"商品不存在: {goods_id}", http_status=404)
        prod = next((p for p in load_products() if p["product_id"] == goods_id), {})
        order_items.append({
            "goods_id": goods_id,
            "name": prod.get("name", goods_id),
            "price": price,
            "qty": qty,
            "spec": prod.get("spec", ""),
            "image_url": prod.get("image_url", ""),
        })
        total += price * qty
        count += qty

    address_id = int(payload.get("address_id", 0) or 0)
    if address_id <= 0:
        raise ApiException(code=1001, message="请选择收货地址", http_status=400)

    # ---- 优惠券抵扣（2026-09-18 修复）：coupon_id 可选，必须是我的已领券且满足门槛 ----
    coupon_id = str(payload.get("coupon_id", "") or "").strip()
    coupon_discount = 0.0
    coupon_name = ""
    if coupon_id:
        coupon = next((c for c in load_coupons() if c.get("coupon_id") == coupon_id), None)
        if coupon is None or coupon.get("status") != "生效中":
            raise ApiException(code=1001, message="优惠券不存在或已失效", http_status=400)
        with get_db() as session:
            claim = (
                session.query(ShopCouponClaim)
                .filter(ShopCouponClaim.user_id == user["user_id"],
                        ShopCouponClaim.coupon_id == coupon_id)
                .first()
            )
        if claim is None:
            raise ApiException(code=1001, message="请先领取该优惠券", http_status=400)
        if claim.used:
            raise ApiException(code=1001, message="该优惠券已使用（一次性）", http_status=400)
        threshold = float(coupon.get("threshold", 0) or 0)
        if total < threshold:
            raise ApiException(
                code=1001,
                message=f"未满足优惠券门槛：满 {threshold:g} 元可用（当前 {total:g} 元）",
                http_status=400,
            )
        coupon_discount = _coupon_discount(coupon, total)
        coupon_name = coupon.get("coupon_name", "") or coupon_id
        total = round(total - coupon_discount, 2)

    with get_db() as session:
        addr = (
            session.query(ShopAddress)
            .filter(ShopAddress.address_id == address_id,
                    ShopAddress.user_id == user["user_id"])
            .first()
        )
        if addr is None:
            raise ApiException(code=1004, message="收货地址不存在", http_status=404)

        order_id = "O" + datetime.now().strftime("%Y%m%d%H%M%S") + f"{random.randint(0, 9999):04d}"
        # 优惠券信息并入备注，便于订单详情/后台核对（2026-09-18 修复）
        remark_text = str(payload.get("remark", "")).strip()
        if coupon_id and coupon_discount > 0:
            coupon_note = f"（已用券：{coupon_name}，优惠 ¥{coupon_discount:g}）"
            remark_text = (remark_text + " " + coupon_note).strip()
        order = ShopOrder(
            order_id=order_id,
            user_id=user["user_id"],
            status=ORDER_STATUS_PENDING,
            total_amount=round(total, 2),
            item_count=count,
            receiver=addr.receiver,
            phone=addr.phone,
            address_text=" ".join(x for x in [addr.province, addr.city, addr.district, addr.detail] if x),
            remark=remark_text,
        )
        session.add(order)
        for oi in order_items:
            session.add(ShopOrderItem(order_id=order_id, **oi))
        session.commit()
        return ok(_to_order_row(order))


@router.get("/order/list", summary="订单列表")
def list_orders(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """订单列表：按下单时间倒序，分页；含商品明细（供列表卡片展示）。"""
    with get_db() as session:
        q = session.query(ShopOrder).filter(ShopOrder.user_id == user["user_id"])
        total = q.count()
        rows = q.order_by(ShopOrder.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        order_ids = [o.order_id for o in rows]
        items_by_order: Dict[str, List[ShopOrderItem]] = {}
        if order_ids:
            for it in session.query(ShopOrderItem).filter(ShopOrderItem.order_id.in_(order_ids)).all():
                items_by_order.setdefault(it.order_id, []).append(it)
    return ok({"total": total, "page": page, "page_size": page_size,
               "items": [_to_order_row(o, items_by_order.get(o.order_id, [])) for o in rows]})


@router.get("/order/{order_id}", summary="订单详情")
def order_detail(
    order_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """订单详情（含商品明细）。仅本人可查（越权返回 1004，不泄露他人订单）。"""
    with get_db() as session:
        order = (
            session.query(ShopOrder)
            .filter(ShopOrder.order_id == order_id,
                    ShopOrder.user_id == user["user_id"])
            .first()
        )
        if order is None:
            raise ApiException(code=1004, message="订单不存在", http_status=404)
        items = (
            session.query(ShopOrderItem)
            .filter(ShopOrderItem.order_id == order_id)
            .all()
        )
        return ok(_to_order_row(order, items))


@router.post("/order/pay/{order_id}", summary="模拟支付")
def pay_order(
    order_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """模拟支付：pending → paid（记录 paid_at）。非待支付状态抛 1001 提示。"""
    with get_db() as session:
        order = (
            session.query(ShopOrder)
            .filter(ShopOrder.order_id == order_id,
                    ShopOrder.user_id == user["user_id"])
            .first()
        )
        if order is None:
            raise ApiException(code=1004, message="订单不存在", http_status=404)
        if order.status != ORDER_STATUS_PENDING:
            raise ApiException(code=1001, message=f"当前状态「{ORDER_STATUS_TEXT.get(order.status, order.status)}」不可支付", http_status=400)
        order.status = ORDER_STATUS_PAID
        order.paid_at = datetime.now()
        # 一次性券：支付成功后标记已用（从订单备注解析券ID）
        if order.remark and "已用券：" in order.remark:
            m = re.search(r"已用券：([A-Za-z0-9]+)", order.remark)
            if m:
                cid = m.group(1)
                claim = (session.query(ShopCouponClaim)
                         .filter(ShopCouponClaim.user_id == order.user_id,
                                 ShopCouponClaim.coupon_id == cid,
                                 ShopCouponClaim.used.is_(False)).first())
                if claim:
                    claim.used = True
        session.commit()
        return ok({"order_id": order_id, "status": order.status, "status_text": ORDER_STATUS_TEXT[order.status]})


@router.post("/order/cancel/{order_id}", summary="取消订单")
def cancel_order(
    order_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """取消订单：仅 pending 可取消（pending → cancelled）。已支付订单不支持线上取消（Demo 提示联系客服）。"""
    with get_db() as session:
        order = (
            session.query(ShopOrder)
            .filter(ShopOrder.order_id == order_id,
                    ShopOrder.user_id == user["user_id"])
            .first()
        )
        if order is None:
            raise ApiException(code=1004, message="订单不存在", http_status=404)
        if order.status != ORDER_STATUS_PENDING:
            raise ApiException(code=1001, message=f"当前状态「{ORDER_STATUS_TEXT.get(order.status, order.status)}」不可取消", http_status=400)
        order.status = ORDER_STATUS_CANCELLED
        order.cancelled_at = datetime.now()
        session.commit()
        return ok({"order_id": order_id, "status": order.status, "status_text": ORDER_STATUS_TEXT[order.status]})


@router.get("/home", summary="商城首页聚合数据")
def home() -> Dict[str, Any]:
    """首页：左侧分类、热门标签、热卖商品、公告（游客公开，无需登录）"""
    products = load_products()
    # 分类：按商品数据实际出现的顺序去重（B 数据 5 类）
    categories: List[str] = []
    for p in products:
        c = p.get("category", "")
        if c and c not in categories:
            categories.append(c)

    hot_goods: List[Dict[str, Any]] = []
    for i, p in enumerate(products[:_HOT_TOP_N]):
        item = _to_goods_item(p)
        item["sales_text"] = f"热销{i + 1}号"
        hot_goods.append(item)

    return ok({
        "categories": categories,
        "hot_tags": HOT_TAGS,
        "hot_goods": hot_goods,
        "announcement": ANNOUNCEMENT,
    })


@router.get("/goods/search", summary="商品搜索（关键词/分类，分页）")
def goods_search(
    keyword: str = Query("", description="搜索关键词：匹配名称/分类/规格/参数"),
    category: str = Query("", description="分类精确筛选（如 3C数码）"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
) -> Dict[str, Any]:
    """商品搜索（游客公开）：keyword 对名称/分类/规格/参数做包含匹配。"""
    products = load_products()

    if category:
        products = [p for p in products if p.get("category") == category]

    kw = keyword.strip()
    if kw:
        k = kw.lower()
        matched: List[Dict[str, Any]] = []
        for p in products:
            hay = " ".join([
                p.get("name", ""),
                p.get("category", ""),
                p.get("spec", ""),
                str(p.get("params", {})),
            ]).lower()
            if k in hay:
                matched.append(p)
        products = matched

    total = len(products)
    start = (page - 1) * page_size
    items = [_to_goods_item(p) for p in products[start:start + page_size]]
    return ok({"total": total, "items": items, "page": page, "page_size": page_size})


@router.get("/coupon/list", summary="优惠券列表（生效中）")
def coupon_list() -> Dict[str, Any]:
    """优惠券列表（游客公开）：只返回生效中的券批次（B 数据 10 个中 3 个生效中）。"""
    items: List[Dict[str, Any]] = []
    for c in load_coupons():
        if c.get("status") != "生效中":
            continue
        items.append({
            "coupon_id": c.get("coupon_id", ""),
            "coupon_name": c.get("coupon_name", ""),
            "type": c.get("type", ""),
            "threshold": c.get("threshold", 0),
            "discount": c.get("discount", 0),
            "scope": c.get("scope", ""),
            "stackable": c.get("stackable", False),
            "valid_to": c.get("valid_to", ""),
            "status": c.get("status", ""),
        })
    return ok({"total": len(items), "items": items})
