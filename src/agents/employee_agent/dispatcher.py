"""
员工端总调度 Agent（M3-9）

流程：意图识别（3 类 + 其他，LLM 自报置信度）→ 路由 →
    - 意图明确 → 调对应业务 Agent（M3-10~12）
    - 「其他」或路由置信度低于阈值 → 返回「请选择问题类型」让员工手动选（SDD 3.2.2）

路由置信度阈值：Demo 用 settings.confidence_mid（0.4）；SDD 只写「低于阈值」未给数值。

流式入口（2026-09-19，契约见 docs/stream-contract.md）：
    run_employee_agent_stream —— 总调度（同步）→ 业务 Agent 收集证据（同步）→ 流式生成
"""
import json
from typing import AsyncIterator

from langgraph.graph import END, START, StateGraph

from src.agents.employee_agent import (
    _common,
    after_sales_agent,
    ops_agent,
    training_agent,
)
from src.agents.employee_agent.prompts import PROMPT_INTENT_DISPATCHER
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

# 意图 → 业务 Agent 模块（run(state) -> dict 同步入口；gather(state) -> dict 供流式版收集证据）
_AGENT_STUBS = {
    EMPLOYEE_INTENT_AFTER_SALES: after_sales_agent,
    EMPLOYEE_INTENT_OPERATION: ops_agent,
    EMPLOYEE_INTENT_TRAINING: training_agent,
}

# 手动选择时的类型列表（返回给员工端 UI）
_SELECTABLE_TYPES = [EMPLOYEE_INTENT_AFTER_SALES, EMPLOYEE_INTENT_OPERATION, EMPLOYEE_INTENT_TRAINING]

_SELECT_TYPE_ANSWER = "请选择问题类型：售后纠纷 / 运营规则 / 新人培训"

_TOP_K = 5  # 与业务 Agent 的检索 top_k 一致（done.state 与同步版对齐）


async def recognize_intent(state: AgentState) -> dict:
    """意图识别（DeepSeek JSON mode）：{"intent": ..., "confidence": 0-1}。

    路由置信度放 context（追加语义），带显式 type 标记与对话历史区分：
    {"type": "route_confidence", "confidence": float}。
    TODO(生产)：context 需限制最大轮数（如保留最近 10 条），Demo 阶段不裁剪。
    """
    content, err = chat_completion(
        [{"role": "user", "content": PROMPT_INTENT_DISPATCHER.format(
            query=state["user_query"], user_role=state["user_role"],
        )}],
        json_mode=True,
        temperature=0.1,
    )
    if err is not None:
        logger.error("总调度意图识别 LLM 失败 error_code=%s", err)
        return {"intent": _OTHER, "context": [{"type": "route_confidence", "confidence": 0.0}]}

    try:
        data = json.loads(content)
        intent = str(data.get("intent", _OTHER))
        confidence = float(data.get("confidence", 0.0))
    except (json.JSONDecodeError, AttributeError, TypeError, ValueError) as e:
        logger.warning("总调度意图 JSON 解析失败: %s", e)
        return {"intent": _OTHER, "context": [{"type": "route_confidence", "confidence": 0.0}]}

    return {"intent": intent, "context": [{"type": "route_confidence", "confidence": confidence}]}


def _get_route_confidence(state: AgentState) -> float:
    """取意图识别存入 context 的路由置信度（最后一条 route_confidence）。"""
    for item in reversed(state.get("context", [])):
        if item.get("type") == "route_confidence":
            return float(item.get("confidence", 0.0))
    return 0.0


def _need_manual_select(intent: str, confidence: float) -> bool:
    """路由失败判定：其他 / 非法意图 / 置信度低于阈值。"""
    return intent == _OTHER or intent not in _AGENT_STUBS or confidence < settings.confidence_mid


async def route_node(state: AgentState) -> dict:
    """路由：置信度低 / 其他 / 非法意图 → 请选择问题类型；否则调业务 Agent。"""
    intent = state.get("intent", "")
    confidence = _get_route_confidence(state)

    if _need_manual_select(intent, confidence):
        logger.info("总调度路由置信度低（intent=%s conf=%.2f），返回手动选择", intent, confidence)
        return {"target_agent": "", "answer": _SELECT_TYPE_ANSWER}

    stub = _AGENT_STUBS[intent]
    update = await stub.run(state)
    logger.info("总调度路由 intent=%s conf=%.2f → %s", intent, confidence, intent)
    return {"target_agent": intent, **update}


_builder = StateGraph(AgentState)
_builder.add_node("recognize_intent", recognize_intent)
_builder.add_node("route", route_node)
_builder.add_edge(START, "recognize_intent")
_builder.add_edge("recognize_intent", "route")
_builder.add_edge("route", END)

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
) -> dict:
    """总调度入口（C 的 M4-5 前半段调用；步 8 后扩展为 run_employee_agent）。

    返回最终 AgentState（含 intent / target_agent / answer / need_human）。
    """
    initial = _build_initial_state(user_query, user_role, session_id, endpoint)
    final = await graph.ainvoke(initial)
    logger.info("employee_dispatch session_id=%s intent=%s target=%s", session_id, final.get("intent"), final.get("target_agent"))
    return final


async def run_employee_agent_stream(
    user_query: str,
    *,
    user_role: str,
    session_id: str,
    endpoint: str = "employee",
) -> AsyncIterator[dict]:
    """员工端总调度流式入口（契约见 docs/stream-contract.md）。

    只流式「最终生成」：意图识别（同步）→ 路由（同步）→ 业务 Agent 收集证据
    （同步，复用各 Agent 的 gather）→ 流式生成。节点顺序与 dispatch 图一致，
    同一输入的 done.state 与 dispatch 返回一致（answer 文本因 LLM 随机性不同）。

    ⚠️ 本函数手动复刻 dispatch 图的节点顺序（recognize_intent → route →
    业务 Agent gather → 生成 → 置信度）；改动本文件图定义（_builder）的边
    或业务 Agent 的证据收集流程时，必须同步更新本函数。

    事件序列：
        成功：status* → token* → done（done 有且仅有一个，最后）
        异常：status* → token* → error（error 有且仅有一个，最后；已吐 token 保留）
    """
    state = _build_initial_state(user_query, user_role, session_id, endpoint)

    try:
        # 1. 意图识别（同步）
        yield {"type": "status", "stage": "intent", "message": "正在理解您的问题…"}
        state = _common.apply_update(state, await recognize_intent(state))
        intent = state.get("intent", "")
        confidence = _get_route_confidence(state)

        # 2. 路由：低置信 / 其他 → 请选择问题类型（兜底话术整段输出）
        if _need_manual_select(intent, confidence):
            logger.info("流式总调度路由置信度低（intent=%s conf=%.2f）", intent, confidence)
            state = _common.apply_update(state, {"target_agent": "", "answer": _SELECT_TYPE_ANSWER})
            yield {"type": "token", "content": _SELECT_TYPE_ANSWER}
            yield {"type": "done", "state": state}
            return

        # 3. 业务 Agent 收集证据（同步）
        yield {"type": "status", "stage": "retrieve", "message": "正在检索知识库…"}
        agent = _AGENT_STUBS[intent]
        gathered = await agent.gather(state)

        if gathered["canned"] is not None:
            state = _common.apply_update(state, {
                "target_agent": intent,
                "answer": gathered["canned"],
                "retrieval_result": gathered["results"],
                "tools_called": gathered["tool_records"],
                "reference_list": gathered["refs"],
            })
            yield {"type": "token", "content": gathered["canned"]}
            yield {"type": "done", "state": state}
            return

        # 4. 流式生成
        yield {"type": "status", "stage": "generate", "message": "正在组织回答…"}
        messages = _common.build_messages(state["user_query"], gathered["prompt"], gathered["sections"])
        full_answer = ""
        async for token in chat_completion_stream(messages):
            full_answer += token
            yield {"type": "token", "content": token}
        if not full_answer.strip():
            # 空流（LLM 未产出内容）：有检索结果时返回摘要兜底，否则系统繁忙
            logger.warning("员工端流式生成为空内容，走兜底话术")
            if gathered["results"]:
                top = gathered["results"][0].get("content", "")
                fallback = "根据检索到的资料，以下内容供参考：\n\n" + top[:300]
                conf_val = evaluate(gathered["results"], top_k=_TOP_K).get("confidence", 0.3)
            else:
                fallback = "系统繁忙，请稍后重试。"
                conf_val = 0.0
            state = _common.apply_update(state, {
                "target_agent": intent,
                "answer": fallback,
                "retrieval_result": gathered["results"],
                "tools_called": gathered["tool_records"],
                "reference_list": gathered["refs"],
                "confidence": conf_val,
            })
            yield {"type": "token", "content": fallback}
            yield {"type": "done", "state": state}
            return

        # 5. 置信度（<0.4 附「建议人工复核」标签；标签作为追加 token 保持流式拼接）
        ev = evaluate(gathered["results"], top_k=_TOP_K) if gathered["results"] else {"confidence": 0.0}
        if ev["confidence"] < 0.4:
            label = "\n\n（建议人工复核）"
            full_answer += label
            yield {"type": "token", "content": label}

        state = _common.apply_update(state, {
            "target_agent": intent,
            "answer": full_answer,
            "retrieval_result": gathered["results"],
            "tools_called": gathered["tool_records"],
            "reference_list": gathered["refs"],
            "confidence": ev["confidence"],
        })
        yield {"type": "done", "state": state}
    except LLMError as e:
        # 生成中途出错：已吐 token 保留，error 事件结束（不发 done）
        logger.error("员工端流式调用失败 error_code=%s: %s", e.code, e)
        yield {"type": "error", "code": e.code, "message": "系统繁忙，请稍后重试"}
    except Exception as e:  # 防御：未预期异常也转 error 事件，不让流裸崩
        logger.error("员工端流式未预期异常: %s", e)
        yield {"type": "error", "code": CODE_LLM_ERROR, "message": f"系统内部错误: {type(e).__name__}"}
