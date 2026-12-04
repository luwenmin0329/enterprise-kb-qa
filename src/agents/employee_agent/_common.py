"""员工端业务 Agent 公共工具（M3-10~12 共用，A 内部模块）。

- do_rag：RAG 检索（异常吞掉返回空结果，单路失败不中断整体）
- do_tool：MCP 工具调用（异常吞掉返回 3001，统一 {code, message, data}）
- build_tool_record：组装 tools_called 记录（冻结契约 6 字段 + result 关键摘要）
- refs_section：检索片段 → 生成 prompt 的资料分节（编号 + 来源 + 版本）
- generate：chat_completion 生成（DeepSeek 主 / Claude 备，统一入口）
- unwrap_rag / unwrap_tool：asyncio.gather(return_exceptions=True) 的结果归一化

红线：业务数据只经 MCP 工具（禁直连 DB）；生成只依据检索片段 / 工具数据（禁绕过 RAG）。
"""
import asyncio
import re
import time

from src.agents.state import APPEND_FIELDS
from src.config.constants import CODE_LLM_ERROR, CODE_MCP_ERROR
from src.mcp_tools.registry import call_tool
from src.rag.retriever import hybrid_retrieve
from src.utils.citation import source_label
from src.utils.logger import get_logger

logger = get_logger("agent")

# 券编号格式：CP2026001（CP + 数字），从 query 里提取用于券工具
_COUPON_ID_RE = re.compile(r"CP\d+")


async def do_rag(
    query: str, user_role: str, endpoint: str, top_k: int = 5, user_id: int | None = None,
) -> tuple[list[dict], bool]:
    """RAG 混合检索（前置权限过滤在 retriever 内完成，放入线程池避免阻塞事件循环）。

    user_id：越权日志用（可选，None 时日志该列为空）。
    异常吞掉返回 ([], False)，降级不中断。
    """
    try:
        return await asyncio.to_thread(
            hybrid_retrieve, query, user_role, endpoint, top_k=top_k, user_id=user_id,
        )
    except Exception as e:
        logger.error("业务 Agent RAG 检索失败（降级为空）: %s", e)
        return [], False


async def do_tool(
    tool_name: str, action: str, args: dict, user_role: str, endpoint: str,
    user_id: int | None = None,
) -> dict:
    """MCP 工具调用（B 侧二次校验）。异常吞掉返回 3001，不抛出。

    user_id：越权/调用日志用（可选），与 B 的 call_tool 参数契约一致。
    """
    try:
        return await call_tool(
            tool_name, user_role=user_role, endpoint=endpoint,
            action=action, user_id=user_id, **args,
        )
    except Exception as e:
        logger.error("业务 Agent 工具调用异常 tool=%s action=%s: %s", tool_name, action, e)
        return {"code": CODE_MCP_ERROR, "message": f"工具调用异常: {e}", "data": None}


def extract_coupon_id(query: str) -> str:
    """从 query 提取券编号（CP 开头），没有返回空串。"""
    m = _COUPON_ID_RE.search(query or "")
    return m.group(0) if m else ""


def build_tool_record(tool: str, action: str, args: dict, result: dict, start: float) -> dict:
    """组装 tools_called 记录（冻结 6 字段 + result 关键摘要，与消费者端同约定）。"""
    success = result.get("code") == 0
    data = result.get("data")
    if success and tool == "ticket" and isinstance(data, dict):
        summary: dict | None = {
            "total": data.get("total", 0),
            "ticket_ids": [i.get("ticket_id") for i in data.get("items", [])],
        }
    elif success and isinstance(data, dict):
        summary = {k: data[k] for k in list(data.keys())[:5]}
    else:
        summary = None
    return {
        "tool": tool,
        "args": {"action": action, **args},
        "result_count": len(data) if isinstance(data, (list, dict)) else 0,
        "duration_ms": int((time.monotonic() - start) * 1000),
        "success": success,
        "error_code": result.get("code") if not success else None,
        "result": summary,
    }


def refs_section(results: list[dict], max_refs: int = 3) -> str:
    """检索片段 → 生成 prompt 的资料分节（编号 + 来源 + 版本号）。"""
    lines = []
    for i, c in enumerate(results[:max_refs], 1):
        lines.append(f"[{i}]（来源：{source_label(c)}）\n{c.get('content', '')}")
    return "参考资料：\n" + "\n\n".join(lines) if lines else ""


def build_messages(query: str, system_prompt: str, sections: list[str]) -> list[dict]:
    """组装生成消息（同步 generate 与流式生成共用）。

    sections：资料分节（参考资料 / 工单 / 券信息），空分节自动跳过；
    调用方保证至少一个分节非空（无依据不调大模型）。
    """
    parts = "\n\n".join(s for s in sections if s)
    user_msg = f"用户问题：{query}\n\n{parts}"
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_msg},
    ]


async def generate(query: str, system_prompt: str, sections: list[str]) -> tuple[str | None, int | None]:
    """生成回答（chat_completion 统一入口：DeepSeek 主 / Claude 备，自动降级）。

    空内容守卫：LLM 偶发空 completion（content 为空 / 纯空白）不算调用异常，
    重试 1 次（SDD 13.3「格式错误重试一次」同款语义）；重试仍空 → 返回
    CODE_LLM_ERROR，调用方现有 `err is not None` 分支自动落「系统繁忙」兜底。
    """
    messages = build_messages(query, system_prompt, sections)
    content, err = await _chat_completion(messages)
    if err is not None:
        return "", err
    if content and content.strip():
        return content, None

    logger.warning("生成返回空内容，重试 1 次")
    await asyncio.sleep(0.5)
    content, err = await _chat_completion(messages)
    if err is not None:
        return "", err
    if not content or not content.strip():
        logger.error("生成重试后仍为空内容，走兜底")
        return "", CODE_LLM_ERROR
    return content, None


async def _chat_completion(messages: list[dict]) -> tuple[str | None, int | None]:
    from src.llm import chat_completion

    return await chat_completion(messages)


def unwrap_rag(out) -> tuple[list[dict], bool]:
    """gather 结果归一化：任务异常 → ([], False)。"""
    if isinstance(out, BaseException):
        logger.error("RAG 并行任务异常: %s", out)
        return [], False
    return out


def unwrap_tool(out, tool: str, action: str, args: dict, start: float) -> dict:
    """gather 结果归一化：任务异常 → 失败的 tools_called 记录（不抛）。"""
    if isinstance(out, BaseException):
        logger.error("工具并行任务异常 tool=%s: %s", tool, out)
        return build_tool_record(tool, action, args, {"code": CODE_MCP_ERROR, "message": str(out), "data": None}, start)
    return build_tool_record(tool, action, args, out, start)


def apply_update(state: dict, update: dict) -> dict:
    """手动合并节点更新：追加语义字段拼接、覆盖语义字段直接覆盖（等价于图内 reducer）。

    追加字段清单来自 state.py 的 APPEND_FIELDS（Annotated 字段统一出处）。
    """
    merged = dict(state)
    for field in APPEND_FIELDS:
        if update.get(field):
            merged[field] = list(state.get(field, [])) + list(update[field])
    for key, value in update.items():
        if key not in APPEND_FIELDS:
            merged[key] = value
    return merged
