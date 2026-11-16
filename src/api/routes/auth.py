# -*- coding: utf-8 -*-
"""鉴权接口（SDD 5.2.1）：登录 / 注册 / 登出 / token校验 + 鉴权依赖

Demo 约定（SDD-SUPPLEMENT 7.2）：
- 使用简单 JWT（HS256），密钥来自 .env 的 JWT_SECRET；
- user_role 从 token 解析并真实传递到下游，权限校验才有效。
- 注册：消费者端自助注册（Demo 内存存储，重启后需重新注册），密码最少 6 位；
  注册成功即签发 token（注册即登录）。
"""
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Header
from pydantic import BaseModel, Field

from .. import demo_data as dd
from ..response import ApiException, ok
from ..security import create_token, decode_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["鉴权"])

# 消费者角色常量（与 demo_data.ROLES 对齐，注册账号固定为「消费者」）
_CONSUMER_ROLE = "消费者"
_CONSUMER_ENDPOINT = "consumer"


class LoginRequest(BaseModel):
    """登录请求（SDD 5.2.1）"""
    username: str = Field(..., min_length=1, max_length=50, description="账号")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


class RegisterRequest(BaseModel):
    """注册请求（消费者端自助注册）

    password 最少 6 位（「设置密码」规则：长度 6~128，不强制复杂度，Demo 从简）。
    """
    username: str = Field(..., min_length=1, max_length=50, description="账号（唯一）")
    password: str = Field(..., min_length=6, max_length=128, description="密码（最少 6 位）")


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
        # 2026-09-18 修复：登录响应补 consumer_id，前端登录后聊天窗身份与登录账号联动
        "consumer_id": user.get("consumer_id", ""),
    })


@router.post("/register", summary="注册（消费者端自助，注册即登录）")
def register(req: RegisterRequest):
    """注册：创建消费者账号，签发 JWT 直接登录。

    Demo 实现（内存存储）：
    - 用户写入 demo_data.USERS（与 login 同一数据源），后端重启后注册账号会丢失；
    - 用户名与现有演示账号全局唯一，重复返回 1001；
    - 密码最少 6 位，bcrypt 哈希后存储（不存明文）。
    """
    username = req.username.strip()
    if not username:
        raise ApiException(code=1001, message="账号不能为空", http_status=400)
    # 唯一性校验：与内存中全部用户（含演示账号）比对
    if any(u["username"] == username for u in dd.USERS):
        raise ApiException(code=1001, message="该账号已存在，请直接登录", http_status=400)

    # 生成新用户：角色固定「消费者」；user_id/consumer_id 按现有最大值续接
    next_user_id = max(u["user_id"] for u in dd.USERS) + 1
    new_user: Dict[str, Any] = {
        "user_id": next_user_id,
        "username": username,
        "password_hash": hash_password(req.password),  # 设置密码 → bcrypt 哈希（不存明文）
        "role_id": 1,
        "role_name": _CONSUMER_ROLE,
        "endpoint": _CONSUMER_ENDPOINT,
        "consumer_id": f"cons_{next_user_id:03d}",
    }
    dd.USERS.append(new_user)

    token = create_token({
        "sub": new_user["username"],
        "user_id": new_user["user_id"],
        "user_role": new_user["role_name"],
        "endpoint": new_user["endpoint"],
        "consumer_id": new_user["consumer_id"],
    })
    return ok({
        "token": token,
        "user_role": new_user["role_name"],
        "endpoint": new_user["endpoint"],
        "username": new_user["username"],
        "consumer_id": new_user["consumer_id"],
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
