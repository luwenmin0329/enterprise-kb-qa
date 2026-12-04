# -*- coding: utf-8 -*-
"""多业务 Agent 并行调度与异步并发非阻塞测试。

覆盖：
1. 多标签意图识别（intents: list[str]）→ asyncio.gather 并行调用多个业务 Agent → 汇总节点合并并统一生成
2. 流式版本 run_employee_agent_stream 多意图并行收集 + 流式汇总
3. 部分 Agent 无权限/无依据 + 部分有依据时的合并策略；全部无依据时不调 LLM
4. src.llm.chat_completion 基于 AsyncOpenAI / 异步 client 非阻塞并发与主备降级
5. _common.do_rag 通过 asyncio.to_thread 在工作线程执行 hybrid_retrieve，不阻塞事件循环
"""
import asyncio
import json
import threading
import time
from types import SimpleNamespace

import pytest

from src.agents.employee_agent import _common, dispatcher
from src.llm import DeepSeekClient, LLMTimeoutError, chat_completion


@pytest.mark.asyncio
async def test_multi_intent_dispatch_parallel_and_synthesize(monkeypatch):
    """多意图同时命中售后纠纷 + 运营规则：并行 gather，汇总合并工具/引用，仅调一次汇总生成。"""
    llm_calls = []

    async def fake_chat(messages, json_mode=False, temperature=0.1, **kwargs):
        llm_calls.append({"json_mode": json_mode, "messages": messages})
        if json_mode:
            return json.dumps({"intents": ["售后纠纷", "运营规则"], "confidence": 0.92}, ensure_ascii=False), None
        return "综合答复：破损按《商品破损赔付SOP》v4.1 处理；券 CP2026006 不可叠加。", None

    monkeypatch.setattr("src.llm.chat_completion", fake_chat)
    monkeypatch.setattr("src.agents.employee_agent.dispatcher.chat_completion", fake_chat)

    result = await dispatcher.dispatch(
        "客户收到商品破损怎么赔付？另外 CP2026006 这张券为什么不能叠加？",
        user_role="管理员",
        session_id="sess_multi_1",
    )

    assert result["intent"] == "售后纠纷、运营规则"
    assert result["target_agent"] == "售后纠纷、运营规则"
    # 意图识别 1 次 + 汇总统一生成 1 次 = 2 次（不重复调用各业务 Agent 的生成）
    assert len(llm_calls) == 2
    assert llm_calls[0]["json_mode"] is True
    assert llm_calls[1]["json_mode"] is False

    # 工具调用同时包含售后（ticket / get_coupon）和运营（get_coupon / get_coupon_stats）
    tool_actions = {(t["tool"], t["args"].get("action")) for t in result["tools_called"]}
    assert ("ticket", "search_ticket") in tool_actions
    assert ("product", "get_coupon") in tool_actions
    assert ("product", "get_coupon_stats") in tool_actions

    # 引用去重合并（含 doc 引用 + 工单引用，无重复 chunk_id/ticket_id）
    refs = result["reference_list"]
    doc_keys = [r.get("chunk_id") or r.get("doc_id") for r in refs if "doc_id" in r]
    ticket_keys = [r.get("ticket_id") for r in refs if "ticket_id" in r]
    assert len(doc_keys) == len(set(doc_keys))
    assert len(ticket_keys) == len(set(ticket_keys))
    assert "综合答复" in result["answer"]


@pytest.mark.asyncio
async def test_multi_intent_gather_runs_concurrently(monkeypatch):
    """验证 dispatcher 使用 asyncio.gather 并行执行多个业务 Agent 的 gather(state)。"""
    async def fake_chat(messages, json_mode=False, temperature=0.1, **kwargs):
        if json_mode:
            return json.dumps({"intents": ["售后纠纷", "运营规则", "新人培训"], "confidence": 0.9}, ensure_ascii=False), None
        return "三域协同答复。", None

    async def slow_gather(label: str):
        await asyncio.sleep(0.15)
        return {
            "prompt": f"prompt_{label}",
            "sections": [f"{label}数据：详细内容"],
            "results": [{"chunk_id": f"c_{label}", "doc_id": f"d_{label}", "source": "after_sales_sop", "version": "v1.0", "content": f"内容{label}", "score": 0.8, "vec_score": 0.8}],
            "tool_records": [{"tool": f"tool_{label}", "args": {}, "result_count": 1, "duration_ms": 150, "success": True, "error_code": None}],
            "refs": [{"chunk_id": f"c_{label}", "doc_id": f"d_{label}", "source": "after_sales_sop", "version": "v1.0", "snippet": f"内容{label}"}],
            "canned": None,
        }

    class FakeStub:
        def __init__(self, label: str):
            self.label = label

        async def gather(self, state, user_id=None):
            return await slow_gather(self.label)

    monkeypatch.setattr("src.llm.chat_completion", fake_chat)
    monkeypatch.setattr("src.agents.employee_agent.dispatcher.chat_completion", fake_chat)
    monkeypatch.setattr(
        dispatcher,
        "_AGENT_STUBS",
        {
            "售后纠纷": FakeStub("售后纠纷"),
            "运营规则": FakeStub("运营规则"),
            "新人培训": FakeStub("新人培训"),
        },
    )

    t0 = time.perf_counter()
    result = await dispatcher.dispatch("跨域问题", user_role="管理员", session_id="sess_par")
    elapsed = time.perf_counter() - t0

    assert elapsed < 0.30, f"3 个 0.15s Agent 应并行执行，实际耗时 {elapsed:.3f}s"
    assert result["target_agent"] == "售后纠纷、运营规则、新人培训"
    assert len(result["tools_called"]) == 3
    assert len(result["retrieval_result"]) == 3


@pytest.mark.asyncio
async def test_multi_intent_stream_and_partial_canned(monkeypatch):
    """流式入口多意图：一个 Agent 无权限兜底、另一个有证据时仍整合流式输出。"""
    async def fake_chat(messages, json_mode=False, temperature=0.1, **kwargs):
        assert json_mode is False or json_mode is True
        return json.dumps({"intents": ["售后纠纷", "运营规则"], "confidence": 0.88}, ensure_ascii=False), None

    captured_messages = []

    async def fake_stream(messages, **kwargs):
        captured_messages.append(messages)
        for ch in ["整合", "流式", "回答"]:
            yield ch

    class StubA:
        async def gather(self, state, user_id=None):
            return {
                "prompt": "p_a",
                "sections": ["参考资料：\n[1] 售后条款", "同类历史工单：\n- T1：补发"],
                "results": [{"chunk_id": "c1", "doc_id": "doc004", "source": "after_sales_sop", "version": "v4.1", "content": "售后条款", "score": 0.9, "vec_score": 0.85}],
                "tool_records": [{"tool": "ticket", "args": {"action": "search_ticket"}, "result_count": 1, "duration_ms": 5, "success": True, "error_code": None}],
                "refs": [{"chunk_id": "c1", "doc_id": "doc004", "source": "after_sales_sop", "version": "v4.1", "snippet": "售后条款"}],
                "canned": None,
            }

    class StubB:
        async def gather(self, state, user_id=None):
            return {
                "prompt": "p_b",
                "sections": [],
                "results": [],
                "tool_records": [],
                "refs": [],
                "canned": "无权限访问相关内容，如需协助请联系管理员。",
            }

    monkeypatch.setattr("src.agents.employee_agent.dispatcher.chat_completion", fake_chat)
    monkeypatch.setattr("src.agents.employee_agent.dispatcher.chat_completion_stream", fake_stream)
    monkeypatch.setattr(dispatcher, "_AGENT_STUBS", {"售后纠纷": StubA(), "运营规则": StubB()})

    events = []
    async for ev in dispatcher.run_employee_agent_stream("混合问题", user_role="客服", session_id="sess_stream_multi"):
        events.append(ev)

    tokens = "".join(e["content"] for e in events if e["type"] == "token")
    done = [e for e in events if e["type"] == "done"]
    assert len(done) == 1
    assert "整合流式回答" in tokens
    assert done[0]["state"]["target_agent"] == "售后纠纷、运营规则"
    assert len(captured_messages) == 1
    # 无权限子域提示也透传给汇总 prompt，避免编造
    assert "无权限访问相关内容" in captured_messages[0][1]["content"]


@pytest.mark.asyncio
async def test_multi_intent_all_canned_skips_llm(monkeypatch):
    """全部业务 Agent 均无依据时：不调用汇总生成 LLM，直接返回兜底提示。"""
    gen_calls = 0

    async def fake_chat(messages, json_mode=False, temperature=0.1, **kwargs):
        nonlocal gen_calls
        if json_mode:
            return json.dumps({"intents": ["售后纠纷", "运营规则"], "confidence": 0.85}, ensure_ascii=False), None
        gen_calls += 1
        return "不应调用", None

    class EmptyStub:
        async def gather(self, state, user_id=None):
            return {
                "prompt": "p",
                "sections": [],
                "results": [],
                "tool_records": [],
                "refs": [],
                "canned": "未找到相关文档，建议人工复核。",
            }

    monkeypatch.setattr("src.llm.chat_completion", fake_chat)
    monkeypatch.setattr("src.agents.employee_agent.dispatcher.chat_completion", fake_chat)
    monkeypatch.setattr(dispatcher, "_AGENT_STUBS", {"售后纠纷": EmptyStub(), "运营规则": EmptyStub()})

    result = await dispatcher.dispatch("毫无依据的问题", user_role="客服", session_id="sess_empty_multi")
    assert gen_calls == 0
    assert result["confidence"] == 0.0
    assert "未找到相关文档" in result["answer"]


@pytest.mark.asyncio
async def test_async_chat_completion_non_blocking_and_fallback():
    """验证 chat_completion 异步并发非阻塞及主模型超时切换备选。"""
    class SlowAsyncPrimary:
        model = "deepseek-chat"

        async def chat_completion(self, messages, *, temperature=0.3, max_tokens=2048, json_mode=False):
            await asyncio.sleep(0.15)
            return "ok"

    class UnusedFallback:
        model = "claude-sonnet-5"

        async def chat_completion(self, messages, **kwargs):
            raise AssertionError("主模型成功时不应调用备选")

    t0 = time.perf_counter()
    res = await asyncio.gather(
        chat_completion([{"role": "user", "content": "hi"}], primary=SlowAsyncPrimary(), fallback=UnusedFallback()),
        chat_completion([{"role": "user", "content": "hi2"}], primary=SlowAsyncPrimary(), fallback=UnusedFallback()),
        chat_completion([{"role": "user", "content": "hi3"}], primary=SlowAsyncPrimary(), fallback=UnusedFallback()),
    )
    elapsed = time.perf_counter() - t0
    assert res == [("ok", None), ("ok", None), ("ok", None)]
    assert elapsed < 0.28, f"3 个 0.15s 异步请求应并发完成，实际耗时 {elapsed:.3f}s"

    class TimeoutPrimary:
        model = "deepseek-chat"

        async def chat_completion(self, messages, **kwargs):
            raise LLMTimeoutError("timeout")

    class OkFallback:
        model = "claude-sonnet-5"

        async def chat_completion(self, messages, **kwargs):
            return "fallback-ok"

    content, err = await chat_completion(
        [{"role": "user", "content": "hi"}],
        primary=TimeoutPrimary(),
        fallback=OkFallback(),
    )
    assert (content, err) == ("fallback-ok", None)


@pytest.mark.asyncio
async def test_deepseek_client_uses_async_openai():
    """验证 DeepSeekClient.chat_completion 调用的是 openai.AsyncOpenAI 异步客户端。"""
    client = DeepSeekClient(api_key="test-key", base_url="https://example.com/v1", model="deepseek-chat", timeout=5)
    called = {}

    class FakeCompletions:
        async def create(self, **kwargs):
            called.update(kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))])

    fake_aclient = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    client._aclient = fake_aclient

    out = await client.chat_completion([{"role": "user", "content": "json"}], json_mode=True)
    assert out == '{"ok": true}'
    assert called["response_format"] == {"type": "json_object"}


@pytest.mark.asyncio
async def test_do_rag_runs_hybrid_retrieve_in_thread(monkeypatch):
    """验证 do_rag 将同步 hybrid_retrieve 放入 asyncio.to_thread 执行，不阻塞事件循环。"""
    main_tid = threading.get_ident()
    worker_tids = []

    def fake_retrieve(query, user_role, endpoint, top_k=5):
        worker_tids.append(threading.get_ident())
        time.sleep(0.12)
        return [{"chunk_id": "c1", "content": query, "score": 0.9}], False

    monkeypatch.setattr(_common, "hybrid_retrieve", fake_retrieve)

    t0 = time.perf_counter()
    res = await asyncio.gather(
        _common.do_rag("q1", "客服", "employee"),
        _common.do_rag("q2", "客服", "employee"),
    )
    elapsed = time.perf_counter() - t0

    assert len(res) == 2
    assert all(tid != main_tid for tid in worker_tids), "hybrid_retrieve 应在工作线程而非事件循环线程执行"
    assert elapsed < 0.22, f"两个阻塞 RAG 应通过线程池并发执行，实际耗时 {elapsed:.3f}s"
