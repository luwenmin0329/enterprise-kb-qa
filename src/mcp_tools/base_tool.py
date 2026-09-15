"""
MCP 工具基类（M2-7）

职责：四类 MCP 工具的公共执行框架 —— 参数校验 → 权限校验 → 调用日志 → 执行 → 统一错误码。
对应文档：SDD 8.3（MCP 安全）/ 12.4（工具异常测试）/ 13.1（工具异常处理）/ 5.3（全局错误码）

权限契约（A 的 M2-12，见 src/permissions/README.md）：
- 基类在工具执行前调用 src.permissions.check_access(user_role, resource_id) 做二次校验；
- 越权 → PermissionDenied(1003)，并写入 unauthorized_log（SDD 8.4）；
- resource_id 使用 constants.py 的 RESOURCE_*（与 rbac 映射表、模拟数据同源）。

调用日志（SDD 8.3「所有 MCP 调用记录入库」/ 8.4）：
- 每次调用写入 tool_call_log（工具名、入参、出参摘要、耗时、成功与否、错误码）；
- 日志表为对 SDD 4.1 的补充（tool_call_log / unauthorized_log），由 B 在 models.py 中定义；
- 入库失败只记 warning，不影响业务（Demo 稳健性）。

错误码（SDD 5.3 / 13.1）：
- 1001 参数错误（缺必填 / 类型不符 / 枚举越界）
- 1003 越权（角色无权限访问资源）
- 3001 工具调用失败（内部异常，不抛底层堆栈）
- 3002 工具超时（默认 3 秒，子类可覆盖；超时消息「数据源暂时无法访问，请稍后重试」）
- 5002 数据不存在（子类可抛 NotFoundError）

入参约定：
- invoke(**kwargs) 统一入口；user_role / user_id / endpoint 为框架参数，从 kwargs 弹出，
  不进入工具业务参数；业务参数按 input_schema 校验。
- input_schema 为 JSON Schema 子集：
    {
      "type": "object",
      "properties": {"q": {"type": "string", "required": True, "max_length": 100}, ...},
      "required": ["q"],
    }
  支持 type（string/integer/number/boolean）、required、enum、min/max（数值）、min_length/max_length。

空结果语义（SDD 13.1「工具返回空→返回'未找到…'，不编造」）：
- 子类在 _run 中返回 {"total": 0, "items": [], "message": "未找到…"} 表示空结果，不抛异常；
- 错误码 4002 由 API 层按 total==0 映射，工具层不抛 4002（返回空结果属正常业务路径）。
"""
import asyncio
import json
import time
import uuid
from abc import ABC, abstractmethod

from src.config.constants import (
    CODE_MCP_ERROR,
    CODE_MCP_TIMEOUT,
    CODE_NOT_FOUND,
    CODE_PARAM_ERROR,
    CODE_PERMISSION_DENIED,
)
from src.db.models import ToolCallLog, UnauthorizedLog
from src.db.session import get_db
from src.permissions import check_access
import logging
import os
from pathlib import Path

from src.config.settings import BASE_DIR, settings as app_settings

def _get_logger() -> logging.Logger:
    """惰性初始化标准库 logger（console + logs/mcp.log 文件）。

    不依赖 src/utils/logger.py（A 的 M3 分支文件，未合入 develop 前 B 侧自包含）；
    落盘目录与 A 的 logger 一致（settings.log_dir，默认 logs/），A 合入后可无缝切换。
    """
    logger = logging.getLogger("zhida.mcp")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    log_dir = str(app_settings.log_dir)
    if not os.path.isabs(log_dir):
        log_dir = str(BASE_DIR / log_dir)
    os.makedirs(log_dir, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s - %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    file_h = logging.FileHandler(os.path.join(log_dir, "mcp.log"), encoding="utf-8")
    file_h.setFormatter(fmt)
    logger.addHandler(console)
    logger.addHandler(file_h)
    logger.propagate = False
    return logger


logger = _get_logger()

# 日志入库时入参/出参的最大记录长度（防止超长内容撑爆日志表）
_LOG_ARG_MAX = 500
_LOG_RESULT_MAX = 1000


class MCPToolError(Exception):
    """MCP 工具异常基类（携带 SDD 5.3 全局错误码）。"""

    code: int = CODE_MCP_ERROR

    def __init__(self, message: str, *, code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code


class ParamError(MCPToolError):
    """参数错误（1001）。"""

    code = CODE_PARAM_ERROR


class PermissionDenied(MCPToolError):
    """越权（1003）。"""

    code = CODE_PERMISSION_DENIED


class ToolTimeoutError(MCPToolError):
    """工具超时（3002）。"""

    code = CODE_MCP_TIMEOUT


class ToolCallError(MCPToolError):
    """工具调用失败（3001，内部异常已吞，不抛底层堆栈）。"""

    code = CODE_MCP_ERROR


class NotFoundError(MCPToolError):
    """数据不存在（5002）。"""

    code = CODE_NOT_FOUND


class BaseTool(ABC):
    """MCP 工具基类：统一 invoke 执行框架。

    子类必须定义：
        tool_name     工具名（registry 注册名）
        description   工具说明（Agent 选择用）
        input_schema  入参 JSON Schema 子集（校验用）
    """

    tool_name: str = ""
    description: str = ""
    input_schema: dict = {"type": "object", "properties": {}, "required": []}

    # 超时（秒）：SDD 13.1 工具超时；测试可覆盖为 0.1 模拟超时
    timeout: float = 3.0

    # 权限校验开关：requires_role=True 且 resource_id 非空时启用二次校验
    requires_role: bool = True
    resource_id: str | None = None

    # ── 统一入口 ──

    async def invoke(self, **kwargs) -> dict:
        """统一调用入口：参数校验 → 权限校验 → 调用日志 → 执行。

        框架参数（从 kwargs 弹出，不进业务参数）：
            user_role  角色简称（constants.ROLE_*，必填当 requires_role）
            user_id    用户ID（可选，越权/调用日志记录用）
            endpoint   consumer/employee（可选，日志记录用）
        返回：子类 _run 的结果 dict（含 request_id 字段）。
        异常：ParamError(1001) / PermissionDenied(1003) / ToolTimeoutError(3002) /
              ToolCallError(3001) / NotFoundError(5002)。
        """
        request_id = kwargs.pop("__request_id", uuid.uuid4().hex[:12])
        user_role = kwargs.pop("user_role", "")
        user_id = kwargs.pop("user_id", None)
        endpoint = kwargs.pop("endpoint", "")
        start = time.monotonic()

        try:
            # 1) 参数校验（SDD 8.3：所有入参做类型和范围校验）
            self._validate_params(kwargs)

            # 2) 权限校验（SDD 8.3：MCP 内部二次校验 user_role）
            # 四类业务工具为文档/工单/订单级权限，resource_id=None，在 _run 内做二次校验；
            # 此处统一保证 requires_role=True 时 user_role 必填（缺 → 1001）。
            if self.requires_role:
                if not user_role:
                    raise ParamError("参数错误：缺少 user_role")
                if self.resource_id:
                    self._check_permission(user_role)

            # 3) 执行（超时 3002）
            # 注：user_role/endpoint 由框架注入 _run（子类文档级/归属级二次校验用），
            #     不入日志 args（日志单独记录这两个字段）
            result = await asyncio.wait_for(
                self._run(user_role=user_role, endpoint=endpoint, **kwargs),
                timeout=self.timeout,
            )

            self._write_call_log(
                request_id=request_id, user_role=user_role, user_id=user_id,
                endpoint=endpoint, args=kwargs, result=result,
                duration_ms=int((time.monotonic() - start) * 1000), success=True,
            )
            result.setdefault("request_id", request_id)
            return result

        except asyncio.TimeoutError:
            duration = int((time.monotonic() - start) * 1000)
            self._write_call_log(
                request_id=request_id, user_role=user_role, user_id=user_id,
                endpoint=endpoint, args=kwargs, result=None,
                duration_ms=duration, success=False, error_code=CODE_MCP_TIMEOUT,
            )
            logger.warning("tool=%s 调用超时（>%ss）request_id=%s", self.tool_name, self.timeout, request_id)
            raise ToolTimeoutError("数据源暂时无法访问，请稍后重试") from None

        except PermissionDenied as e:
            self._write_unauthorized_log(user_id=user_id, user_role=user_role, endpoint=endpoint)
            self._write_call_log(
                request_id=request_id, user_role=user_role, user_id=user_id,
                endpoint=endpoint, args=kwargs, result=None,
                duration_ms=int((time.monotonic() - start) * 1000),
                success=False, error_code=e.code,
            )
            raise

        except MCPToolError as e:
            # 参数错误 / 数据不存在等业务性错误：记录日志后原样抛出
            self._write_call_log(
                request_id=request_id, user_role=user_role, user_id=user_id,
                endpoint=endpoint, args=kwargs, result=None,
                duration_ms=int((time.monotonic() - start) * 1000),
                success=False, error_code=e.code,
            )
            raise

        except Exception as e:  # 内部异常不暴露底层堆栈（SDD 13.1）
            logger.error(
                "tool=%s 调用失败 request_id=%s error=%s: %s",
                self.tool_name, request_id, type(e).__name__, e,
            )
            self._write_call_log(
                request_id=request_id, user_role=user_role, user_id=user_id,
                endpoint=endpoint, args=kwargs, result=None,
                duration_ms=int((time.monotonic() - start) * 1000),
                success=False, error_code=CODE_MCP_ERROR,
            )
            raise ToolCallError(f"工具 {self.tool_name} 调用失败，请稍后重试") from e

    # ── 子类实现 ──

    @abstractmethod
    async def _run(self, **kwargs) -> dict:
        """工具业务逻辑。返回结果 dict（约定含 total/items 或具体业务字段）。"""
        raise NotImplementedError

    # ── 校验 ──

    def _validate_params(self, kwargs: dict) -> None:
        """按 input_schema 校验必填与类型/范围（1001 参数错误）。"""
        props = self.input_schema.get("properties", {})
        for key in self.input_schema.get("required", []):
            if key not in kwargs or kwargs[key] is None or kwargs[key] == "":
                raise ParamError(f"参数错误：缺少必填参数 {key}")

        for key, value in kwargs.items():
            prop = props.get(key)
            if prop is None:
                continue
            self._validate_one(key, value, prop)

    @staticmethod
    def _validate_one(key: str, value, prop: dict) -> None:
        typ = prop.get("type")
        if typ == "string":
            if not isinstance(value, str):
                raise ParamError(f"参数错误：{key} 应为字符串")
            if "min_length" in prop and len(value) < prop["min_length"]:
                raise ParamError(f"参数错误：{key} 长度不足")
            if "max_length" in prop and len(value) > prop["max_length"]:
                raise ParamError(f"参数错误：{key} 超过最大长度")
        elif typ == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                raise ParamError(f"参数错误：{key} 应为整数")
            if "min" in prop and value < prop["min"]:
                raise ParamError(f"参数错误：{key} 不能小于 {prop['min']}")
            if "max" in prop and value > prop["max"]:
                raise ParamError(f"参数错误：{key} 不能大于 {prop['max']}")
        elif typ == "number":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ParamError(f"参数错误：{key} 应为数值")
        elif typ == "boolean":
            if not isinstance(value, bool):
                raise ParamError(f"参数错误：{key} 应为布尔值")
        if "enum" in prop and value not in prop["enum"]:
            raise ParamError(f"参数错误：{key} 取值不在允许范围内")

    def _check_permission(self, user_role: str) -> None:
        """二次权限校验（fail-closed，A 的 check_access）。"""
        if not user_role:
            raise ParamError("参数错误：缺少 user_role")
        if not check_access(user_role, self.resource_id):
            logger.warning(
                "越权尝试 user_role=%s resource=%s tool=%s", user_role, self.resource_id, self.tool_name,
            )
            raise PermissionDenied(f"无权访问 {self.resource_id}（角色 {user_role}）")

    # ── 日志 ──

    def _write_call_log(
        self,
        *,
        request_id: str,
        user_role: str,
        user_id: int | None,
        endpoint: str,
        args: dict,
        result: dict | None,
        duration_ms: int,
        success: bool,
        error_code: int | None = None,
    ) -> None:
        """工具调用日志入库（SDD 8.3/8.4）。入库失败只记 warning，不影响业务。"""
        try:
            args_json = json.dumps(args, ensure_ascii=False, default=str)[:_LOG_ARG_MAX]
            result_summary = ""
            if result is not None:
                result_summary = json.dumps(result, ensure_ascii=False, default=str)[:_LOG_RESULT_MAX]
            with get_db() as db:
                db.add(ToolCallLog(
                    request_id=request_id,
                    tool_name=self.tool_name,
                    user_role=user_role,
                    user_id=user_id,
                    endpoint=endpoint,
                    args=args_json,
                    result_summary=result_summary,
                    duration_ms=duration_ms,
                    success=success,
                    error_code=error_code,
                ))
        except Exception as e:
            logger.warning("tool_call_log 入库失败（不影响业务）: %s", e)

    def _write_unauthorized_log(self, *, user_id: int | None, user_role: str, endpoint: str) -> None:
        """越权尝试日志入库（SDD 8.4：用户ID、角色、尝试访问资源、时间）。"""
        try:
            with get_db() as db:
                db.add(UnauthorizedLog(
                    user_id=user_id,
                    user_role=user_role,
                    resource_id=self.resource_id or "",
                    endpoint=endpoint,
                    tool_name=self.tool_name,
                ))
        except Exception as e:
            logger.warning("unauthorized_log 入库失败（不影响业务）: %s", e)
