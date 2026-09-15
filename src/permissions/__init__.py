"""权限模块（M2-12）：RBAC 二次校验 + 消费者数据归属校验。

给 B 的入口约定：B 的 MCP 工具基类（M2-7）在本模块上做二次校验，
导入方式：from src.permissions import check_access / verify_order_ownership
接口契约详见本目录 README.md。
"""
from src.permissions.consumer_auth import verify_consumer_id, verify_order_ownership
from src.permissions.rbac import RESOURCE_ROLE_MAP, RoleEnum, check_access

__all__ = [
    "RoleEnum",
    "RESOURCE_ROLE_MAP",
    "check_access",
    "verify_consumer_id",
    "verify_order_ownership",
]
