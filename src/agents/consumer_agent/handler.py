"""消费者 Agent 对外入口（M3-8，C 的 M4-4 调用）。

用法：
    from src.agents.consumer_agent.handler import run_consumer_agent
    result = await run_consumer_agent(user_query="我的订单什么时候到",
                                      session_id="sess_001", consumer_id="C1001")

同步版返回最终 AgentState + level 字段（State 无 level 字段，这里补上供前端展示）：
    {answer, intent, confidence, level, need_human, tools_called, retrieval_result, ...}

流式版（2026-09-19，契约见 docs/stream-contract.md）：
    async for event in run_consumer_agent_stream(...):
        # {"type": "status", ...} / {"type": "token", ...} / {"type": "done", ...} / {"type": "error", ...}
    只流式最终生成；意图识别 / 工具 / RAG / 置信度同步执行。
"""
from typing import AsyncIterator

from src.agents.consumer_agent.graph import (
    _PENDING,
    _build_generate_messages,
    complaint_node,
    confidence_node,
    graph,
    identity_check,
    logistics_node,
    presale_node,
    rag_node,
    recognize_intent,
    route_intent,
)
from src.agents.state import APPEND_FIELDS, AgentState
from src.config.constants import CODE_LLM_ERROR, ENDPOINT_CONSUMER, ROLE_CONSUMER
from src.llm import chat_completion_stream
from src.llm.base import LLMError
from src.llm.confidence import confidence_level
from src.utils.logger import get_logger

logger = get_logger("agent")


def _build_initial_state(
    user_query: str,
    session_id: str,
    user_role: str,
    endpoint: str,
) -> AgentState:
    """初始 State：intent 置哨兵 _PENDING（身份校验通过后由意图识别覆盖）。"""
    return {
        "user_query": user_query,
        "user_role": user_role,
        "session_id": session_id,
        "endpoint": endpoint,
        "context": [],
        "intent": _PENDING,
        "target_agent": "",
        "tools_called": [],
        "retrieval_result": [],
        "answer": "",
        "reference_list": [],
        "confidence": 0.0,
        "need_human": False,
    }


def _apply_update(state: dict, update: dict) -> dict:
    """手动合并节点更新：追加语义字段拼接、覆盖语义字段直接覆盖（等价于图内的 reducer）。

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


def _finalize(state: dict) -> dict:
    """done 事件的 state：补 level（与同步版返回一致）。"""
    final = dict(state)
    final["level"] = confidence_level(float(final.get("confidence") or 0.0))
    return final


async def run_consumer_agent(
    user_query: str,
    *,
    session_id: str,
    consumer_id: str,
    user_role: str = ROLE_CONSUMER,
    endpoint: str = ENDPOINT_CONSUMER,
    user_id: int | None = None,
) -> dict:
    """消费者 Agent 入口。

    consumer_id：订单归属校验的身份（图内身份校验节点 + 订单工具归属校验都靠它）；
    user_id：可选，越权日志用（Demo 阶段可缺省）。
    """
    initial = _build_initial_state(user_query, session_id, user_role, endpoint)
    final = await graph.ainvoke(
        initial,
        config={"configurable": {"consumer_id": consumer_id, "user_id": user_id}},
    )
    # 补 level（State 已冻结，没有该字段；前端展示用）
    final["level"] = confidence_level(float(final.get("confidence") or 0.0))
    logger.info(
        "consumer_qa session_id=%s intent=%s need_human=%s confidence=%s",
        session_id, final.get("intent"), final.get("need_human"), final.get("confidence"),
    )
    return final


async def run_consumer_agent_stream(
    user_query: str,
    *,
    session_id: str,
    consumer_id: str,
    user_role: str = ROLE_CONSUMER,
    endpoint: str = ENDPOINT_CONSUMER,
    user_id: int | None = None,
) -> AsyncIterator[dict]:
    """消费者 Agent 流式入口（契约见 docs/stream-contract.md）。

    只流式「最终生成」；意图识别 / 工具 / RAG / 置信度同步执行。
    LangGraph 的 ainvoke 一次返回最终 state、不支持中途 yield token，
    所以这里手动逐步执行节点——复用 graph.py 的节点函数，节点顺序与图完全一致，
    同一输入的 done.state 与同步版返回一致。

    ⚠️ 本函数手动复刻 graph.py 的节点顺序（identity_check → recognize_intent →
    分支 → presale/logistics/rag/complaint → generate → confidence）；
    改动 graph.py 的边时必须同步更新本函数。

    事件序列：
        成功：status* → token* → done（done 有且仅有一个，最后）
        异常：status* → token* → error（error 有且仅有一个，最后；已吐 token 保留）
    """
    state = _build_initial_state(user_query, session_id, user_role, endpoint)
    config = {"configurable": {"consumer_id": consumer_id, "user_id": user_id}}

    try:
        # 1. 身份校验（图内首个节点）
        state = _apply_update(state, await identity_check(state, config))
        if state["intent"] == "":
            yield {"type": "token", "content": state["answer"]}
            yield {"type": "done", "state": _finalize(state)}
            return

        # 2. 意图识别（同步，不流式）
        yield {"type": "status", "stage": "intent", "message": "正在理解您的问题…"}
        state = _apply_update(state, await recognize_intent(state))
        branch = route_intent(state)

        # 3. 分支：投诉 → 转人工（兜底话术整段输出，不调大模型）
        if branch == "complaint":
            state = _apply_update(state, await complaint_node(state))
            yield {"type": "token", "content": state["answer"]}
            yield {"type": "done", "state": _finalize(state)}
            return

        # 4. 售前/物流 → 工具；退换货/价保 → RAG（均同步）
        if branch in ("presale", "logistics"):
            yield {"type": "status", "stage": "tool", "message": "正在查询业务数据…"}
            node = presale_node if branch == "presale" else logistics_node
            state = _apply_update(state, await node(state, config))
        else:  # rag
            yield {"type": "status", "stage": "retrieve", "message": "正在检索知识库…"}
            state = _apply_update(state, await rag_node(state, config))

        # 5. 生成：与图同序——先做「跳过生成」判断（兜底话术/已转人工），再生成，再置信度
        messages = _build_generate_messages(state)
        if messages is None:
            # 兜底话术（反问/转人工/没找到/无权限）→ 单个 token 事件整段输出
            state = _apply_update(state, await confidence_node(state))
            yield {"type": "token", "content": state["answer"]}
            yield {"type": "done", "state": _finalize(state)}
            return

        yield {"type": "status", "stage": "generate", "message": "正在组织回答…"}
        full_answer = ""
        async for token in chat_completion_stream(messages):
            full_answer += token
            yield {"type": "token", "content": token}
        if not full_answer.strip():
            # 空流（LLM 未产出内容）：不重试（已流过一次），与同步版兜底对齐
            logger.warning("消费者流式生成为空内容，走兜底话术")
            fallback = "系统繁忙，请稍后重试，或为您转接人工客服～"
            state = _apply_update(state, {"answer": fallback, "need_human": True})
            yield {"type": "token", "content": fallback}
            yield {"type": "done", "state": _finalize(state)}
            return
        state = _apply_update(state, {"answer": full_answer})
        state = _apply_update(state, await confidence_node(state))

        yield {"type": "done", "state": _finalize(state)}
    except LLMError as e:
        # 生成中途出错：已吐 token 保留，error 事件结束（不发 done）
        logger.error("消费者流式调用失败 error_code=%s: %s", e.code, e)
        yield {"type": "error", "code": e.code, "message": "系统繁忙，请稍后重试"}
    except Exception as e:  # 防御：未预期异常也转 error 事件，不让流裸崩
        logger.error("消费者流式未预期异常: %s", e)
        yield {"type": "error", "code": CODE_LLM_ERROR, "message": f"系统内部错误: {type(e).__name__}"}
