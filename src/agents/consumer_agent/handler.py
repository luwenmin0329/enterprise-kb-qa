"""消费者 Agent 对外入口（M3-8，C 的 M4-4 调用）。

用法：
    from src.agents.consumer_agent.handler import run_consumer_agent
    result = await run_consumer_agent(user_query="我的订单什么时候到",
                                      session_id="sess_001", consumer_id="C1001")

返回最终 AgentState + level 字段（State 无 level 字段，这里补上供前端展示）：
    {answer, intent, confidence, level, need_human, tools_called, retrieval_result, ...}
"""
from src.agents.consumer_agent.graph import _PENDING, graph
from src.agents.state import AgentState
from src.config.constants import ENDPOINT_CONSUMER, ROLE_CONSUMER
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
