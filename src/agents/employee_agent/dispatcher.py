"""
员工端总调度 Agent（M3-9）

流程：意图识别（3 类 + 其他，LLM 自报置信度）→ 路由 →
    - 意图明确 → 调对应业务 Agent（M3-10~12，当前空壳）
    - 「其他」或路由置信度低于阈值 → 返回「请选择问题类型」让员工手动选（SDD 3.2.2）

路由置信度阈值：Demo 用 settings.confidence_mid（0.4）；SDD 只写「低于阈值」未给数值。
"""
import json

from langgraph.graph import END, START, StateGraph

from src.agents.employee_agent import (
    after_sales_agent,
    ops_agent,
    training_agent,
)
from src.agents.employee_agent.prompts import PROMPT_INTENT_DISPATCHER
from src.agents.state import AgentState
from src.config.constants import (
    EMPLOYEE_INTENT_AFTER_SALES,
    EMPLOYEE_INTENT_OPERATION,
    EMPLOYEE_INTENT_TRAINING,
)
from src.config.settings import settings
from src.llm import chat_completion
from src.utils.logger import get_logger

logger = get_logger("agent")

_OTHER = "其他"

# 意图 → 业务 Agent 模块（步 8 换真实实现，run(state) -> dict 接口不变）
_AGENT_STUBS = {
    EMPLOYEE_INTENT_AFTER_SALES: after_sales_agent,
    EMPLOYEE_INTENT_OPERATION: ops_agent,
    EMPLOYEE_INTENT_TRAINING: training_agent,
}

# 手动选择时的类型列表（返回给员工端 UI）
_SELECTABLE_TYPES = [EMPLOYEE_INTENT_AFTER_SALES, EMPLOYEE_INTENT_OPERATION, EMPLOYEE_INTENT_TRAINING]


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


async def route_node(state: AgentState) -> dict:
    """路由：置信度低 / 其他 / 非法意图 → 请选择问题类型；否则调业务 Agent。"""
    confidence = 0.0
    for item in reversed(state.get("context", [])):
        if item.get("type") == "route_confidence":
            confidence = float(item.get("confidence", 0.0))
            break
    intent = state.get("intent", "")

    if intent == _OTHER or intent not in _AGENT_STUBS or confidence < settings.confidence_mid:
        logger.info("总调度路由置信度低（intent=%s conf=%.2f），返回手动选择", intent, confidence)
        return {"target_agent": "", "answer": "请选择问题类型：售后纠纷 / 运营规则 / 新人培训"}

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
    initial: AgentState = {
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
    final = await graph.ainvoke(initial)
    logger.info("employee_dispatch session_id=%s intent=%s target=%s", session_id, final.get("intent"), final.get("target_agent"))
    return final
