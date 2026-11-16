# -*- coding: utf-8 -*-
"""问答相关请求/响应模型（SDD 5.2.2 / 5.2.3）"""
from typing import List, Dict, Optional

from pydantic import BaseModel, Field


class ConsumerChatRequest(BaseModel):
    """消费者端问答请求（SDD 5.2.2）"""
    query: str = Field(..., min_length=1, max_length=2000, description="消费者提问")
    session_id: str = Field(..., min_length=1, max_length=64, description="会话ID")
    consumer_id: str = Field(..., min_length=1, max_length=64, description="消费者ID")


class EmployeeChatRequest(BaseModel):
    """员工端问答请求（SDD 5.2.3）"""
    query: str = Field(..., min_length=1, max_length=2000, description="员工提问")
    user_role: str = Field(..., min_length=1, max_length=32, description="员工角色，如：客服/运营/新人/管理员")
    session_id: str = Field(..., min_length=1, max_length=64, description="会话ID")


class ConsumerChatResult(BaseModel):
    """消费者端问答返回 data（SDD 5.2.2）"""
    answer: str = Field(..., description="AI回答文本")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度0-1")
    need_human: bool = Field(..., description="是否转人工")


class EmployeeChatResult(BaseModel):
    """员工端问答返回 data（SDD 5.2.3）"""
    answer: str = Field(..., description="回答文本")
    reference_list: List[Dict] = Field(default_factory=list, description="引用来源列表")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度0-1")
    tools_called: List[str] = Field(default_factory=list, description="已调用工具列表")
    # 说明：SDD 5.2.3 未定义 chat_id，为支持反馈闭环（反馈接口需关联问答ID）新增，
    # 属 SDD 5.4「新增字段不影响旧调用方」的兼容扩展。
    chat_id: int = Field(..., description="问答记录ID（供反馈关联）")


class HistoryItem(BaseModel):
    """单条对话历史（SDD 4.1.5 chat_history 字段）"""
    chat_id: int
    user_id: str
    user_role: str
    endpoint: str
    session_id: str
    query: str
    answer: str
    confidence: float
    reference_list: List[Dict] = Field(default_factory=list)
    tools_called: List[str] = Field(default_factory=list)
    created_at: str
