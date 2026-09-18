import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.config.settings import settings


@pytest.fixture(scope="module")
def client():
    """FastAPI TestClient（统一返回格式校验见各用例）"""
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _force_demo_engine():
    """全量测试默认走 demo_engine 规则实现（回归基线）。

    2026-09-16：.env 已配 USE_REAL_AGENT=true（A 联调约定），若测试跟着走 Agent，
    无 DeepSeek key 时消费者问答全转人工、员工问答全降级"请选择"，原规则行为用例全挂。
    因此测试环境强制 use_real_agent=False；Agent 路由链路由 tests/test_api/test_agent_router.py
    单独覆盖（显式置 True + fake LLM）。
    """
    original = settings.use_real_agent
    settings.use_real_agent = False
    yield
    settings.use_real_agent = original
