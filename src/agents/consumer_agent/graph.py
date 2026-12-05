"""
消费者 Agent 图（M3-8）

流程：身份校验 → 意图识别 → 条件分支 → 工具调用 / RAG 检索 → 生成回答 → 置信度 → 输出
- 售前 → 商品工具；物流 → 订单工具（带 consumer_id）；退换货 / 价保 → RAG；投诉 → 直接转人工
- 红线：投诉不生成答案；工具 / 检索数据是生成的唯一依据（禁无依据生成、
  禁绕过 RAG 直接调大模型）；订单工具必须带 consumer_id（归属校验在 B 侧）

State 使用（已冻结，字段不变）：
- consumer_id / user_id 不在 State 里：经 graph.invoke 的 config["configurable"] 传入，
  节点函数声明 config: RunnableConfig 即可读到
- context（List[Dict] 追加语义）承载流程中间信息，条目带显式 type 标记，与对话历史区分：
    {"type": "intent_params", "product_id": "...", "order_id": "..."}  意图识别参数
    {"type": "tool_result", "tool": "...", "data": {...}}              工具完整返回（生成节点依据）
  TODO(生产)：context 需限制最大轮数（如保留最近 10 条），Demo 阶段不裁剪
- tools_called 每项在「至少包含」契约上追加 result 字段：只放 3~5 字段的关键摘要
  （避免日志/记录撑爆），完整结果见 context 的 tool_result
"""
import asyncio
import json
import time

from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableConfig

from src.agents.consumer_agent import prompts, tools
from src.agents.state import AgentState
from src.config.constants import (
    CODE_NOT_FOUND,
    CODE_PARAM_ERROR,
    CODE_PERMISSION_DENIED,
    CONSUMER_INTENT_COMPLAINT,
    CONSUMER_INTENT_LOGISTICS,
    CONSUMER_INTENT_PRESALE,
    CONSUMER_INTENT_PRICE_PROTECTION,
    CONSUMER_INTENT_RETURN,
)
from src.llm import chat_completion
from src.llm.confidence import evaluate
from src.permissions.consumer_auth import verify_consumer_id
from src.rag.retriever import hybrid_retrieve
from src.utils.logger import get_logger

logger = get_logger("agent")

# 身份校验通过前的 intent 哨兵值（初始 State 用它，校验通过后由意图识别覆盖）
_PENDING = "pending"

_VALID_INTENTS = {
    CONSUMER_INTENT_PRESALE,
    CONSUMER_INTENT_LOGISTICS,
    CONSUMER_INTENT_RETURN,
    CONSUMER_INTENT_PRICE_PROTECTION,
    CONSUMER_INTENT_COMPLAINT,
}

_RAG_INTENTS = {CONSUMER_INTENT_RETURN, CONSUMER_INTENT_PRICE_PROTECTION}


def _user_id_from_config(config: RunnableConfig | None) -> int | None:
    return (config or {}).get("configurable", {}).get("user_id")


# ── 节点 ──

async def identity_check(state: AgentState, config: RunnableConfig) -> dict:
    """身份校验：consumer_id 从 config 读取（State 无此字段，已冻结）。

    校验失败直接置兜底话术并结束（intent 清空作为结束标记）。
    """
    consumer_id = (config or {}).get("configurable", {}).get("consumer_id", "")
    if not verify_consumer_id(consumer_id):
        logger.warning("消费者身份校验失败: consumer_id=%r", consumer_id)
        return {"intent": "", "answer": "身份校验失败，请重新登录后再咨询～", "need_human": False}
    return {}


async def recognize_intent(state: AgentState) -> dict:
    """意图识别（DeepSeek JSON mode，5 类 + params）。

    LLM 失败或结果非法 → 走投诉分支转人工兜底（不瞎猜意图）。
    """
    query = state["user_query"]
    content, err = await chat_completion(
        [{"role": "user", "content": prompts.PROMPT_INTENT_CONSUMER.format(query=query)}],
        json_mode=True,
        temperature=0.1,
    )
    if err is not None:
        logger.error("意图识别 LLM 失败 error_code=%s，转人工兜底", err)
        return {"intent": CONSUMER_INTENT_COMPLAINT, "context": [{"type": "intent_params", "product_id": "", "keyword": "", "order_id": ""}]}

    try:
        data = json.loads(content)
        intent = str(data.get("intent", ""))
        params = data.get("params") or {}
    except (json.JSONDecodeError, AttributeError) as e:
        logger.warning("意图识别 JSON 解析失败: %s，转人工兜底", e)
        return {"intent": CONSUMER_INTENT_COMPLAINT, "context": [{"type": "intent_params", "product_id": "", "keyword": "", "order_id": ""}]}

    if intent not in _VALID_INTENTS:
        logger.warning("意图识别结果非法: %r，转人工兜底", intent)
        intent = CONSUMER_INTENT_COMPLAINT
        params = {}
    # 显式 type 标记，避免与 context 里的对话历史混淆
    return {"intent": intent, "context": [{
        "type": "intent_params",
        "product_id": str(params.get("product_id") or ""),
        "keyword": str(params.get("keyword") or ""),
        "order_id": str(params.get("order_id") or ""),
    }]}


def _get_intent_params(state: AgentState) -> dict:
    """取意图识别存入 context 的参数（最后一条 type=intent_params 的条目）。"""
    for item in reversed(state.get("context", [])):
        if item.get("type") == "intent_params":
            return item
    return {}


def _get_tool_result(state: AgentState) -> dict | None:
    """取工具完整返回（context 里最后一条 type=tool_result，生成节点的依据）。"""
    for item in reversed(state.get("context", [])):
        if item.get("type") == "tool_result":
            return item.get("data")
    return None


def _summarize_tool_result(tool: str, data: dict | None) -> dict | None:
    """tools_called.result 只留关键摘要（3~5 字段），避免记录/日志撑爆。"""
    if not isinstance(data, dict):
        return None
    if tool == "product":
        return {k: data.get(k) for k in ("product_id", "name", "sizes", "colors", "price") if k in data}
    if tool == "order":
        return {k: data.get(k) for k in ("order_id", "status", "logistics") if k in data}
    return {k: data[k] for k in list(data.keys())[:5]}


def _is_empty_result(data) -> bool:
    """工具成功但无有效数据（None / 空 dict / 空 list）。"""
    return not data if isinstance(data, (dict, list)) else data is None


def _build_tool_record(tool: str, args: dict, result: dict, start: float) -> dict:
    """组装 tools_called 记录（冻结契约的 6 字段 + result 关键摘要）。"""
    success = result.get("code") == 0
    data = result.get("data")
    return {
        "tool": tool,
        "args": args,
        "result_count": len(data) if isinstance(data, (list, dict)) else 0,
        "duration_ms": int((time.monotonic() - start) * 1000),
        "success": success,
        "error_code": result.get("code") if not success else None,
        "result": _summarize_tool_result(tool, data) if success else None,
    }


async def presale_node(state: AgentState, config: RunnableConfig) -> dict:
    """售前：商品信息查询。

    优先级：product_id（精确查 get_product）→ keyword（search_product 搜 top-3，
    全部候选进工具数据供生成节点呈现/提示选择）→ 都没有 → 反问（不调工具）。
    """
    params = _get_intent_params(state)
    product_id = str(params.get("product_id") or "")
    keyword = str(params.get("keyword") or "")
    user_role = state["user_role"]
    endpoint = state["endpoint"]

    if not product_id and not keyword:
        # 编号和名称都没有 → 反问，不调工具（tools_called 为空，置信度节点保持 0.0）
        return {"answer": "方便提供一下商品编号或商品名称吗？"}

    start = time.monotonic()
    if product_id:
        result = await tools.query_product(
            product_id, user_role=user_role, user_id=_user_id_from_config(config), endpoint=endpoint,
        )
        entry = _build_tool_record("product", {"action": "get_product", "product_id": product_id}, result, start)
    else:
        result = await tools.query_product_by_keyword(keyword, user_role)
        entry = _build_tool_record("product", {"action": "search_product", "keyword": keyword, "top_k": 3}, result, start)
        # 搜索类结果：result_count 用 total 命中数（dict 键数无意义，影响置信度 0.9/0.3 判定）
        if isinstance(result.get("data"), dict) and "total" in result["data"]:
            entry["result_count"] = int(result["data"]["total"])

    if result["code"] != 0:
        if result["code"] == CODE_PARAM_ERROR:
            return {"tools_called": [entry], "answer": "方便提供一下商品编号或商品名称吗？"}
        return {"tools_called": [entry], "answer": "数据源暂时无法访问，为您转接人工客服～", "need_human": True}
    data = result.get("data")
    # 搜索零命中（total=0，dict 真值但无商品）或空数据 → 「没找到」话术，
    # 不转人工（置信度节点按 success + result_count=0 给 0.3）
    search_miss = isinstance(data, dict) and "total" in data and data.get("total", 0) == 0
    if search_miss or _is_empty_result(data):
        return {"tools_called": [entry], "answer": "亲，没有查到相关商品，方便换个商品名称试试吗？"}
    # 完整结果单独存 context（生成节点依据）；tools_called 里只有摘要
    return {"tools_called": [entry], "context": [{"type": "tool_result", "tool": "product", "data": data}]}


async def logistics_node(state: AgentState, config: RunnableConfig) -> dict:
    """物流：调订单工具（consumer_id 必传，B 侧校验归属）。"""
    params = _get_intent_params(state)
    order_id = str(params.get("order_id") or "")
    consumer_id = (config or {}).get("configurable", {}).get("consumer_id", "")
    start = time.monotonic()
    result = await tools.query_order_logistics(
        order_id,
        consumer_id=consumer_id,
        user_role=state["user_role"],
        user_id=_user_id_from_config(config),
        endpoint=state["endpoint"],
    )
    args = {"action": "get_logistics", "order_id": order_id, "consumer_id": consumer_id}
    entry = _build_tool_record("order", args, result, start)
    if result["code"] != 0:
        if result["code"] == CODE_PARAM_ERROR:
            # 缺订单号 → 反问补充信息（conf 由置信度节点给 0.3，不转人工）
            return {"tools_called": [entry], "answer": "亲，方便提供一下订单号吗？我帮您查物流～"}
        if result["code"] == CODE_NOT_FOUND:
            # 订单不存在 → 反问核对（conf 0.3，不转人工）
            return {"tools_called": [entry], "answer": "亲，没有查到这笔订单，请核对订单号后再试～"}
        if result["code"] == CODE_PERMISSION_DENIED:
            # 越权（订单不属于该消费者）→ 提示确认账号 + 转人工（conf 0.2）
            return {"tools_called": [entry], "answer": "暂时无法查询该订单，请确认账号信息后重试。", "need_human": True}
        return {"tools_called": [entry], "answer": "数据源暂时无法访问，为您转接人工客服～", "need_human": True}
    if _is_empty_result(result.get("data")):
        # 成功但查无数据 → 「没找到」话术，不转人工
        return {"tools_called": [entry], "answer": "亲，没有查到这笔订单的物流信息，方便再确认下订单号吗？"}
    # 完整结果单独存 context（生成节点依据）；tools_called 里只有摘要
    return {"tools_called": [entry], "context": [{"type": "tool_result", "tool": "order", "data": result["data"]}]}


async def rag_node(state: AgentState, config: RunnableConfig) -> dict:
    """退换货 / 价保：RAG 混合检索（消费者端数据隔离，放入线程池避免阻塞事件循环）。

    user_id 从 config 读取（越权日志用，State 已冻结无此字段）。
    检索为空 → 兜底话术 + 转人工（与权限导致的空结果话术区分）。
    """
    results, filtered = await asyncio.to_thread(
        hybrid_retrieve,
        state["user_query"], state["user_role"], state["endpoint"], top_k=5,
        user_id=_user_id_from_config(config),
    )
    if not results:
        if filtered:
            return {"retrieval_result": [], "answer": "抱歉，相关内容暂时无访问权限，为您转接人工客服～", "need_human": True}
        return {"retrieval_result": [], "answer": "抱歉，暂时没有查到相关资料，为您转接人工客服～", "need_human": True}
    return {"retrieval_result": results}


async def complaint_node(state: AgentState) -> dict:
    """投诉纠纷：直接转人工，不生成答案（红线）。"""
    return {
        "need_human": True,
        "answer": "您的诉求我们非常重视，已为您转接人工客服，请稍候～",
    }


def _build_generate_messages(state: AgentState) -> list[dict] | None:
    """生成节点的 prompt 组装（同步 / 流式共用）。

    已有兜底话术 / 已转人工时返回 None（调用方跳过生成）；
    否则返回 [system, user] 消息列表——检索片段 / 工具数据是唯一依据（红线）。
    """
    if state.get("need_human") or state.get("answer"):
        return None
    query = state["user_query"]

    if state.get("retrieval_result"):  # RAG 路径：检索片段是唯一依据
        refs = "\n\n".join(
            f"[{i}] {c['content']}" for i, c in enumerate(state["retrieval_result"][:3], 1)
        )
        user_msg = f"用户问题：{query}\n\n请仅根据以下资料回答：\n{refs}"
    else:  # 工具路径（售前 / 物流）：context 里的工具完整结果是唯一依据
        tool_result = _get_tool_result(state)
        user_msg = (
            f"用户问题：{query}\n\n工具查询结果（JSON）：\n"
            f"{json.dumps(tool_result, ensure_ascii=False)}"
        )
    return [
        {"role": "system", "content": prompts.PROMPT_CONSUMER_SYSTEM},
        {"role": "user", "content": user_msg},
    ]


async def generate_node(state: AgentState) -> dict:
    """生成回答：只依据检索片段或工具数据（禁无依据生成）。

    已有兜底话术 / 已转人工时跳过（prompt 组装返回 None）。
    """
    messages = _build_generate_messages(state)
    if messages is None:
        return {}
    content, err = await chat_completion(messages)
    if err is None and content and content.strip():
        return {"answer": content}
    if err is None:
        # 空 completion（content 空/纯空白）不算调用异常，重试 1 次（与员工端一致）
        logger.warning("生成返回空内容，重试 1 次")
        await asyncio.sleep(0.5)
        content, err = await chat_completion(messages)
        if err is None and content and content.strip():
            return {"answer": content}
    logger.error("生成回答 LLM 失败 error_code=%s", err)
    return {"answer": "系统繁忙，请稍后重试，或为您转接人工客服～", "need_human": True}


async def confidence_node(state: AgentState) -> dict:
    """置信度（SDD 3.4.5）。

    - 工具路径（售前/物流）：SDD 置信度公式是检索语义的，未定义工具路径置信度，
      以下为 Demo 约定（2026-09-16 确认，按 error_code 细分）：
        成功 + result_count > 0     → 0.9（数据来自 MCP 事实数据）
        成功 + result_count = 0     → 0.3（「没找到」话术，不转人工）
        1001 缺参数（反问补充信息） → 0.3（反问≠低置信，不转人工）
        5002 数据不存在（反问核对） → 0.3（不转人工）
        1003 越权 / 其他失败        → 0.2（转人工）
    - RAG 路径：evaluate() 三分量公式，<0.4 → need_human=True（转人工）
    - 投诉 / 身份失败：跳过（保持 0.0）
    """
    if state.get("tools_called"):
        last = state["tools_called"][-1]
        if last.get("success") and last.get("result_count", 0) > 0:
            return {"confidence": 0.9}
        if last.get("success") or last.get("error_code") in (CODE_PARAM_ERROR, CODE_NOT_FOUND):
            return {"confidence": 0.3}
        return {"confidence": 0.2}
    if state.get("need_human"):
        return {}
    if state.get("retrieval_result"):
        ev = evaluate(state["retrieval_result"], top_k=5)
        out = {"confidence": ev["confidence"]}
        if ev["confidence"] < 0.4:
            logger.info("消费者端低置信度 conf=%.3f，转人工", ev["confidence"])
            return {**out, "need_human": True}
        return out
    return {}


# ── 路由 ──

def route_after_identity(state: AgentState) -> str:
    """身份校验失败（intent 被清空）→ 结束；通过 → 意图识别。"""
    return END if state.get("intent") == "" else "recognize_intent"


def route_intent(state: AgentState) -> str:
    """按意图分支。"""
    intent = state.get("intent", "")
    if intent == CONSUMER_INTENT_COMPLAINT:
        return "complaint"
    if intent == CONSUMER_INTENT_PRESALE:
        return "presale"
    if intent == CONSUMER_INTENT_LOGISTICS:
        return "logistics"
    return "rag"  # 退换货 / 价保


def route_after_rag(state: AgentState) -> str:
    """检索有结果 → 生成；为空（已有兜底话术）→ 结束。"""
    return "generate" if state.get("retrieval_result") else END


# ── 图组装 ──

_builder = StateGraph(AgentState)
_builder.add_node("identity_check", identity_check)
_builder.add_node("recognize_intent", recognize_intent)
_builder.add_node("presale", presale_node)
_builder.add_node("logistics", logistics_node)
_builder.add_node("rag", rag_node)
_builder.add_node("complaint", complaint_node)
_builder.add_node("generate", generate_node)
_builder.add_node("confidence", confidence_node)

_builder.add_edge(START, "identity_check")
_builder.add_conditional_edges(
    "identity_check", route_after_identity,
    {"recognize_intent": "recognize_intent", END: END},
)
_builder.add_conditional_edges(
    "recognize_intent", route_intent,
    {"presale": "presale", "logistics": "logistics", "rag": "rag", "complaint": "complaint"},
)
# 工具节点 → 生成：失败/空结果时节点已置兜底话术（answer），生成节点会跳过；
# 统一进 confidence 节点落 0.9 / 0.3 / 0.2 的工具路径置信度
_builder.add_edge("presale", "generate")
_builder.add_edge("logistics", "generate")
_builder.add_conditional_edges("rag", route_after_rag, {"generate": "generate", END: END})
_builder.add_edge("complaint", "confidence")
_builder.add_edge("generate", "confidence")
_builder.add_edge("confidence", END)

graph = _builder.compile()
