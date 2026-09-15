# -*- coding: utf-8 -*-
"""商城接口（消费者商城页对接 B 的 data/raw 真实数据，M5-7 联调）

数据源：B 的 `src/mcp_tools/_data.py` 加载器（data/raw/products/*.json）。
- 商品/券为 B 模拟业务数据（SDD 4.3）：20 个商品 / 10 个券批次 / 5 类目。
- 首页分类/热卖商品由商品数据动态推导，不写死前端演示值。

已接入（本轮）：
    GET /api/shop/home          首页聚合：分类 / 热门标签 / 热卖商品 / 公告（游客公开）
    GET /api/shop/goods/search  商品搜索：keyword / category / page / page_size（游客公开）
    GET /api/shop/coupon/list   优惠券列表（仅生效中；游客公开）
    商品主图：main.py 挂载 /api/shop/images 静态服务，image_url 已转为可访问 URL

后续待接（TODO(联调)）：
    - 购物车 / 消息：需要用户鉴权 + B 侧订单/通知数据，留待登录体系统一后接入
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query

from src.mcp_tools._data import load_coupons, load_products
from src.api.response import ok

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
