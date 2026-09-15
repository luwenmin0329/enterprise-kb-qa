"""数据库模块（B 负责，M2-1/M2-2）。

对外导出（其他模块统一从这里 import）：
- Base / 6 个模型类：src/db/models.py
- get_db / get_engine / init_models：src/db/session.py
"""
from src.db.models import (
    Base,
    ChatHistory,
    KnowledgeMeta,
    SysRole,
    SysUser,
    UserFeedback,
    WorkOrderMeta,
)
from src.db.session import get_db, get_database_url, get_engine, get_session_factory, init_models

__all__ = [
    "Base",
    "SysUser",
    "SysRole",
    "KnowledgeMeta",
    "WorkOrderMeta",
    "ChatHistory",
    "UserFeedback",
    "get_db",
    "get_engine",
    "get_database_url",
    "get_session_factory",
    "init_models",
]
