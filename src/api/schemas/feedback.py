# -*- coding: utf-8 -*-
"""反馈相关请求/响应模型（SDD 5.2.6 / 3.7.1）"""
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class FeedbackSubmitRequest(BaseModel):
    """提交反馈请求（SDD 5.2.6）"""
    chat_id: int = Field(..., description="关联问答ID")
    feedback_type: str = Field(..., description="反馈类型：正确/错误/部分有误")
    reason: str = Field(default="", max_length=1000, description="反馈理由")

    @field_validator("feedback_type")
    @classmethod
    def _check_type(cls, v: str) -> str:
        if v not in ("正确", "错误", "部分有误"):
            raise ValueError("feedback_type 只能是 正确/错误/部分有误")
        return v


class FeedbackItem(BaseModel):
    """单条反馈记录（SDD 3.7.1）"""
    feedback_id: int
    chat_id: int
    user_id: str
    feedback_type: str
    reason: str
    created_at: str
