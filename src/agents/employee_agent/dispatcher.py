"""
员工端总调度 Agent（M3-9；支持多意图并行调度与汇总生成）

流程：多标签意图识别（3 类 + 其他，LLM 自报置信度）→ 条件路由 →
    - 仅「其他」/ 无有效意图 / 路由置信度低于阈值 → 返回「请选择问题类型」让员工手动选（SDD 3.2.2）
    - 命中 1 个或多个有效业务意图 → asyncio.gather 并行调用对应业务 Agent 的 gather(state)
      → 汇总节点合并检索/工具/引用结果并统一生成答案

路由置信度阈值：Demo 用 settings.confidence_mid（0.4）；SDD 只写「低于阈值」未给数值。

流式入口（2026-09-19，契约见 docs/stream-contract.md）：
    run_employee_agent_stream —— 总调度意图识别 → 并行收集各业务 Agent 证据 → 流式汇总生成
"""
import asyncio
import json
from typing import AsyncIterator

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from src.agents.employee_agent import (
    _common,
    after_sales_agent,
    ops_agent,
    training_agent,
)
from src.agents.employee_agent.prompts import (
    PROMPT_INTENT_DISPATCHER,
    PROMPT_MULTI_AGENT_SYNTHESIS,
)
from src.agents.state import AgentState
from src.config.constants import (
    CODE_LLM_ERROR,
    EMPLOYEE_INTENT_AFTER_SALES,
    EMPLOYEE_INTENT_OPERATION,
    EMPLOYEE_INTENT_TRAINING,
)
from src.config.settings import settings
from src.llm import chat_completion, chat_completion_stream
from src.llm.base import LLMError
from src.llm.confidence import evaluate
from src.utils.logger import get_logger

logger = get_logger("agent")

_OTHER = "其他"


def _user_id_from_config(config: RunnableConfig | None) -> int | None:
    """从 LangGraph config 读取数值 user_id（越权日志用；State 已冻结无此字段）。"""
    return (config or {}).get("configurable", {}).get("user_id")

# 意图 → 业务 Agent 模块（gather(state) -> dict 供并行收集证据；run(state) -> dict 单 Agent 同步入口）
_AGENT_STUBS = {
    EMPLOYEE_INTENT_AFTER_SALES: after_sales_agent,
    EMPLOYEE_INTENT_OPERATION: ops_agent,
    EMPLOYEE_INTENT_TRAINING: training_agent,
}

# 手动选择时的类型列表（返回给员工端 UI）
_SELECTABLE_TYPES = [EMPLOYEE_INTENT_AFTER_SALES, EMPLOYEE_INTENT_OPERATION, EMPLOYEE_INTENT_TRAINING]

_SELECT_TYPE_ANSWER = "请选择问题类型：售后纠纷 / 运营规则 / 新人培训"

_TOP_K = 5  # 与业务 Agent 的检索 top_k 一致（done.state 与同步版对齐）


def _normalize_intents(data: dict) -> list[str]:
    """解析并归一化多标签意图列表（兼容新版 intents: list[str] 与旧版 intent: str）。"""
    raw = data.get("intents")
    if isinstance(raw, list):
        candidates = [str(x).strip() for x in raw if str(x).strip()]
    elif isinstance(raw, str) and raw.strip():
        candidates = [raw.strip()]
    elif data.get("intent"):
        candidates = [str(data["intent"]).strip()]
    else:
        candidates = []

    valid: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        if item in _AGENT_STUBS and item not in seen:
            valid.append(item)
            seen.add(item)

    if valid:
        return valid
    return [candidates[0]] if candidates else [_OTHER]


async def recognize_intent(state: AgentState) -> dict:
    """多标签意图识别（DeepSeek JSON mode）：{"intents": [...], "confidence": 0-1}。

    意图列表与路由置信度放 context（追加语义），带显式 type 标记与对话历史区分：
    {"type": "route_intents", "intents": list[str], "confidence": float}。
    state["intent"] 用「、」拼接保留字符串语义（单意图与原版完全一致）。
    TODO(生产)：context 需限制最大轮数（如保留最近 10 条），Demo 阶段不裁剪。
    """
    content, err = await chat_completion(
        [{"role": "user", "content": PROMPT_INTENT_DISPATCHER.format(
            query=state["user_query"], user_role=state["user_role"],
        )}],
        json_mode=True,
        temperature=0.1,
    )
    if err is not None:
        logger.error("总调度意图识别 LLM 失败 error_code=%s", err)
        return {
            "intent": _OTHER,
            "context": [{"type": "route_intents", "intents": [_OTHER], "confidence": 0.0}],
        }

    try:
        data = json.loads(content)
        intents = _normalize_intents(data)
        confidence = float(data.get("confidence", 0.0))
    except (json.JSONDecodeError, AttributeError, TypeError, ValueError) as e:
        logger.warning("总调度意图 JSON 解析失败: %s", e)
        return {
            "intent": _OTHER,
            "context": [{"type": "route_intents", "intents": [_OTHER], "confidence": 0.0}],
        }

    return {
        "intent": "、".join(intents),
        "context": [{"type": "route_intents", "intents": intents, "confidence": confidence}],
    }


def _get_route_info(state: AgentState) -> tuple[list[str], float]:
    """取意图识别存入 context 的意图列表与路由置信度（兼容旧 route_confidence 条目）。"""
    for item in reversed(state.get("context", [])):
        if item.get("type") == "route_intents":
            intents = [str(x) for x in item.get("intents", []) if str(x)]
            return intents, float(item.get("confidence", 0.0))
        if item.get("type") == "route_confidence":
            intent = state.get("intent", "")
            intents = [i for i in intent.split("、") if i] if intent else []
            return intents, float(item.get("confidence", 0.0))
    return [], 0.0


def _get_route_confidence(state: AgentState) -> float:
    """取路由置信度（保留旧函数签名兼容）。"""
    _, confidence = _get_route_info(state)
    return confidence


def _need_manual_select(intents: list[str] | str, confidence: float) -> bool:
    """路由失败判定：无有效业务意图（全为其他/非法）或置信度低于阈值。"""
    intent_list = [intents] if isinstance(intents, str) else list(intents)
    valid = [i for i in intent_list if i in _AGENT_STUBS]
    return not valid or confidence < settings.confidence_mid


def _route_after_intent(state: AgentState) -> str:
    """条件路由：置信度低或无有效意图 → manual_select；否则 → gather_agents。"""
    intents, confidence = _get_route_info(state)
    return "manual_select" if _need_manual_select(intents, confidence) else "gather_agents"


async def manual_select_node(state: AgentState) -> dict:
    """低置信 / 无有效意图兜底节点：返回手动选择提示。"""
    intents, confidence = _get_route_info(state)
    logger.info("总调度路由置信度低（intents=%s conf=%.2f），返回手动选择", intents, confidence)
    return {"target_agent": "", "answer": _SELECT_TYPE_ANSWER}


def _dedupe_results(results_lists: list[list[dict]]) -> list[dict]:
    """合并多 Agent 的 RAG 检索片段，按 chunk_id 去重并按 RRF 分降序排列。"""
    best_by_key: dict[str, dict] = {}
    order: list[str] = []
    for results in results_lists:
        for chunk in results:
            key = str(chunk.get("chunk_id") or "")
            if not key:
                key = f"{chunk.get('doc_id', '')}:{chunk.get('content', '')[:80]}"
            if key not in best_by_key:
                best_by_key[key] = dict(chunk)
                order.append(key)
            else:
                existing = best_by_key[key]
                if float(chunk.get("score", 0.0)) > float(existing.get("score", 0.0)):
                    merged_chunk = {**existing, **chunk}
                    if "vec_score" not in merged_chunk and "vec_score" in existing:
                        merged_chunk["vec_score"] = existing["vec_score"]
                    best_by_key[key] = merged_chunk
                elif "vec_score" not in existing and "vec_score" in chunk:
                    existing["vec_score"] = chunk["vec_score"]

    deduped = [best_by_key[k] for k in order]
    deduped.sort(key=lambda c: float(c.get("score", 0.0)), reverse=True)
    return deduped


def _dedupe_refs(refs_lists: list[list[dict]]) -> list[dict]:
    """合并多 Agent 的引用列表：文档引用去重在前，工单引用去重在后。"""
    doc_refs: list[dict] = []
    ticket_refs: list[dict] = []
    seen_docs: set[str] = set()
    seen_tickets: set[str] = set()

    for refs in refs_lists:
        for ref in refs:
            if "doc_id" in ref:
                key = str(ref.get("chunk_id") or ref.get("doc_id") or "")
                if key and key not in seen_docs:
                    seen_docs.add(key)
                    doc_refs.append(ref)
            else:
                tid = str(ref.get("ticket_id") or "")
                if tid and tid not in seen_tickets:
                    seen_tickets.add(tid)
                    ticket_refs.append(ref)
    return doc_refs + ticket_refs


def _merge_gathered(intents: list[str], gathered_list: list[dict]) -> dict:
    """合并单/多个业务 Agent 的 gather(state) 结果。"""
    target_agent = "、".join(intents)
    if len(intents) == 1:
        g = gathered_list[0]
        return {
            "target_agent": target_agent,
            "prompt": g["prompt"],
            "sections": g["sections"],
            "results": g["results"],
            "tool_records": g["tool_records"],
            "refs": g["refs"],
            "canned": g["canned"],
        }

    merged_results = _dedupe_results([g.get("results", []) for g in gathered_list])
    merged_tools = [rec for g in gathered_list for rec in g.get("tool_records", [])]
    merged_refs = _dedupe_refs([g.get("refs", []) for g in gathered_list])

    usable = [(intent, g) for intent, g in zip(intents, gathered_list) if g.get("canned") is None]
    if not usable:
        unique_canned = list(dict.fromkeys(
            str(g.get("canned")) for g in gathered_list if g.get("canned")
        ))
        if len(unique_canned) == 1:
            merged_canned = unique_canned[0]
        else:
            merged_canned = "\n".join(
                f"【{intent}】{g['canned']}"
                for intent, g in zip(intents, gathered_list)
                if g.get("canned")
            )
        return {
            "target_agent": target_agent,
            "prompt": PROMPT_MULTI_AGENT_SYNTHESIS,
            "sections": [],
            "results": merged_results,
            "tool_records": merged_tools,
            "refs": merged_refs,
            "canned": merged_canned,
        }

    sections: list[str] = []
    if merged_results:
        sections.append(_common.refs_section(merged_results, max_refs=_TOP_K))

    seen_tool_sections: set[str] = set()
    for intent, g in zip(intents, gathered_list):
        if g.get("canned") is not None:
            sections.append(f"【{intent}】{g['canned']}")
            continue
        for sec in g.get("sections", []):
            if not sec or sec.startswith("参考资料："):
                continue
            if sec in seen_tool_sections:
                continue
            seen_tool_sections.add(sec)
            sections.append(f"【{intent}业务数据】\n{sec}")

    return {
        "target_agent": target_agent,
        "prompt": PROMPT_MULTI_AGENT_SYNTHESIS,
        "sections": sections,
        "results": merged_results,
        "tool_records": merged_tools,
        "refs": merged_refs,
        "canned": None,
    }


def _unwrap_agent_gather(intent: str, outcome) -> dict:
    """并行 gather 单个业务 Agent 的异常兜底。"""
    if isinstance(outcome, BaseException):
        logger.error("业务 Agent %s 并行收集异常: %s", intent, outcome)
        return {
            "prompt": "",
            "sections": [],
            "results": [],
            "tool_records": [],
            "refs": [],
            "canned": f"{intent}检索异常，暂未获取到相关依据。",
        }
    return outcome


async def gather_agents_node(state: AgentState, config: RunnableConfig | None = None) -> dict:
    """并行调度节点：用 asyncio.gather 并发调用所有命中业务 Agent 的 gather(state) 并合并结果。

    user_id 从 config 读取，透传给各业务 Agent（RAG 越权日志 / MCP 调用日志用）。
    """
    user_id = _user_id_from_config(config)
    intents, confidence = _get_route_info(state)
    valid_intents = [i for i in intents if i in _AGENT_STUBS]
    outcomes = await asyncio.gather(
        *[_AGENT_STUBS[i].gather(state, user_id=user_id) for i in valid_intents],
        return_exceptions=True,
    )
    gathered_list = [_unwrap_agent_gather(i, out) for i, out in zip(valid_intents, outcomes)]
    merged = _merge_gathered(valid_intents, gathered_list)
    logger.info(
        "总调度并行收集 intents=%s conf=%.2f → results=%d tools=%d",
        valid_intents, confidence, len(merged["results"]), len(merged["tool_records"]),
    )
    return {
        "target_agent": merged["target_agent"],
        "retrieval_result": merged["results"],
        "tools_called": merged["tool_records"],
        "reference_list": merged["refs"],
        "context": [{
            "type": "gathered_merged",
            "prompt": merged["prompt"],
            "sections": merged["sections"],
            "canned": merged["canned"],
        }],
    }


def _get_gathered_merged(state: AgentState) -> dict:
    """从 context 读取汇总后的检索/工具分节与兜底标记。"""
    for item in reversed(state.get("context", [])):
        if item.get("type") == "gathered_merged":
            return item
    return {"prompt": PROMPT_MULTI_AGENT_SYNTHESIS, "sections": [], "canned": "未找到相关文档，建议人工复核。"}


async def synthesize_node(state: AgentState) -> dict:
    """汇总节点：基于各 Agent 合并后的检索/工具结果统一生成答案并计算置信度。"""
    merged = _get_gathered_merged(state)
    if merged.get("canned") is not None:
        return {"answer": merged["canned"], "confidence": 0.0}

    content, err = await _common.generate(state["user_query"], merged["prompt"], merged["sections"])
    if err is not None:
        logger.error("总调度汇总生成失败 error_code=%s", err)
        return {"answer": "系统繁忙，请稍后重试。", "confidence": 0.0}

    results = state.get("retrieval_result", [])
    ev = evaluate(results, top_k=_TOP_K) if results else {"confidence": 0.0}
    answer = content if ev["confidence"] >= 0.4 else content + "\n\n（建议人工复核）"
    return {"answer": answer, "confidence": ev["confidence"]}


_builder = StateGraph(AgentState)
_builder.add_node("recognize_intent", recognize_intent)
_builder.add_node("manual_select", manual_select_node)
_builder.add_node("gather_agents", gather_agents_node)
_builder.add_node("synthesize", synthesize_node)
_builder.add_edge(START, "recognize_intent")
_builder.add_conditional_edges(
    "recognize_intent",
    _route_after_intent,
    {"manual_select": "manual_select", "gather_agents": "gather_agents"},
)
_builder.add_edge("manual_select", END)
_builder.add_edge("gather_agents", "synthesize")
_builder.add_edge("synthesize", END)

graph = _builder.compile()


def _build_initial_state(user_query: str, user_role: str, session_id: str, endpoint: str) -> AgentState:
    """初始 State（同步 dispatch 与流式版共用）。"""
    return {
        "user_query": user_query,
        "user_role": user_role,
        "session_id": session_id,
        "endpoint": endpoint,
        "context": [],
        "intent": "",
        "target_agent": "",
        "tools_called": [],
        "retrieval_result": [],
        "answer": "",
        "reference_list": [],
        "confidence": 0.0,
        "need_human": False,
    }


async def dispatch(
    user_query: str,
    *,
    user_role: str,
    session_id: str,
    endpoint: str = "employee",
    user_id: int | None = None,
) -> dict:
    """总调度入口（C 的 M4-5 前半段调用；支持多意图并行调用与汇总生成）。

    user_id：数值用户 ID（越权日志用，可选），经 config 透传到检索与工具。
    返回最终 AgentState（含 intent / target_agent / answer / need_human）。
    """
    initial = _build_initial_state(user_query, user_role, session_id, endpoint)
    final = await graph.ainvoke(initial, config={"configurable": {"user_id": user_id}})
    logger.info("employee_dispatch session_id=%s intent=%s target=%s", session_id, final.get("intent"), final.get("target_agent"))
    return final


async def run_employee_agent_stream(
    user_query: str,
    *,
    user_role: str,
    session_id: str,
    endpoint: str = "employee",
    user_id: int | None = None,
) -> AsyncIterator[dict]:
    """员工端总调度流式入口（契约见 docs/stream-contract.md）。

    只流式「最终生成」：意图识别 → 条件路由 → 并行收集各业务 Agent 证据
    （复用各 Agent 的 gather）→ 流式汇总生成。节点顺序与 dispatch 图一致，
    同一输入的 done.state 与 dispatch 返回一致（answer 文本因 LLM 随机性不同）。

    user_id：数值用户 ID（越权日志用，可选），经 config 透传到检索与工具。

    ⚠️ 本函数手动复刻 dispatch 图的节点顺序（recognize_intent → manual_select /
    gather_agents → synthesize）；改动本文件图定义（_builder）的边或业务 Agent
    的证据收集流程时，必须同步更新本函数。

    事件序列：
        成功：status* → token* → done（done 有且仅有一个，最后）
        异常：status* → token* → error（error 有且仅有一个，最后；已吐 token 保留）
    """
    state = _build_initial_state(user_query, user_role, session_id, endpoint)
    config = {"configurable": {"user_id": user_id}}

    try:
        # 1. 多标签意图识别
        yield {"type": "status", "stage": "intent", "message": "正在理解您的问题…"}
        state = _common.apply_update(state, await recognize_intent(state))
        intents, confidence = _get_route_info(state)

        # 2. 路由：低置信 / 无有效意图 → 请选择问题类型（兜底话术整段输出）
        if _need_manual_select(intents, confidence):
            state = _common.apply_update(state, await manual_select_node(state))
            yield {"type": "token", "content": state["answer"]}
            yield {"type": "done", "state": state}
            return

        # 3. 并行收集所有命中业务 Agent 的证据（RAG + MCP 工具）
        yield {"type": "status", "stage": "retrieve", "message": "正在检索知识库…"}
        state = _common.apply_update(state, await gather_agents_node(state, config))
        merged = _get_gathered_merged(state)

        if merged.get("canned") is not None:
            state = _common.apply_update(state, {"answer": merged["canned"], "confidence": 0.0})
            yield {"type": "token", "content": merged["canned"]}
            yield {"type": "done", "state": state}
            return

        # 4. 流式汇总生成
        yield {"type": "status", "stage": "generate", "message": "正在组织回答…"}
        messages = _common.build_messages(state["user_query"], merged["prompt"], merged["sections"])
        full_answer = ""
        async for token in chat_completion_stream(messages):
            full_answer += token
            yield {"type": "token", "content": token}

        results = state.get("retrieval_result", [])
        if not full_answer.strip():
            # 空流（LLM 未产出内容）：有检索结果时返回摘要兜底，否则系统繁忙
            logger.warning("员工端流式生成为空内容，走兜底话术")
            if results:
                top = results[0].get("content", "")
                fallback = "根据检索到的资料，以下内容供参考：\n\n" + top[:300]
                conf_val = evaluate(results, top_k=_TOP_K).get("confidence", 0.3)
            else:
                fallback = "系统繁忙，请稍后重试。"
                conf_val = 0.0
            state = _common.apply_update(state, {"answer": fallback, "confidence": conf_val})
            yield {"type": "token", "content": fallback}
            yield {"type": "done", "state": state}
            return

        # 5. 置信度（<0.4 附「建议人工复核」标签；标签作为追加 token 保持流式拼接）
        ev = evaluate(results, top_k=_TOP_K) if results else {"confidence": 0.0}
        if ev["confidence"] < 0.4:
            label = "\n\n（建议人工复核）"
            full_answer += label
            yield {"type": "token", "content": label}

        state = _common.apply_update(state, {"answer": full_answer, "confidence": ev["confidence"]})
        yield {"type": "done", "state": state}
    except LLMError as e:
        # 生成中途出错：已吐 token 保留，error 事件结束（不发 done）
        logger.error("员工端流式调用失败 error_code=%s: %s", e.code, e)
        yield {"type": "error", "code": e.code, "message": "系统繁忙，请稍后重试"}
    except Exception as e:  # 防御：未预期异常也转 error 事件，不让流裸崩
        logger.error("员工端流式未预期异常: %s", e)
        yield {"type": "error", "code": CODE_LLM_ERROR, "message": f"系统内部错误: {type(e).__name__}"}
