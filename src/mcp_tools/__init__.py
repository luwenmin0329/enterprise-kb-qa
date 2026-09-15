"""
MCP 工具模块（M2-7 ~ M2-11）

对外导出：
- 异常体系：MCPToolError / ParamError(1001) / PermissionDenied(1003) /
            ToolTimeoutError(3002) / ToolCallError(3001) / NotFoundError(5002)
- 基类：BaseTool（统一 invoke：参数校验 → 权限校验 → 调用日志 → 执行）

四类工具（M2-8~M2-11）与统一注册表（M3-13）在后续任务中交付。
"""
from src.mcp_tools.base_tool import (
    BaseTool,
    MCPToolError,
    NotFoundError,
    ParamError,
    PermissionDenied,
    ToolCallError,
    ToolTimeoutError,
)

__all__ = [
    "BaseTool",
    "MCPToolError",
    "ParamError",
    "PermissionDenied",
    "ToolCallError",
    "ToolTimeoutError",
    "NotFoundError",
]
