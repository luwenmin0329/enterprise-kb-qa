"""运营规则业务 Agent（M3-11）。

并行（asyncio.gather return_exceptions=True，单路失败不影响另一路）：
- RAG 检索（平台规则 / 券规则，endpoint=employee，前置权限过滤在 retriever 内完成）
- MCP 商品&券工具：query 里出现券编号（CPxxxx）才查 get_coupon + get_coupon_stats
  （券配置参数 / 核销统计，B 侧按资源二次校验：运营可用）

生成约束：
- 引用最新版本规则 + 文档版本号（如「《优惠券叠加规则》v3.0」）
- 违规处罚引用具体条款；券配置逐项说明参数
- 置信度 <0.4 → 答案附「（建议人工复核）」标签
- 检索与工具均无依据 → 不调大模型，返回「未找到相关文档」提示（SDD 13.2）

红线：只经 MCP 工具取业务数据；禁绕过 RAG 直接调大模型；禁无依据生成。
"""
import asyncio
import time

from src.agents.employee_agent import _common
from src.agents.employee_agent.prompts import PROMPT_OPERATION
from src.agents.state import AgentState
from src.llm.confidence import evaluate
from src.utils import citation
from src.utils.logger import get_logger

logger = get_logger("agent")

_TOP_K = 5


async def gather(state: AgentState, user_id: int | None = None) -> dict:
    """收集证据（同步部分，同步 / 流式共用）：RAG +（query 带券编号时才查）券工具。

    返回 {prompt, sections, results, tool_records, refs, canned}：
    - canned：无依据时的兜底话术（None 表示可以生成）
    """
    query = state["user_query"]
    user_role = state["user_role"]
    endpoint = state["endpoint"]

    # 1. 并行：RAG +（query 带券编号时才查）券工具
    coupon_id = _common.extract_coupon_id(query)
    start_coupon = time.monotonic()
    start_stats = time.monotonic()

    async def rag_coro():
        return await _common.do_rag(query, user_role, endpoint, top_k=_TOP_K, user_id=user_id)

    async def coupon_coro():
        return await _common.do_tool("product", "get_coupon", {"coupon_id": coupon_id}, user_role, endpoint, user_id=user_id)

    async def stats_coro():
        return await _common.do_tool("product", "get_coupon_stats", {"coupon_id": coupon_id}, user_role, endpoint, user_id=user_id)

    coros: list = [rag_coro()]
    if coupon_id:
        coros += [coupon_coro(), stats_coro()]
    outcomes = await asyncio.gather(*coros, return_exceptions=True)

    results, filtered = _common.unwrap_rag(outcomes[0])
    tool_records: list[dict] = []
    coupon_data = None
    stats_data = None
    if coupon_id:
        coupon_raw, stats_raw = outcomes[1], outcomes[2]
        tool_records.append(_common.unwrap_tool(coupon_raw, "product", "get_coupon", {"coupon_id": coupon_id}, start_coupon))
        tool_records.append(_common.unwrap_tool(stats_raw, "product", "get_coupon_stats", {"coupon_id": coupon_id}, start_stats))
        coupon_data = coupon_raw.get("data") if isinstance(coupon_raw, dict) and coupon_raw.get("code") == 0 else None
        stats_data = stats_raw.get("data") if isinstance(stats_raw, dict) and stats_raw.get("code") == 0 else None

    # 2. 无依据兜底（SDD 13.2）
    if not results and not coupon_data and not stats_data:
        canned = ("无权限访问相关内容，如需协助请联系管理员。"
                  if filtered else "未找到相关文档，建议人工复核。")
        return {"prompt": PROMPT_OPERATION, "sections": [], "results": results,
                "tool_records": tool_records, "refs": citation.build_references(results), "canned": canned}

    # 3. 组装生成分节（版本号 + 条款 + 券参数逐项说明在提示词约束内）
    sections = [_common.refs_section(results)]
    if coupon_data:
        sections.append(f"券批次配置（JSON）：\n{coupon_data}")
    if stats_data:
        sections.append(f"券核销统计（JSON）：\n{stats_data}")

    return {"prompt": PROMPT_OPERATION, "sections": sections, "results": results,
            "tool_records": tool_records, "refs": citation.build_references(results), "canned": None}


async def run(state: AgentState) -> dict:
    """运营规则 Agent 入口（总调度调用）。返回 State 的部分更新。"""
    g = await gather(state)
    if g["canned"] is not None:
        return _finish(g["canned"], g["results"], g["tool_records"], 0.0, g["refs"])

    content, err = await _common.generate(state["user_query"], g["prompt"], g["sections"])
    if err is not None:
        logger.error("运营 Agent 生成失败 error_code=%s", err)
        return _finish("系统繁忙，请稍后重试。", g["results"], g["tool_records"], 0.0, g["refs"])

    # 置信度（<0.4 附「建议人工复核」标签）
    ev = evaluate(g["results"], top_k=_TOP_K) if g["results"] else {"confidence": 0.0}
    answer = content if ev["confidence"] >= 0.4 else content + "\n\n（建议人工复核）"
    return _finish(answer, g["results"], g["tool_records"], ev["confidence"], g["refs"])


def _finish(
    answer: str,
    results: list[dict],
    tool_records: list[dict],
    confidence: float,
    refs: list[dict],
) -> dict:
    """组装 State 更新（追加语义字段返回列表即可）。"""
    return {
        "answer": answer,
        "retrieval_result": results,
        "tools_called": tool_records,
        "reference_list": refs,
        "confidence": confidence,
    }
