"""
消费者身份校验（M2-12）

职责：消费者身份与数据归属校验，保证消费者只能访问自己的数据（SDD 3.5.3 数据隔离）。
Demo 阶段只做纯逻辑校验（不查库）：数据库取数由 B 的 MCP 工具完成，
本模块供 B 的订单工具（M2-11）等在取数前后做二次校验（接口契约见本目录 README.md）。

对应文档：SDD 3.5.3 消费者数据隔离；错误码 SDD 5.3（越权 → 1003）
"""


def verify_consumer_id(consumer_id: str) -> bool:
    """消费者 ID 格式校验（fail-closed）。

    Demo 规则（从宽）：必须为非空字符串。
    具体格式（长度 / 字符集）待 B 的 M2-3 模拟数据格式确认后收紧，
    见本目录 README.md「待对齐」。
    """
    return isinstance(consumer_id, str) and consumer_id.strip() != ""


def verify_order_ownership(consumer_id: str, order_consumer_id: str) -> bool:
    """订单归属校验：订单上的 consumer_id 必须与请求者 consumer_id 一致。

    给 B 的订单工具（M2-11）做二次校验：查询某订单前，用登录态里的
    consumer_id 与该订单记录上的 consumer_id 调用本函数。

    返回 False 即越权（API 层统一返回 1003 CODE_PERMISSION_DENIED）；
    任一 ID 非法（含空串 / 非字符串）同样返回 False（fail-closed）。
    """
    if not verify_consumer_id(consumer_id) or not verify_consumer_id(order_consumer_id):
        return False
    return consumer_id == order_consumer_id
