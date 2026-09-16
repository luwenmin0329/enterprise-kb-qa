# -*- coding: utf-8 -*-
"""消费者身份识别测试（SDD 12.2：消费者查他人订单 → 身份校验失败）

说明：Demo 阶段归属校验在数据层（demo_engine.consumer_can_access_order）。
TODO(联调)：真实校验在 B 的 order_tool（SDD 6.4 校验 consumer_id）+ A 的 consumer_auth。
"""
from src.api.demo_engine import consumer_can_access_order
from src.api.demo_data import ORDERS


def test_consumer_can_see_own_orders():
    """cons_001 只能查自己的订单 order_001/order_002（SDD 6.4）"""
    assert consumer_can_access_order("cons_001", "order_001") is True
    assert consumer_can_access_order("cons_001", "order_002") is True


def test_consumer_cannot_see_others_orders():
    """cons_001 查 cons_002 的订单 → 拒绝（SDD 12.2：消费者查他人订单）"""
    assert consumer_can_access_order("cons_001", "order_003") is False


def test_unknown_order_rejected():
    """不存在的订单 → 拒绝"""
    assert consumer_can_access_order("cons_001", "order_999") is False


def test_order_data_ownership_invariant():
    """数据不变量：每条订单的 consumer_id 均存在于订单归属体系（Demo 数据自洽）"""
    consumer_ids = {o["consumer_id"] for o in ORDERS}
    assert consumer_ids == {"cons_001", "cons_002"}
