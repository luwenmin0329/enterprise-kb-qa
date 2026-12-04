"""售后纠纷业务 Agent（M3-10）。

并行（asyncio.gather return_exceptions=True，单路失败不影响另一路）：
- RAG 检索（售后SOP 相关，endpoint=employee，前置权限过滤在 retriever 内完成）
- MCP 工单工具 search_ticket：查同类历史案例（B 侧按工单级权限二次校验）
- MCP 商品&券工具 get_coupon：query 里出现券编号（CPxxxx）时才查（券异常场景）

生成约束：
- 必须附文档来源 + 版本号（如「《售后SOP》v4.1」）、参考工单编号（「参考工单 T20260002」）
- reference_list 由 citation.build_references 生成（C 前端渲染引用块）
- 置信度 <0.4 → 答案附「（建议人工复核）」标签（员工端不转人工，SDD 3.4.5）
- 检索与工具均无依据 → 不调大模型，返回「未找到相关文档」提示（SDD 13.2）

红线：只经 MCP 工具取业务数据；禁绕过 RAG 直接调大模型；禁无依据生成。
"""
import asyncio
import time

from src.agents.employee_agent import _common
from src.agents.employee_agent.prompts import PROMPT_AFTER_SALES
from src.agents.state import AgentState
from src.llm.confidence import evaluate
from src.utils import citation
from src.utils.logger import get_logger

logger = get_logger("agent")

_TOP_K = 5


async def gather(state: AgentState, user_id: int | None = None) -> dict:
    """收集证据（同步部分，同步 / 流式共用）：RAG + 工单检索 +（如需）券查询。

    返回 {prompt, sections, results, tool_records, refs, canned}：
    - sections：生成 prompt 的资料分节（已含工单/券数据）
    - canned：无依据时的兜底话术（None 表示可以生成）
    - refs：最终 reference_list（文档 + 工单，与 run 的 _finish 一致）
    """
    query = state["user_query"]
    user_role = state["user_role"]
    endpoint = state["endpoint"]

    # 1. 并行：RAG + 工单检索 +（如需）券查询
    coupon_id = _common.extract_coupon_id(query)
    start_ticket = time.monotonic()
    start_coupon = time.monotonic()

    async def rag_coro():
        return await _common.do_rag(query, user_role, endpoint, top_k=_TOP_K, user_id=user_id)

    async def ticket_coro():
        return await _common.do_tool("ticket", "search_ticket", {"query": query, "top_k": 3}, user_role, endpoint, user_id=user_id)

    async def coupon_coro():
        return await _common.do_tool("product", "get_coupon", {"coupon_id": coupon_id}, user_role, endpoint, user_id=user_id)

    coros: list = [rag_coro(), ticket_coro()]
    if coupon_id:
        coros.append(coupon_coro())
    outcomes = await asyncio.gather(*coros, return_exceptions=True)

    results, filtered = _common.unwrap_rag(outcomes[0])
    # tools_called 只放摘要；完整数据（生成节点的依据）从原始结果取
    ticket_raw = outcomes[1]
    ticket_record = _common.unwrap_tool(ticket_raw, "ticket", "search_ticket", {"query": query, "top_k": 3}, start_ticket)
    tool_records = [ticket_record]
    ticket_data = ticket_raw.get("data") if isinstance(ticket_raw, dict) and ticket_raw.get("code") == 0 else None
    coupon_data = None
    if coupon_id:
        coupon_raw = outcomes[2]
        coupon_record = _common.unwrap_tool(coupon_raw, "product", "get_coupon", {"coupon_id": coupon_id}, start_coupon)
        tool_records.append(coupon_record)
        coupon_data = coupon_raw.get("data") if isinstance(coupon_raw, dict) and coupon_raw.get("code") == 0 else None

    # 2. 无依据兜底（SDD 13.2）：检索为空 + 工具无数据 → 不调大模型
    ticket_items = ticket_data.get("items", []) if isinstance(ticket_data, dict) else []
    ticket_refs = _build_ticket_refs(ticket_items)
    refs = citation.build_references(results) + ticket_refs
    if not results and not ticket_items and not coupon_data:
        canned = ("无权限访问相关内容，如需协助请联系管理员。"
                  if filtered else "未找到相关文档，建议人工复核。")
        return {"prompt": PROMPT_AFTER_SALES, "sections": [], "results": results,
                "tool_records": tool_records, "refs": refs, "canned": canned}

    # 3. 组装生成分节（引用 + 版本号 + 工单编号在提示词约束内）
    sections = [_common.refs_section(results)]
    if ticket_items:
        lines = [
            f"- {i.get('ticket_id', '')}（{i.get('dispute_type', '')}）："
            f"处理方案 {i.get('solution', '') or '见描述'}"
            for i in ticket_items
        ]
        sections.append("同类历史工单：\n" + "\n".join(lines))
    if coupon_data:
        sections.append(f"券批次信息（JSON）：\n{coupon_data}")

    return {"prompt": PROMPT_AFTER_SALES, "sections": sections, "results": results,
            "tool_records": tool_records, "refs": refs, "canned": None}


async def run(state: AgentState) -> dict:
    """售后纠纷 Agent 入口（总调度调用）。返回 State 的部分更新。"""
    g = await gather(state)
    if g["canned"] is not None:
        return _finish(g["canned"], g["results"], g["tool_records"], 0.0, g["refs"])

    content, err = await _common.generate(state["user_query"], g["prompt"], g["sections"])
    if err is not None:
        logger.error("售后 Agent 生成失败 error_code=%s", err)
        return _finish("系统繁忙，请稍后重试。", g["results"], g["tool_records"], 0.0, g["refs"])

    # 置信度（RAG 路径用三分量公式；<0.4 附「建议人工复核」标签）
    ev = evaluate(g["results"], top_k=_TOP_K) if g["results"] else {"confidence": 0.0}
    answer = content
    if ev["confidence"] < 0.4:
        answer = content + "\n\n（建议人工复核）"
    return _finish(answer, g["results"], g["tool_records"], ev["confidence"], g["refs"])


def _build_ticket_refs(ticket_items: list[dict], max_refs: int = 3) -> list[dict]:
    """工单结果 → reference_list 的工单引用（去重在 citation 内完成；空则不产生卡片）。"""
    return citation.build_ticket_references(ticket_items, max_refs=max_refs)


def _finish(
    answer: str,
    results: list[dict],
    tool_records: list[dict],
    confidence: float,
    refs: list[dict],
) -> dict:
    """组装 State 更新（追加语义字段返回列表即可）。

    refs 由 gather 组装：文档引用在前、工单引用在后（与 CitationCard 渲染顺序一致）；
    券信息不进 reference_list（前端无券卡片类型，只进答案正文）。
    """
    return {
        "answer": answer,
        "retrieval_result": results,
        "tools_called": tool_records,
        "reference_list": refs,
        "confidence": confidence,
    }
