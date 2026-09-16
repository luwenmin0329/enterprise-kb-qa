# -*- coding: utf-8 -*-
"""非功能测试·冒烟级（SDD 12.6：性能/并发）
目标：问答响应 < 30 秒（SDD 2.6.1 Demo 端到端）；10 并发用户响应时间不显著上升。
说明：Demo 内存引擎不含大模型/检索，本测试为基线冒烟，接入 Agent 后需重测真实链路。
"""
import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from src.api.main import app

_PAYLOAD = {"query": "客户收到商品破损怎么赔付", "user_role": "客服", "session_id": "perf_sess"}


def test_chat_latency_smoke():
    """串行 10 次员工问答：单次耗时 < 3s，总耗时 < 30s（SDD 2.6.1）"""
    with TestClient(app) as client:
        times = []
        for _ in range(10):
            t0 = time.perf_counter()
            res = client.post("/api/employee/chat", json=_PAYLOAD)
            times.append(time.perf_counter() - t0)
            assert res.status_code == 200
            assert res.json()["code"] == 0
    assert max(times) < 3.0, f"单次响应超时: max={max(times):.2f}s"
    assert sum(times) < 30.0, f"总耗时超限: {sum(times):.2f}s"


def test_concurrent_chat_smoke():
    """10 并发（5 线程 × 2 请求）冒烟：全部成功（SDD 2.6.2 并发 10）"""
    def _one(_):
        with TestClient(app) as c:
            res = c.post("/api/employee/chat", json=_PAYLOAD)
            return res.status_code, res.json().get("code")

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(_one, range(10)))

    assert all(status == 200 and code == 0 for status, code in results), \
        f"并发请求存在失败: {results}"
