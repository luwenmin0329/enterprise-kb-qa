# -*- coding: utf-8 -*-
"""临时 Demo 数据（内存版）——支撑 API 独立运行与验证

重要说明：
- 本模块是成员 C 在 A/B 模块交付前，为让 API 可独立启动、前端可联调而提供的【临时内存数据】。
- B 交付 `scripts/generate_mock_data.py` + `src/db` 后，本模块整体废弃，切换为数据库读取。
- A 交付 `src/permissions/rbac.py` 后，RBAC 矩阵改从 A 的模块读取。
- 全部为模拟数据，不含真实企业隐私（SDD 2.3 约束 5）。
"""
from __future__ import annotations

from typing import Any, Dict, List

# 角色（SDD 3.5.1 角色枚举）
ROLES: List[Dict[str, Any]] = [
    {"role_id": 1, "role_name": "消费者", "endpoint": "consumer",
     "allowed_resources": ["public_rules"], "description": "消费者端公开规则、自己的订单"},
    {"role_id": 2, "role_name": "客服", "endpoint": "employee",
     "allowed_resources": ["after_sales_sop", "coupon_rules", "ticket_public"],
     "description": "售后SOP、公开工单、券使用规则"},
    {"role_id": 3, "role_name": "运营", "endpoint": "employee",
     "allowed_resources": ["platform_rules", "coupon_rules", "coupon_config", "product_data", "redemption_stats"],
     "description": "活动规则、类目文档、商品资料、券配置、核销统计"},
    {"role_id": 4, "role_name": "新人", "endpoint": "employee",
     "allowed_resources": ["after_sales_sop", "platform_rules", "coupon_rules", "training_manual"],
     "description": "培训手册、业务流程、系统操作、券基础知识"},
    {"role_id": 5, "role_name": "管理员", "endpoint": "employee",
     "allowed_resources": ["after_sales_sop", "platform_rules", "coupon_rules", "coupon_config",
                           "ticket_public", "ticket_sensitive", "operation_review",
                           "training_manual", "product_data", "redemption_stats"],
     "description": "全部资源"},
]

# 角色-资源映射矩阵（SDD 3.5.2 表格）
RESOURCE_MATRIX: Dict[str, Dict[str, bool]] = {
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


def can_access(resource: str, user_role: str) -> bool:
    """按 SDD 3.5.2 矩阵判断角色是否有资源访问权（临时实现，A 交付 rbac.py 后替换）"""
    if resource not in RESOURCE_MATRIX:
        # 未知资源一律拒绝（先判资源存在性，再判管理员特权）
        return False
    if user_role == "管理员":
        return True
    return bool(RESOURCE_MATRIX[resource].get(user_role, False))


def _hash_all(users: List[Dict[str, Any]]) -> None:
    from .security import hash_password
    for u in users:
        u["password_hash"] = hash_password(u.pop("password"))


# 用户（SDD 4.1.1 / SDD-SUPPLEMENT 5.1：10 条，覆盖 5 类角色；统一演示密码 123456）
_USERS_DEF: List[Dict[str, Any]] = [
    {"user_id": 1, "username": "consumer_001", "password": "123456", "role_id": 1, "role_name": "消费者", "endpoint": "consumer", "consumer_id": "cons_001"},
    {"user_id": 2, "username": "consumer_002", "password": "123456", "role_id": 1, "role_name": "消费者", "endpoint": "consumer", "consumer_id": "cons_002"},
    {"user_id": 3, "username": "consumer_003", "password": "123456", "role_id": 1, "role_name": "消费者", "endpoint": "consumer", "consumer_id": "cons_003"},
    {"user_id": 4, "username": "consumer_004", "password": "123456", "role_id": 1, "role_name": "消费者", "endpoint": "consumer", "consumer_id": "cons_004"},
    {"user_id": 5, "username": "consumer_005", "password": "123456", "role_id": 1, "role_name": "消费者", "endpoint": "consumer", "consumer_id": "cons_005"},
    {"user_id": 6, "username": "kefu_001", "password": "123456", "role_id": 2, "role_name": "客服", "endpoint": "employee"},
    {"user_id": 7, "username": "yunying_001", "password": "123456", "role_id": 3, "role_name": "运营", "endpoint": "employee"},
    {"user_id": 8, "username": "xinren_001", "password": "123456", "role_id": 4, "role_name": "新人", "endpoint": "employee"},
    {"user_id": 9, "username": "admin_001", "password": "123456", "role_id": 5, "role_name": "管理员", "endpoint": "employee"},
    {"user_id": 10, "username": "kefu_002", "password": "123456", "role_id": 2, "role_name": "客服", "endpoint": "employee"},
    {"user_id": 11, "username": "admin_002", "password": "123456", "role_id": 5, "role_name": "管理员", "endpoint": "employee"},
]
_hash_all(_USERS_DEF)
USERS: List[Dict[str, Any]] = _USERS_DEF

# 知识库文档元数据（SDD 4.1.3；Demo 少量样例，正式数据由 B 的模拟脚本生成）
DOCS: List[Dict[str, Any]] = [
    {"doc_id": "doc_001", "title": "商品破损赔付处理SOP", "source": "confluence://after_sales_sop", "version": "v3.2",
     "allowed_roles": ["客服", "新人", "管理员"], "endpoint": "employee", "is_active": True,
     "created_at": "2026-01-10", "updated_at": "2026-06-01"},
    {"doc_id": "doc_002", "title": "优惠券叠加使用规则", "source": "confluence://coupon_rules", "version": "v2.1",
     "allowed_roles": ["客服", "运营", "新人", "管理员"], "endpoint": "employee", "is_active": True,
     "created_at": "2026-02-05", "updated_at": "2026-07-12"},
    {"doc_id": "doc_003", "title": "平台活动报名规则", "source": "confluence://platform_rules", "version": "v1.4",
     "allowed_roles": ["运营", "新人", "管理员"], "endpoint": "employee", "is_active": True,
     "created_at": "2026-03-01", "updated_at": "2026-08-20"},
    {"doc_id": "doc_004", "title": "新人培训手册·售后基础", "source": "confluence://training_manual", "version": "v1.0",
     "allowed_roles": ["新人", "管理员"], "endpoint": "employee", "is_active": True,
     "created_at": "2026-01-20", "updated_at": "2026-01-20"},
    {"doc_id": "doc_005", "title": "商品尺码指南", "source": "confluence://public", "version": "v1.2",
     "allowed_roles": ["消费者"], "endpoint": "consumer", "is_active": True,
     "created_at": "2026-01-05", "updated_at": "2026-05-10"},
    {"doc_id": "doc_006", "title": "退换货政策（消费者版）", "source": "confluence://public", "version": "v3.0",
     "allowed_roles": ["消费者"], "endpoint": "consumer", "is_active": True,
     "created_at": "2026-01-08", "updated_at": "2026-04-18"},
    {"doc_id": "doc_007", "title": "价保规则说明", "source": "confluence://public", "version": "v1.1",
     "allowed_roles": ["消费者"], "endpoint": "consumer", "is_active": True,
     "created_at": "2026-02-11", "updated_at": "2026-05-22"},
    {"doc_id": "doc_008", "title": "2026Q2运营复盘", "source": "confluence://operation_review", "version": "v1.0",
     "allowed_roles": ["管理员"], "endpoint": "employee", "is_active": True,
     "created_at": "2026-07-01", "updated_at": "2026-07-01"},
    {"doc_id": "doc_009", "title": "敏感工单处理案例库", "source": "confluence://ticket_sensitive", "version": "v0.9",
     "allowed_roles": ["管理员"], "endpoint": "employee", "is_active": True,
     "created_at": "2026-03-15", "updated_at": "2026-08-02"},
]

# 工单（SDD 4.1.4 / SDD-SUPPLEMENT 5.2：Demo 样例）
TICKETS: List[Dict[str, Any]] = [
    {"ticket_id": "ticket_1001", "dispute_type": "商品破损", "description": "客户收到T恤破损，申请赔付",
     "solution": "核对订单后全额赔付并补发", "result": "已解决", "allowed_roles": ["客服", "管理员"], "created_at": "2026-08-01"},
    {"ticket_id": "ticket_1002", "dispute_type": "优惠券叠加", "description": "满减券与折扣券叠加不生效",
     "solution": "检查券叠加配置，按叠加规则重算", "result": "已解决", "allowed_roles": ["客服", "管理员"], "created_at": "2026-08-05"},
    {"ticket_id": "ticket_1003", "dispute_type": "管理层客诉", "description": "涉及敏感渠道退款，仅管理员可见",
     "solution": "由运营总监审批处理", "result": "处理中", "allowed_roles": ["管理员"], "created_at": "2026-08-10"},
]

# 商品/优惠券（SDD 4.3.1 / 4.3.2：Demo 样例）
PRODUCTS: List[Dict[str, Any]] = [
    {"product_id": "prod_001", "category": "男装", "spec": "T恤·M码", "stock": 200,
     "params": {"size": "M", "color": "白色", "material": "纯棉"}},
    {"product_id": "prod_002", "category": "女装", "spec": "连衣裙·S码", "stock": 80,
     "params": {"size": "S", "color": "藏青", "material": "雪纺"}},
    {"product_id": "prod_003", "category": "男装", "spec": "T恤·L码", "stock": 150,
     "params": {"size": "L", "color": "黑色", "material": "纯棉"}},
]
COUPONS: List[Dict[str, Any]] = [
    {"coupon_id": "coupon_001", "template_id": "tpl_001", "type": "满减", "stock": 5000, "claimed": 3200, "used": 2100, "status": "进行中"},
    {"coupon_id": "coupon_002", "template_id": "tpl_002", "type": "折扣", "stock": 3000, "claimed": 1500, "used": 900, "status": "进行中"},
]

# 订单（SDD 4.3.3 / SDD-SUPPLEMENT 5.2：Demo 样例，消费者只能查自己的）
ORDERS: List[Dict[str, Any]] = [
    {"order_id": "order_001", "consumer_id": "cons_001", "product_id": "prod_001", "amount": 129.00,
     "logistics_status": "已发货", "refund_status": "无"},
    {"order_id": "order_002", "consumer_id": "cons_001", "product_id": "prod_002", "amount": 259.00,
     "logistics_status": "已签收", "refund_status": "无"},
    {"order_id": "order_003", "consumer_id": "cons_002", "product_id": "prod_003", "amount": 129.00,
     "logistics_status": "待发货", "refund_status": "无"},
]

# 对话历史（SDD 4.1.5；为统计面板预置少量样例）
CHAT_LOGS: List[Dict[str, Any]] = [
    {"chat_id": 1, "user_id": "cons_001", "user_role": "消费者", "endpoint": "consumer", "session_id": "sess_demo",
     "query": "这件T恤有L码吗", "answer": "您好，T恤有L码，库存充足，黑色白色都有～",
     "confidence": 0.88, "reference_list": [], "tools_called": ["get_product"], "created_at": "2026-09-15 09:00:01"},
    {"chat_id": 2, "user_id": "cons_001", "user_role": "消费者", "endpoint": "consumer", "session_id": "sess_demo",
     "query": "我的订单什么时候到", "answer": "您的订单已发货，预计明天下午送达。",
     "confidence": 0.85, "reference_list": [], "tools_called": ["get_logistics"], "created_at": "2026-09-15 09:05:12"},
    {"chat_id": 3, "user_id": "cons_002", "user_role": "消费者", "endpoint": "consumer", "session_id": "sess_demo2",
     "query": "优惠券用不了怎么办", "answer": "正在为您转接人工客服，请稍候～",
     "confidence": 0.32, "reference_list": [], "tools_called": [], "created_at": "2026-09-15 09:10:33"},
    {"chat_id": 4, "user_id": "kefu_001", "user_role": "客服", "endpoint": "employee", "session_id": "sess_e1",
     "query": "客户收到商品破损怎么处理", "answer": "根据《商品破损赔付处理SOP v3.2》，核对订单后全额赔付并补发。",
     "confidence": 0.82, "reference_list": [{"doc_id": "doc_001", "source": "confluence://after_sales_sop", "version": "v3.2"},
                                            {"ticket_id": "ticket_1001", "solution": "全额赔付并补发"}],
     "tools_called": ["search_document", "search_ticket", "get_product"], "created_at": "2026-09-15 09:20:05"},
    {"chat_id": 5, "user_id": "yunying_001", "user_role": "运营", "endpoint": "employee", "session_id": "sess_e2",
     "query": "平台活动怎么报名", "answer": "根据《平台活动报名规则 v1.4》，报名需在后台提交活动物料并审核。",
     "confidence": 0.91, "reference_list": [{"doc_id": "doc_003", "source": "confluence://platform_rules", "version": "v1.4"}],
     "tools_called": ["search_document"], "created_at": "2026-09-15 09:30:44"},
    {"chat_id": 6, "user_id": "xinren_001", "user_role": "新人", "endpoint": "employee", "session_id": "sess_e3",
     "query": "新人怎么学售后流程", "answer": "可以查看《新人培训手册·售后基础 v1.0》，从退款流程开始学习。",
     "confidence": 0.76, "reference_list": [{"doc_id": "doc_004", "source": "confluence://training_manual", "version": "v1.0"}],
     "tools_called": ["search_document"], "created_at": "2026-09-15 09:40:18"},
]

# 反馈（SDD 3.7.1；预置样例）
FEEDBACKS: List[Dict[str, Any]] = [
    {"feedback_id": 1, "chat_id": 3, "user_id": "cons_002", "feedback_type": "错误", "reason": "转人工后无人响应", "created_at": "2026-09-15 10:00:00"},
    {"feedback_id": 2, "chat_id": 5, "user_id": "yunying_001", "feedback_type": "正确", "reason": "", "created_at": "2026-09-15 10:05:00"},
]

# 越权尝试日志（SDD 8.4；预置样例）
UNAUTHORIZED_LOGS: List[Dict[str, Any]] = [
    {"user_id": "xinren_001", "user_role": "新人", "chunk_id": "doc_008_chunk_0", "allowed_roles": ["管理员"],
     "resource": "operation_review", "timestamp": "2026-09-15 11:00:00"},
    {"user_id": "kefu_001", "user_role": "客服", "chunk_id": "doc_009_chunk_0", "allowed_roles": ["管理员"],
     "resource": "ticket_sensitive", "timestamp": "2026-09-15 11:10:00"},
]

# 文档正文内容（demo_engine 引用与知识库上传使用；正式实现由 B 的数据脚本 + A 的分块入库）
DOC_CONTENTS: Dict[str, str] = {
    "doc_001": "商品破损赔付处理SOP v3.2\n1. 核对订单与物流签收记录；\n2. 属运输破损的全额赔付并补发；\n3. 赔付需客服主管复核。",
    "doc_002": "优惠券叠加使用规则 v2.1\n满减券与折扣券可叠加，叠加上限以券模板配置为准，单笔订单最多叠加 3 张。",
    "doc_003": "平台活动报名规则 v1.4\n活动报名需在商家后台提交活动物料，审核通过后按档期上线，逾期不受理。",
    "doc_004": "新人培训手册·售后基础 v1.0\n1. 先学退款流程；2. 再学赔付标准；3. 遇到纠纷先查工单案例。",
    "doc_005": "商品尺码指南 v1.2\nT恤 M 码适合 165-170cm，L 码适合 170-175cm，连衣裙 S 码适合 155-160cm。",
    "doc_006": "退换货政策（消费者版）v3.0\n支持 7 天无理由退换货，商品需保持完好，运费按政策承担。",
    "doc_007": "价保规则说明 v1.1\n支持 15 天价保，商品降价可凭订单申请差价退还。",
    "doc_008": "2026Q2运营复盘 v1.0\n仅管理员可见：Q2 大促转化率提升 12%，退款率下降 2%。",
    "doc_009": "敏感工单处理案例库 v0.9\n仅管理员可见：涉及管理层渠道的特殊退款案例。",
}

# 管理操作日志（权限变更等，SDD 3.5.4 步骤4 审计追溯）
ADMIN_LOGS: List[Dict[str, Any]] = [
    {"user_id": "admin_001", "action": "role_update", "detail": "初始化角色权限", "timestamp": "2026-09-15 12:00:00"},
]

# 内存自增序列
_seq = {"chat_id": 100, "feedback_id": 100, "doc_seq": 10, "ticket_seq": 1100}


def next_id(key: str) -> int:
    _seq[key] += 1
    return _seq[key]
