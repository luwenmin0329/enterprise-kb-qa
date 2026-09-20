# -*- coding: utf-8 -*-
"""
订单工具（M2-11）

资源/归属：订单按 consumer_id 归属；管理员全量；消费者仅本人订单
对应文档：SDD 6.3（运营规则 Agent）/ 14.3 演示案例5（消费者查物流）/ 3.5.3（消费者身份）

设计要点：
- 归属校验用 A 的 verify_order_ownership(consumer_id, order_consumer_id)（fail-closed）；
- 消费者：consumer_id 必填（缺 → 1001），仅本人订单可见（非本人 → 1003）；
- 管理员：任意订单；客服/运营/新人等员工角色无订单资源 → 1003；
- 全部只读（SDD 8.3），只返回订单/物流/退款状态，无写能力。

actions：
    get_order(order_id, consumer_id=None)        订单详情（含物流轨迹）
    get_logistics(order_id, consumer_id=None)    物流状态
    get_refund_status(order_id, consumer_id=None) 退款状态
"""
from src.config.constants import ROLE_ADMIN, ROLE_CONSUMER
from src.mcp_tools._data import load_orders
from src.mcp_tools.base_tool import BaseTool, NotFoundError, ParamError, PermissionDenied
from src.permissions import verify_order_ownership


class OrderTool(BaseTool):
    """订单查询工具。"""

    tool_name = "order"
    description = "查询订单详情 / 物流 / 退款状态（消费者仅本人订单，管理员全量）"
    input_schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["get_order", "get_logistics", "get_refund_status"]},
            "order_id": {"type": "string", "max_length": 50},
            "consumer_id": {"type": "string", "max_length": 50},
        },
        "required": ["action"],
    }
    requires_role = True
    resource_id = None  # 归属级权限在 _run 内校验

    async def _run(self, action: str, user_role: str = "", order_id: str | None = None,
                   consumer_id: str | None = None, **kwargs) -> dict:
        if not order_id:
            raise ParamError("参数错误：缺少必填参数 order_id")
        order = next((o for o in load_orders() if o["order_id"] == order_id), None)
        # 2026-09-20 直连 C 侧商城真实订单：B 模拟数据没有时，查 ShopOrder 表
        # （商城下单落库表，src/db/models.py）。归属在 _load_shop_order 内按角色校验。
        from_shop = False
        if order is None:
            order = self._load_shop_order(order_id, user_role, consumer_id)
            if order is None:
                raise NotFoundError(f"订单不存在：{order_id}")
            from_shop = True
        if not from_shop:
            self._check_ownership(order, user_role, consumer_id)

        if action == "get_order":
            return {"order_id": order["order_id"], **order}
        if action == "get_logistics":
            return {
                "order_id": order["order_id"],
                "logistics_status": order.get("logistics_status", ""),
                "logistics_company": order.get("logistics_company", ""),
                "tracking_no": order.get("tracking_no", ""),
                "logistics_trace": order.get("logistics_trace", []),
            }
        if action == "get_refund_status":
            return {"order_id": order["order_id"], "refund_status": order.get("refund_status", "")}
        raise ParamError(f"参数错误：不支持的 action {action}")

    # ── C 侧商城真实订单（ShopOrder 表）直连 ──

    def _load_shop_order(self, order_id: str, user_role: str,
                         consumer_id: str | None) -> dict | None:
        """B 模拟订单数据未命中时，查 C 侧商城真实订单表 ShopOrder。

        归属规则与 B 一致：管理员全量；消费者仅本人（按 consumer_id→user_id 过滤）；
        员工角色无订单资源。命中返回与 B 工具同构的 dict；未命中/无权限返回 None。
        """
        from src.api import demo_data as dd
        from src.db.models import ShopOrder, ShopOrderItem
        from src.db.session import get_db

        # 消费者必须本人
        if user_role == ROLE_CONSUMER:
            if not consumer_id:
                raise ParamError("参数错误：缺少必填参数 consumer_id")
            user = next((u for u in dd.USERS if u.get("consumer_id") == consumer_id), None)
            if user is None:
                return None
            uid_filter = ShopOrder.user_id == user["user_id"]
        elif user_role == ROLE_ADMIN:
            uid_filter = None  # 管理员全量
        else:
            raise PermissionDenied(f"无权访问订单（角色 {user_role}）")

        try:
            with get_db() as session:
                q = session.query(ShopOrder).filter(ShopOrder.order_id == order_id)
                if uid_filter is not None:
                    q = q.filter(uid_filter)
                o = q.first()
                if o is None:
                    return None
                items = (
                    session.query(ShopOrderItem)
                    .filter(ShopOrderItem.order_id == order_id).all()
                )
            names = "、".join((i.name or i.goods_id) for i in items[:2]) or "商品"
            if len(items) > 2:
                names += " 等"
            status_map = {
                "pending": "待支付",
                "paid": "已支付 · 待发货",
                "cancelled": "已取消",
            }
            return {
                "order_id": o.order_id,
                "product_name": names,
                "consumer_id": consumer_id or "",
                "logistics_status": status_map.get(o.status, o.status or ""),
                "logistics_company": "平台配送",
                "tracking_no": "",
                "logistics_trace": [],
                "refund_status": "无退款",
            }
        except Exception:  # noqa: BLE001 —— 只读兜底，异常按未命中处理
            return None

    # ── 归属校验 ──

    def _check_ownership(self, order: dict, user_role: str, consumer_id: str | None) -> None:
        if user_role == ROLE_ADMIN:
            return
        if user_role == ROLE_CONSUMER:
            if not consumer_id:
                raise ParamError("参数错误：缺少必填参数 consumer_id")
            if not verify_order_ownership(consumer_id, order.get("consumer_id", "")):
                raise PermissionDenied(f"无权访问订单 {order['order_id']}（非本人订单）")
            return
        # 员工角色（客服/运营/新人）无订单资源
        raise PermissionDenied(f"无权访问订单（角色 {user_role}）")
