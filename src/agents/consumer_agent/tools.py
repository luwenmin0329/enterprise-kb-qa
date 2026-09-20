"""消费者端可用工具封装（M3-8）：商品工具 / 订单工具。

经 M3-13 统一入口 call_tool 调用（B 侧），统一返回 {code, message, data}。
- 订单工具必须传 consumer_id：B 侧用 A 的 verify_order_ownership 校验归属（fail-closed）
- 商品工具对消费者只返回公开字段（B 的 ProductTool 已处理）
- 测试注入：验证脚本可 monkeypatch 本模块的 call_tool 为假 stub
"""
from src.mcp_tools.registry import call_tool


async def query_product(
    product_id: str,
    *,
    user_role: str,
    user_id: int | None = None,
    endpoint: str = "consumer",
) -> dict:
    """商品信息查询（售前）：action=get_product，按商品编号精确查。"""
    return await call_tool(
        "product",
        user_role=user_role,
        user_id=user_id,
        endpoint=endpoint,
        action="get_product",
        product_id=product_id,
    )


async def query_product_by_keyword(keyword: str, user_role: str) -> dict:
    """按关键词搜商品（B 的 search_product，2026-09-20 上线）。

    返回 {code, message, data:{total, items, message}}；items 为公开商品摘要
    （字段与 get_product 一致，消费者不含 stock），top_k=3。
    """
    return await call_tool(
        "product", user_role=user_role, action="search_product", keyword=keyword, top_k=3,
    )


async def query_order_logistics(
    order_id: str,
    *,
    consumer_id: str,
    user_role: str,
    user_id: int | None = None,
    endpoint: str = "consumer",
) -> dict:
    """订单物流查询（物流）：action=get_logistics。

    consumer_id 必传：B 侧校验订单归属（消费者只能查自己的订单，非本人 → 1003）。
    """
    return await call_tool(
        "order",
        user_role=user_role,
        user_id=user_id,
        endpoint=endpoint,
        action="get_logistics",
        order_id=order_id,
        consumer_id=consumer_id,
    )
