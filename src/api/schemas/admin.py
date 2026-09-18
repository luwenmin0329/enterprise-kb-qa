# -*- coding: utf-8 -*-
"""管理后台相关请求/响应模型（SDD 5.2.4 / 5.2.5 / 5.2.7）"""
from typing import List, Dict, Optional

from pydantic import BaseModel, Field


class KnowledgeInvalidateRequest(BaseModel):
    """失效文档请求（SDD 5.2.4）"""
    doc_id: str = Field(..., min_length=1, max_length=64, description="文档ID")


class RoleUpdateRequest(BaseModel):
    """更新角色权限请求（SDD 5.2.5）"""
    role_id: int = Field(..., ge=1, le=5, description="角色ID")
    allowed_resources: List[str] = Field(..., min_length=0, description="可访问资源标识列表")
