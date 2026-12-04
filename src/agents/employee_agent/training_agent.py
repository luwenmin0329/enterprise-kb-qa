"""新人培训业务 Agent（M3-12）。

只用 RAG 检索（培训手册，endpoint=employee）：
- 权限：新人 + 管理员可读培训手册，越权内容由 retriever 前置过滤剔除（防单层失效，
  B 的 Confluence 工具侧还有二次校验）
- 通俗化解读：少堆专业术语，拆成可执行步骤（提示词约束）
- 只输出培训资料权限范围内的内容

生成约束：
- 置信度 <0.4 → 答案附「（建议人工复核）」标签
- 检索为空 → 不调大模型，返回「未找到相关文档」提示（SDD 13.2）

红线：禁绕过 RAG 直接调大模型；禁无依据生成。
"""
from src.agents.employee_agent import _common
from src.agents.employee_agent.prompts import PROMPT_TRAINING
from src.agents.state import AgentState
from src.llm.confidence import evaluate
from src.utils import citation
from src.utils.logger import get_logger

logger = get_logger("agent")

_TOP_K = 5


async def gather(state: AgentState, user_id: int | None = None) -> dict:
    """收集证据（同步部分，同步 / 流式共用）：仅 RAG 检索（本 Agent 不调 MCP 工具）。

    返回 {prompt, sections, results, tool_records, refs, canned}：
    - canned：无依据时的兜底话术（None 表示可以生成）
    """
    query = state["user_query"]
    user_role = state["user_role"]
    endpoint = state["endpoint"]

    results, filtered = await _common.do_rag(query, user_role, endpoint, top_k=_TOP_K, user_id=user_id)
    if not results:
        canned = ("无权限访问相关内容，如需协助请联系带教或管理员。"
                  if filtered else "未找到相关培训资料，建议查阅培训手册或请教带教。")
        return {"prompt": PROMPT_TRAINING, "sections": [], "results": [],
                "tool_records": [], "refs": [], "canned": canned}

    return {"prompt": PROMPT_TRAINING, "sections": [_common.refs_section(results)],
            "results": results, "tool_records": [], "refs": citation.build_references(results), "canned": None}


async def run(state: AgentState) -> dict:
    """新人培训 Agent 入口（总调度调用）。返回 State 的部分更新。"""
    g = await gather(state)
    if g["canned"] is not None:
        return _finish(g["canned"], g["results"], 0.0, g["refs"])

    content, err = await _common.generate(state["user_query"], g["prompt"], g["sections"])
    if err is not None:
        logger.error("培训 Agent 生成失败 error_code=%s", err)
        return _finish("系统繁忙，请稍后重试。", g["results"], 0.0, g["refs"])

    # 置信度（<0.4 附「建议人工复核」标签）
    ev = evaluate(g["results"], top_k=_TOP_K)
    answer = content if ev["confidence"] >= 0.4 else content + "\n\n（建议人工复核）"
    return _finish(answer, g["results"], ev["confidence"], g["refs"])


def _finish(answer: str, results: list[dict], confidence: float, refs: list[dict]) -> dict:
    """组装 State 更新（追加语义字段返回列表即可）。"""
    return {
        "answer": answer,
        "retrieval_result": results,
        "tools_called": [],
        "reference_list": refs,
        "confidence": confidence,
    }
