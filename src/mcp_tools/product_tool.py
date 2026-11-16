# -*- coding: utf-8 -*-
"""
商品&优惠券工具（M2-10 / M5-5 补充：search_product）

资源：product_data（运营/管理员）/ coupon_rules（客服/运营/新人/管理员）
     / redemption_stats（运营/管理员）
对应文档：SDD 6.3（运营规则 Agent）/ 3.5.2（资源权限）/ 14.3 演示案例1（消费者尺码咨询）

设计要点：
- 消费者尺码咨询（SDD 14.3 案例1）：get_product 对消费者开放，仅返回公开字段
  （name/price/spec/params 含尺码表），不含 stock；
- 客服/新人无商品资料权限 → get_product 1003（product_data）；
- search_product（2026-09-20 补充，接口契约对齐）：消费者用自然语言问"碎花连衣裙多少钱"时，
  Agent 先 search_product 拿到 product_id 再 get_product，避免反问商品编号；
  搜索范围名称/类目/品牌，返回字段与 get_product 一致（消费者不含 stock）；
- 券状态查询（SDD 3.5.1 客服可查）：get_coupon 按 coupon_rules 校验；
- 核销统计：get_coupon_stats 按 redemption_stats 校验（运营/管理员）；
- 权限判定用 A 的 check_access（fail-closed），与 rbac 单一事实来源一致。

actions：
    get_product(product_id)            商品详情（按角色裁剪字段）
    search_product(keyword, top_k)     按关键词搜索商品（消费者可用，返回公开摘要）
    get_coupon(coupon_id)              券批次状态（客服/运营/新人/管理员）
    get_coupon_stats(coupon_id)        券核销统计（运营/管理员）
"""
from src.config.constants import RESOURCE_COUPON_RULES, RESOURCE_PRODUCT_DATA, RESOURCE_REDEMPTION_STATS
from src.mcp_tools._data import load_coupons, load_products
from src.mcp_tools.base_tool import BaseTool, NotFoundError, ParamError, PermissionDenied
from src.permissions import check_access

# 消费者可见的公开字段（尺码咨询演示案例，SDD 14.3 案例1）
_CONSUMER_PUBLIC_FIELDS = ("product_id", "name", "category", "spec", "price", "params")


class ProductTool(BaseTool):
    """商品与优惠券工具。"""

    tool_name = "product"
    description = "查询商品资料 / 按关键词搜索商品 / 优惠券状态与核销统计"
    input_schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["get_product", "search_product", "get_coupon", "get_coupon_stats"]},
            "product_id": {"type": "string", "max_length": 50},
            "coupon_id": {"type": "string", "max_length": 50},
            "keyword": {"type": "string", "max_length": 100, "description": "商品搜索关键词（名称/类目/品牌）"},
            "top_k": {"type": "integer", "minimum": 1, "maximum": 20, "default": 3},
        },
        "required": ["action"],
    }
    requires_role = True
    resource_id = None  # 按 action 做资源级校验（见 _run）

    async def _run(self, action: str, user_role: str = "", product_id: str | None = None,
                   coupon_id: str | None = None, keyword: str | None = None,
                   top_k: int = 3, **kwargs) -> dict:
        if action == "get_product":
            if not product_id:
                raise ParamError("参数错误：缺少必填参数 product_id")
            return self._get_product(product_id, user_role)
        if action == "search_product":
            if not keyword:
                raise ParamError("参数错误：缺少必填参数 keyword")
            return self._search_product(keyword, top_k, user_role)
        if action == "get_coupon":
            if not coupon_id:
                raise ParamError("参数错误：缺少必填参数 coupon_id")
            return self._get_coupon(coupon_id, user_role)
        if action == "get_coupon_stats":
            if not coupon_id:
                raise ParamError("参数错误：缺少必填参数 coupon_id")
            return self._get_coupon_stats(coupon_id, user_role)
        raise ParamError(f"参数错误：不支持的 action {action}")

    # ── actions ──

    def _get_product(self, product_id: str, user_role: str) -> dict:
        product = next((p for p in load_products() if p["product_id"] == product_id), None)
        if product is None:
            raise NotFoundError(f"商品不存在：{product_id}")

        from src.config.constants import ROLE_CONSUMER

        if user_role == ROLE_CONSUMER:
            # 消费者尺码咨询：只返回公开字段（SDD 14.3 案例1）
            return {k: product.get(k) for k in _CONSUMER_PUBLIC_FIELDS}

        # 员工：商品资料 product_data（运营/管理员）
        if not check_access(user_role, RESOURCE_PRODUCT_DATA):
            raise PermissionDenied(f"无权访问商品资料（角色 {user_role}）")
        return dict(product)

    def _search_product(self, keyword: str, top_k: int, user_role: str) -> dict:
        """按关键词搜索商品（2026-09-20，2-gram 分词匹配）。

        消费者问"碎花连衣裙多少钱"时，Agent 先 search_product 拿到 product_id，
        再 get_product 取详情，避免反问商品编号。
        搜索范围：商品名称、类目、品牌（params.brand）。
        匹配：完整关键词包含 + 2-gram（连续两字）分词命中，
        解决"蓝牙耳机"搜不到"蓝牙降噪耳机"这类中间插字问题（不依赖 jieba）。
        返回字段与 get_product 一致：消费者只含公开字段（不含 stock），
        员工含完整商品信息。空结果 total=0，不报错。
        """
        from src.config.constants import ROLE_CONSUMER

        kw = keyword.strip().lower()
        if not kw:
            raise ParamError("参数错误：keyword 不能为空")

        # 生成 2-gram 分词（纯 Python，不依赖 jieba；中文相邻两字组合）
        grams = [kw[i:i + 2] for i in range(len(kw) - 1) if len(kw[i:i + 2]) == 2]

        scored: list[tuple[int, dict]] = []
        for p in load_products():
            name = p.get("name", "").lower()
            category = p.get("category", "").lower()
            brand = (p.get("params") or {}).get("brand", "").lower()

            score = 0
            # 完整关键词命中（最高优先级）
            if kw in name:
                score += 10
            if kw in category:
                score += 5
            if kw in brand:
                score += 5
            # 2-gram 分词命中：任一 gram 在名称/类目/品牌中
            for g in grams:
                if g in name:
                    score += 3
                if g in category:
                    score += 1
                if g in brand:
                    score += 1

            if score > 0:
                scored.append((score, p))

        scored.sort(key=lambda x: x[0], reverse=True)
        top = [p for _, p in scored[:top_k]]

        # 按角色裁剪字段（与 get_product 一致）
        if user_role == ROLE_CONSUMER:
            items = [{k: p.get(k) for k in _CONSUMER_PUBLIC_FIELDS} for p in top]
        else:
            items = [dict(p) for p in top]

        if not items:
            return {"total": 0, "items": [], "message": "未找到相关商品"}
        return {"total": len(items), "items": items, "message": "ok"}

    def _get_coupon(self, coupon_id: str, user_role: str) -> dict:
        coupon = next((c for c in load_coupons() if c["coupon_id"] == coupon_id), None)
        if coupon is None:
            raise NotFoundError(f"券批次不存在：{coupon_id}")

        # 券状态查询：coupon_rules（客服/运营/新人/管理员；消费者不在此列）
        if not check_access(user_role, RESOURCE_COUPON_RULES):
            raise PermissionDenied(f"无权访问券信息（角色 {user_role}）")
        return {
            "coupon_id": coupon["coupon_id"],
            "coupon_name": coupon.get("coupon_name", ""),
            "type": coupon.get("type", ""),
            "threshold": coupon.get("threshold"),
            "discount": coupon.get("discount"),
            "status": coupon.get("status", ""),
            "stackable": coupon.get("stackable", False),
            "scope": coupon.get("scope", ""),
            "valid_from": coupon.get("valid_from", ""),
            "valid_to": coupon.get("valid_to", ""),
        }

    def _get_coupon_stats(self, coupon_id: str, user_role: str) -> dict:
        coupon = next((c for c in load_coupons() if c["coupon_id"] == coupon_id), None)
        if coupon is None:
            raise NotFoundError(f"券批次不存在：{coupon_id}")

        # 核销统计：redemption_stats（运营/管理员）
        if not check_access(user_role, RESOURCE_REDEMPTION_STATS):
            raise PermissionDenied(f"无权访问核销统计（角色 {user_role}）")
        claimed = coupon.get("claimed", 0)
        used = coupon.get("used", 0)
        stock = coupon.get("stock", 0)
        return {
            "coupon_id": coupon["coupon_id"],
            "coupon_name": coupon.get("coupon_name", ""),
            "claimed": claimed,
            "used": used,
            "stock_left": max(stock - claimed, 0),
            "redeem_rate": round(used / claimed * 100, 2) if claimed else 0.0,
        }
