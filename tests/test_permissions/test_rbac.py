# -*- coding: utf-8 -*-
"""RBAC 权限测试（SDD 12.2 越权测试·矩阵部分；矩阵来源 SDD 3.5.2）

说明：Demo 阶段权限矩阵由 src/api/demo_data 提供（临时实现）。
TODO(联调)：A 交付 src/permissions/rbac.py 后，本测试改测 A 的模块（保持断言不变）。
"""
from src.api.demo_data import ROLES, RESOURCE_MATRIX, can_access

# SDD 3.5.2 角色-资源映射表（期望值）
EXPECTED = {
    "after_sales_sop":  {"客服": True, "运营": False, "新人": True, "管理员": True},
    "platform_rules":   {"客服": False, "运营": True, "新人": True, "管理员": True},
    "coupon_rules":     {"客服": True, "运营": True, "新人": True, "管理员": True},
    "coupon_config":    {"客服": False, "运营": True, "新人": False, "管理员": True},
    "ticket_public":    {"客服": True, "运营": False, "新人": False, "管理员": True},
    "ticket_sensitive": {"客服": False, "运营": False, "新人": False, "管理员": True},
    "operation_review": {"客服": False, "运营": False, "新人": False, "管理员": True},
    "training_manual":  {"客服": False, "运营": False, "新人": True, "管理员": True},
    "product_data":     {"客服": False, "运营": True, "新人": False, "管理员": True},
    "redemption_stats": {"客服": False, "运营": True, "新人": False, "管理员": True},
}


def test_matrix_matches_sdd():
    """矩阵逐项与 SDD 3.5.2 一致"""
    assert RESOURCE_MATRIX == EXPECTED


def test_role_enum_matches_sdd():
    """5 类角色与 SDD 3.5.1 一致"""
    names = [r["role_name"] for r in ROLES]
    assert names == ["消费者", "客服", "运营", "新人", "管理员"]


def test_admin_can_access_all():
    """管理员可访问全部 10 类资源（SDD 3.5.1）"""
    for res in EXPECTED:
        assert can_access(res, "管理员"), res


def test_ticket_sensitive_only_admin():
    """敏感工单仅管理员（SDD 12.2：普通客服查管理层敏感工单 → 无权限）"""
    assert can_access("ticket_sensitive", "客服") is False
    assert can_access("ticket_sensitive", "运营") is False
    assert can_access("ticket_sensitive", "新人") is False
    assert can_access("ticket_sensitive", "管理员") is True


def test_operation_review_only_admin():
    """运营复盘仅管理员（SDD 12.2：新人查运营复盘资料 → 无权限）"""
    assert can_access("operation_review", "新人") is False
    assert can_access("operation_review", "运营") is False
    assert can_access("operation_review", "管理员") is True


def test_product_data_operations_only():
    """商品资料仅运营/管理员（SDD 3.5.2）"""
    assert can_access("product_data", "客服") is False
    assert can_access("product_data", "运营") is True
    assert can_access("product_data", "新人") is False


def test_unknown_resource_denied():
    """未知资源一律拒绝"""
    assert can_access("not_a_resource", "管理员") is False
