# -*- coding: utf-8 -*-
"""
MCP 工具注册表与统一调用入口（M3-13，B 侧）

供 Agent（A 侧 M3-8~M3-12）使用：
    from src.mcp_tools.registry import call_tool, list_tools
    result = await call_tool("confluence", user_role="客服",
                             action="search_document", query="退货运费")

统一返回（SDD 5.2）：
    成功：{"code": 0,  "message": "ok",          "data": {工具结果, 含 request_id}}
    失败：{"code": 错误码, "message": 错误信息, "data": None}
错误码（SDD 5.3 / 13.1）：1001 参数 / 1003 越权 / 3001 MCP 失败 /
                          3002 超时 / 5002 不存在
Agent 无需捕获异常：按 result["code"] 分支即可；越权/调用日志已由基类写入。

补充说明：
- call_tool 是"统一入口"的唯一公开函数：参数 user_role/user_id/endpoint 为框架
  参数，其余透传给工具业务参数；
- 未知工具名返回 3001（不抛异常）；
- registry 为对 SDD 14.1 目录的补充（任务 M3-13 要求），A 侧接入时如需调整
  返回结构请群里同步。
"""
import logging

from src.mcp_tools.base_tool import BaseTool, MCPToolError
from src.mcp_tools.confluence_tool import ConfluenceTool
from src.mcp_tools.order_tool import OrderTool
from src.mcp_tools.product_tool import ProductTool
from src.mcp_tools.ticket_tool import TicketTool

logger = logging.getLogger("zhida.mcp.registry")

# 工具名 → 工具实例（唯一注册表）
TOOL_REGISTRY: dict[str, BaseTool] = {}


def register_tool(tool: BaseTool) -> None:
    """注册工具实例（重复注册报错）。"""
    if not isinstance(tool, BaseTool):
        raise TypeError(f"register_tool 仅接受 BaseTool 实例，收到 {type(tool).__name__}")
    if tool.tool_name in TOOL_REGISTRY:
        raise ValueError(f"工具已注册：{tool.tool_name}")
    TOOL_REGISTRY[tool.tool_name] = tool


def get_tool(tool_name: str) -> BaseTool | None:
    """按名称取工具实例（不存在返回 None）。"""
    return TOOL_REGISTRY.get(tool_name)


def list_tools() -> list[dict]:
    """工具清单（供 Agent 选择/API 文档用）。"""
    return [{
        "tool_name": tool.tool_name,
        "description": tool.description,
        "input_schema": tool.input_schema,
        "timeout": tool.timeout,
    } for tool in TOOL_REGISTRY.values()]


async def call_tool(
    tool_name: str,
    *,
    user_role: str = "",
    user_id: int | None = None,
    endpoint: str = "",
    **params,
) -> dict:
    """统一调用入口：按名称调用工具，异常统一封装为错误码 dict（不抛异常）。

    参数：
        tool_name  注册表中的工具名（confluence/ticket/product/order）
        user_role  角色简称（constants.ROLE_*）
        user_id    用户ID（可选，日志记录用）
        endpoint   consumer/employee（可选，日志记录用）
        **params   工具业务参数（如 action/query/doc_id/order_id 等）
    返回：
        {"code": int, "message": str, "data": dict | None}
    """
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None:
        logger.warning("未知工具调用: %s", tool_name)
        return {"code": 3001, "message": f"未知工具：{tool_name}", "data": None}
    try:
        data = await tool.invoke(
            user_role=user_role, user_id=user_id, endpoint=endpoint, **params,
        )
        return {"code": 0, "message": "ok", "data": data}
    except MCPToolError as e:
        # 基类已记录调用/越权日志，此处按错误码封装返回（Agent 分支用）
        return {"code": e.code, "message": e.message, "data": None}
    except Exception as e:  # 防御：invoke 已吞内部异常，理论不可达
        logger.error("call_tool 未预期异常 tool=%s err=%s: %s", tool_name, type(e).__name__, e)
        return {"code": 3001, "message": f"工具 {tool_name} 调用失败，请稍后重试", "data": None}


# 模块加载时注册四类业务工具（M2-8~M2-11）
for _tool in (ConfluenceTool(), TicketTool(), ProductTool(), OrderTool()):
    register_tool(_tool)
