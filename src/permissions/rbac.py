"""
RBAC 角色-资源映射（M2-12）

职责：角色枚举 + 角色-资源映射表 + fail-closed 访问校验。
B 的 MCP 工具基类（M2-7）在工具执行前 import 本模块做二次校验（接口契约见本目录 README.md）。

对应文档：SDD 3.5.1 角色枚举 / SDD 3.5.2 角色-资源映射
（+ 已确认新增 consumer_public，见 claude-read.md 问题 13）

设计约定：
- 角色简称与资源标识统一从 src/config/constants.py 引入，本文件不重复定义字面量
- check_access 对非法角色 / 非法资源一律返回 False（fail-closed，宁可拒绝不可误放）
- 消费者在资源映射里只对 consumer_public 有权限
"""
from enum import Enum

from src.config.constants import (
    RESOURCE_AFTER_SALES_SOP,
    RESOURCE_CONSUMER_PUBLIC,
    RESOURCE_COUPON_CONFIG,
    RESOURCE_COUPON_RULES,
    RESOURCE_OPERATION_REVIEW,
    RESOURCE_PLATFORM_RULES,
    RESOURCE_PRODUCT_DATA,
    RESOURCE_REDEMPTION_STATS,
    RESOURCE_TICKET_PUBLIC,
    RESOURCE_TICKET_SENSITIVE,
    RESOURCE_TRAINING_MANUAL,
    ROLE_ADMIN,
    ROLE_CONSUMER,
    ROLE_LIST,
    ROLE_OPERATION,
    ROLE_SERVICE,
    ROLE_TRAINEE,
)


class RoleEnum(str, Enum):
    """5 类角色枚举（SDD 3.5.1）。

    值为 constants.py 的角色简称（str 枚举），因此枚举成员与字符串完全等价：
        RoleEnum.ADMIN == ROLE_ADMIN  → True
        check_access(RoleEnum.ADMIN, ...) 与 check_access("管理员", ...) 行为一致
    """

    CONSUMER = ROLE_CONSUMER    # 消费者
    SERVICE = ROLE_SERVICE      # 客服（SDD 全称：普通客服）
    OPERATION = ROLE_OPERATION  # 运营（SDD 全称：运营人员）
    TRAINEE = ROLE_TRAINEE      # 新人（SDD 全称：新入职员工）
    ADMIN = ROLE_ADMIN          # 管理员


# ── 角色-资源映射表（SDD 3.5.2 十项 + 已确认新增 consumer_public）──
# 键：资源标识（constants.py 的 RESOURCE_*）；值：允许访问该资源的角色集合
# frozenset 防止运行时误改；未列出的角色对该资源默认无权限
RESOURCE_ROLE_MAP: dict[str, frozenset[str]] = {
    RESOURCE_AFTER_SALES_SOP: frozenset({ROLE_SERVICE, ROLE_TRAINEE, ROLE_ADMIN}),             # 售后SOP
    RESOURCE_PLATFORM_RULES: frozenset({ROLE_OPERATION, ROLE_TRAINEE, ROLE_ADMIN}),            # 平台规则
    RESOURCE_COUPON_RULES: frozenset({ROLE_SERVICE, ROLE_OPERATION, ROLE_TRAINEE, ROLE_ADMIN}),  # 券使用规则
    RESOURCE_COUPON_CONFIG: frozenset({ROLE_OPERATION, ROLE_ADMIN}),                           # 券模板配置
    RESOURCE_TICKET_PUBLIC: frozenset({ROLE_SERVICE, ROLE_ADMIN}),                             # 公开工单
    RESOURCE_TICKET_SENSITIVE: frozenset({ROLE_ADMIN}),                                        # 敏感工单（仅管理员）
    RESOURCE_OPERATION_REVIEW: frozenset({ROLE_ADMIN}),                                        # 运营复盘（仅管理员）
    RESOURCE_TRAINING_MANUAL: frozenset({ROLE_TRAINEE, ROLE_ADMIN}),                           # 培训手册
    RESOURCE_PRODUCT_DATA: frozenset({ROLE_OPERATION, ROLE_ADMIN}),                            # 商品资料
    RESOURCE_REDEMPTION_STATS: frozenset({ROLE_OPERATION, ROLE_ADMIN}),                        # 核销统计
    RESOURCE_CONSUMER_PUBLIC: frozenset({ROLE_CONSUMER, ROLE_ADMIN}),                          # 消费者公开规则
}


def check_access(user_role: str, resource_id: str) -> bool:
    """角色-资源访问校验（fail-closed）。

    参数：
        user_role：角色简称（constants.py 的 ROLE_*，RoleEnum 成员亦可）
        resource_id：资源标识（constants.py 的 RESOURCE_*）

    返回：
        True  该角色可访问该资源
        False 无权限 / 非法角色 / 非法资源（一律拒绝，安全优先）

    用法（B 的 M2-7 工具基类二次校验）：
        if not check_access(user_role, RESOURCE_TICKET_SENSITIVE):
            # 越权：记越权日志，API 层统一返回 1003（CODE_PERMISSION_DENIED）
            ...
    """
    if user_role not in ROLE_LIST:      # 非法角色 → 拒绝
        return False
    allowed_roles = RESOURCE_ROLE_MAP.get(resource_id)
    if allowed_roles is None:           # 非法资源 → 拒绝
        return False
    return user_role in allowed_roles
