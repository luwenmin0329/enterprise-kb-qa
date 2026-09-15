# -*- coding: utf-8 -*-
"""鉴权接口（SDD 5.2.1）：登录 / 登出 / token校验 + 鉴权依赖

Demo 约定（SDD-SUPPLEMENT 7.2）：
- 使用简单 JWT（HS256），密钥来自 .env 的 JWT_SECRET；
- user_role 从 token 解析并真实传递到下游，权限校验才有效。
"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Header
from pydantic import BaseModel, Field

from .. import demo_data as dd
from ..response import ApiException, ok
from ..security import create_token, decode_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["鉴权"])


class LoginRequest(BaseModel):
    """登录请求（SDD 5.2.1）"""
    username: str = Field(..., min_length=1, max_length=50, description="账号")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


def _parse_token(authorization: str) -> Optional[Dict[str, Any]]:
    """从 Authorization 头解析 Bearer token"""
    if not authorization:
        return None
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token) if token else None


@router.post("/login")
def login(req: LoginRequest):
    """登录：校验账号密码，签发 JWT，返回 token/user_role/endpoint"""
    user = next((u for u in dd.USERS if u["username"] == req.username), None)
    if user is None or not verify_password(req.password, user["password_hash"]):
        raise ApiException(code=1001, message="用户名或密码错误", http_status=400)
    token = create_token({
        "sub": user["username"],
        "user_id": user["user_id"],
        "user_role": user["role_name"],
        "endpoint": user["endpoint"],
        "consumer_id": user.get("consumer_id", ""),
    })
    return ok({
        "token": token,
        "user_role": user["role_name"],
        "endpoint": user["endpoint"],
        "username": user["username"],
    })


@router.post("/logout")
def logout(payload: dict = Body(default={})):
    """登出：无状态 JWT 无需服务端吊销，前端清除本地 token 即可（SDD 5.2.1）"""
    return ok({"success": True})


@router.get("/verify")
def verify(authorization: str = Header(default="")):
    """token 校验（SDD 5.2.1）"""
    payload = _parse_token(authorization)
    if payload is None:
        raise ApiException(code=1002, message="未登录或登录已过期", http_status=401)
    return ok({
        "valid": True,
        "user_role": payload.get("user_role", ""),
        "username": payload.get("sub", ""),
        "endpoint": payload.get("endpoint", ""),
    })


def get_current_user(authorization: str = Header(default="")) -> Dict[str, Any]:
    """鉴权依赖：解析 token，失败抛 1002（SDD 5.3）"""
    payload = _parse_token(authorization)
    if payload is None:
        raise ApiException(code=1002, message="未登录或登录已过期", http_status=401)
    return payload


def get_current_user_optional(authorization: str = Header(default="")) -> Optional[Dict[str, Any]]:
    """可选鉴权依赖：无 token 时返回 None（员工端 Demo 兼容 body 传角色）"""
    return _parse_token(authorization)


def require_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """管理员依赖：非管理员抛 1003（SDD 5.3）"""
    if user.get("user_role") != "管理员":
        raise ApiException(code=1003, message="无权限：仅管理员可访问", http_status=403)
    return user
