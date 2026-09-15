# -*- coding: utf-8 -*-
"""统一返回格式 / 错误码 / trace_id（SDD 5.2、5.3；SDD-SUPPLEMENT 7.1）

所有 /api 接口返回统一格式：
    {"code": 0, "message": "success", "data": {...}, "trace_id": "xxx"}
错误码严格按 SDD 5.3 全局错误码规范。
"""
import contextvars
import logging
import uuid
from typing import Any, Optional

from fastapi import Request
from fastapi.responses import JSONResponse

# 每个请求的 trace_id，写入日志便于追踪（SDD 5.2）
_trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="")


def new_trace_id() -> str:
    """生成请求唯一 trace_id"""
    return uuid.uuid4().hex[:16]


def set_trace_id(tid: str) -> None:
    _trace_id_var.set(tid)


def get_trace_id() -> str:
    return _trace_id_var.get()


def ok(data: Any = None, message: str = "success") -> dict:
    """成功响应体（code=0）"""
    return {"code": 0, "message": message, "data": data, "trace_id": get_trace_id()}


class ApiException(Exception):
    """业务异常：携带 SDD 5.3 错误码 + HTTP 状态码。

    用法：raise ApiException(code=1003, message="无权限访问", http_status=403)
    """

    def __init__(self, code: int, message: str, http_status: int = 400):
        self.code = code
        self.message = message
        self.http_status = http_status
        super().__init__(message)


def fail_response(code: int, message: str, http_status: int) -> JSONResponse:
    """错误响应体"""
    return JSONResponse(
        status_code=http_status,
        content={"code": code, "message": message, "data": None, "trace_id": get_trace_id()},
    )


def register_exception_handlers(app) -> None:
    """注册全局异常处理器（SDD 5.2 / 13 章异常处理）"""
    from fastapi.exceptions import RequestValidationError
    from starlette.exceptions import HTTPException as StarletteHTTPException

    @app.exception_handler(ApiException)
    async def _api_exc_handler(request: Request, exc: ApiException):
        # 越权类异常同时记入审计日志（SDD 8.4），由 demo_engine.log_unauthorized 完成
        return fail_response(exc.code, exc.message, exc.http_status)

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError):
        # 参数错误 → 1001（SDD 5.3）
        detail = str(exc.errors()[0].get("msg", "参数错误")) if exc.errors() else "参数错误"
        return fail_response(1001, f"参数错误：{detail}", 400)

    @app.exception_handler(StarletteHTTPException)
    async def _http_exc_handler(request: Request, exc: StarletteHTTPException):
        # 通用 HTTP 异常映射到 SDD 5.3 错误码
        mapping = {400: (1001, "参数错误"), 401: (1002, "未登录"), 403: (1003, "无权限"),
                   404: (5002, "数据不存在"), 504: (2002, "服务超时")}
        code, msg = mapping.get(exc.status_code, (5001, "服务器内部错误"))
        return fail_response(code, msg, exc.status_code)

    @app.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception):
        # 未预期异常：记录完整堆栈，对外只返回统一错误（SDD 5.3 未定义通用500码，暂用5001）
        logging.getLogger("zhida.api").exception("未处理异常: %s", exc)
        return fail_response(5001, "服务器内部错误", 500)
