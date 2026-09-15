"""
MCP 工具模块（M2-7 ~ M2-11）

对外导出：
- 异常体系：MCPToolError / ParamError(1001) / PermissionDenied(1003) /
            ToolTimeoutError(3002) / ToolCallError(3001) / NotFoundError(5002)
- 基类：BaseTool（统一 invoke：参数校验 → 权限校验 → 调用日志 → 执行）
- 四类工具：
    ConfluenceTool（M2-8 文档） / TicketTool（M2-9 工单）
    ProductTool（M2-10 商品券） / OrderTool（M2-11 订单）
统一注册表（M3-13）在后续任务中交付。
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
from src.mcp_tools.confluence_tool import ConfluenceTool
from src.mcp_tools.order_tool import OrderTool
from src.mcp_tools.product_tool import ProductTool
from src.mcp_tools.ticket_tool import TicketTool

__all__ = [
    "BaseTool",
    "MCPToolError",
    "ParamError",
    "PermissionDenied",
    "ToolCallError",
    "ToolTimeoutError",
    "NotFoundError",
    "ConfluenceTool",
    "TicketTool",
    "ProductTool",
    "OrderTool",
]
