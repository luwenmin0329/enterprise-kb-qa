# -*- coding: utf-8 -*-
"""
M5-4 MCP 工具异常测试（SDD 12.4）

负责人：B
依赖：M2-7（工具基类）+ M2-8~M2-11（四类工具）+ M3-13（注册表/统一入口）
运行：./venv/bin/python scripts/test_m5_4_mcp_errors.py
框架：unittest（标准库，无需安装 pytest，符合「先不装依赖」约束）

覆盖（SDD 12.4 三项 + 异常体系完整性）：
  ① Confluence 工具超时 → 3002 + "数据源暂时无法访问，请稍后重试" + 调用日志入库
  ② 工单工具空结果     → code=0 + total=0 + "未找到同类案例"（不抛异常、不编造）
  ③ 商品工具参数错误   → 1001 参数校验失败
  扩展：未知工具 3001 / 缺 user_role 1001 / 越权 1003 + unauthorized_log /
       内部异常不暴露底层堆栈 3001 / 数据不存在 5002 / 成功调用写日志 / 枚举与范围校验

数据隔离：测试使用临时 SQLite（不污染 data/zhida.db），
         替换 src.db.session 的懒加载单例引擎/会话工厂后建表。
"""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import src.db.session as db_session
from src.config.constants import ROLE_ADMIN, ROLE_CONSUMER, ROLE_SERVICE
from src.db.models import Base, ToolCallLog, UnauthorizedLog
from src.db.session import get_db
from src.mcp_tools.base_tool import BaseTool
from src.mcp_tools.confluence_tool import ConfluenceTool
from src.mcp_tools.registry import TOOL_REGISTRY, call_tool


def run(coro):
    return asyncio.run(coro)


class _TimeoutConfluence(ConfluenceTool):
    """模拟数据源超时的 Confluence 工具（timeout 0.01s，_run 内 sleep 0.3s）。"""

    timeout = 0.01

    async def _run(self, **kwargs):
        await asyncio.sleep(0.3)
        return {"total": 0, "items": [], "message": "ok"}


class _CrashTool(BaseTool):
    """模拟内部异常的临时工具（验证不暴露底层堆栈，SDD 13.1）。"""

    tool_name = "crash_probe"
    description = "内部异常探针（测试用）"
    input_schema = {"type": "object", "properties": {}, "required": []}

    async def _run(self, **kwargs):
        raise RuntimeError("secret-internal-detail-xyz")


class M5_4MCPErrorTest(unittest.TestCase):
    """M5-4 MCP 工具异常测试套件。"""

    @classmethod
    def setUpClass(cls):
        # 临时 SQLite 隔离：替换 session 单例引擎/会话工厂，再建表
        cls._tmpdir = tempfile.TemporaryDirectory()
        tmp_db = os.path.join(cls._tmpdir.name, "test_m5_4.db")
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        eng = create_engine(
            f"sqlite+pysqlite:///{tmp_db}", future=True,
            connect_args={"check_same_thread": False},
        )
        db_session._engine = eng
        db_session._session_factory = sessionmaker(
            bind=eng, autoflush=False, expire_on_commit=False,
        )
        Base.metadata.create_all(eng)

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def _log_count(self, **kw) -> int:
        with get_db() as db:
            return db.query(ToolCallLog).filter_by(**kw).count()

    # ── SDD 12.4 ① Confluence 工具超时 ──

    def test_confluence_timeout(self):
        orig = TOOL_REGISTRY["confluence"]
        TOOL_REGISTRY["confluence"] = _TimeoutConfluence()
        try:
            res = run(call_tool(
                "confluence", user_role=ROLE_ADMIN,
                action="search_document", query="退货",
            ))
        finally:
            TOOL_REGISTRY["confluence"] = orig

        self.assertEqual(res["code"], 3002)
        self.assertEqual(res["message"], "数据源暂时无法访问，请稍后重试")
        self.assertIsNone(res["data"])
        # 超时调用日志入库（success=False, error_code=3002）
        self.assertGreater(
            self._log_count(tool_name="confluence", success=False, error_code=3002), 0,
        )

    # ── SDD 12.4 ② 工单工具返回空 ──

    def test_ticket_empty_result(self):
        res = run(call_tool(
            "ticket", user_role=ROLE_ADMIN,
            action="search_ticket", query="zzzz不存在的词",
        ))
        self.assertEqual(res["code"], 0)  # 空结果属正常业务路径，不抛异常
        self.assertEqual(res["data"]["total"], 0)
        self.assertEqual(res["data"]["message"], "未找到同类案例")  # 不编造
        self.assertEqual(res["data"]["items"], [])

    # ── SDD 12.4 ③ 商品工具参数错误 ──

    def test_product_param_error(self):
        res = run(call_tool("product", user_role=ROLE_SERVICE, action="get_product"))
        self.assertEqual(res["code"], 1001)
        self.assertIn("参数错误", res["message"])
        self.assertIn("product_id", res["message"])

    # ── 扩展：未知工具 → 3001 ──

    def test_unknown_tool(self):
        res = run(call_tool("no_such_tool", user_role=ROLE_ADMIN))
        self.assertEqual(res["code"], 3001)
        self.assertIn("未知工具", res["message"])

    # ── 扩展：缺 user_role → 1001 ──

    def test_missing_user_role(self):
        res = run(call_tool("confluence", action="list_documents"))
        self.assertEqual(res["code"], 1001)
        self.assertIn("user_role", res["message"])

    # ── 扩展：越权（客服取敏感工单）→ 1003 + unauthorized_log ──

    def test_permission_denied_sensitive_ticket(self):
        from src.mcp_tools._data import load_tickets

        sid = next(t["ticket_id"] for t in load_tickets() if t.get("is_sensitive"))
        before = self._log_count(tool_name="ticket", success=False, error_code=1003)
        res = run(call_tool(
            "ticket", user_role=ROLE_SERVICE, user_id=2,
            action="get_ticket", ticket_id=sid,
        ))
        self.assertEqual(res["code"], 1003)
        self.assertIsNone(res["data"])
        # 越权调用日志 + 越权审计日志均入库（SDD 8.4）
        self.assertGreater(
            self._log_count(tool_name="ticket", success=False, error_code=1003), before,
        )
        with get_db() as db:
            self.assertGreater(
                db.query(UnauthorizedLog).filter_by(user_role=ROLE_SERVICE).count(), 0,
            )

    # ── 扩展：越权（客服查商品资料）→ 1003 ──

    def test_permission_denied_product(self):
        res = run(call_tool(
            "product", user_role=ROLE_SERVICE,
            action="get_product", product_id="P0001",
        ))
        self.assertEqual(res["code"], 1003)

    # ── 扩展：内部异常不暴露底层堆栈（SDD 13.1）→ 3001 ──

    def test_internal_error_hidden(self):
        TOOL_REGISTRY["crash_probe"] = _CrashTool()
        try:
            res = run(call_tool("crash_probe", user_role=ROLE_ADMIN))
        finally:
            TOOL_REGISTRY.pop("crash_probe", None)

        self.assertEqual(res["code"], 3001)
        self.assertNotIn("secret-internal-detail-xyz", res["message"])  # 不暴露堆栈
        self.assertIn("调用失败", res["message"])

    # ── 扩展：数据不存在 → 5002 ──

    def test_not_found_doc(self):
        res = run(call_tool(
            "confluence", user_role=ROLE_ADMIN,
            action="get_document", doc_id="doc_9999",
        ))
        self.assertEqual(res["code"], 5002)
        self.assertIn("不存在", res["message"])

    # ── 扩展：成功调用写调用日志（success=True）──

    def test_success_call_log(self):
        before = self._log_count(tool_name="product", success=True)
        res = run(call_tool(
            "product", user_role=ROLE_CONSUMER,
            action="get_product", product_id="P0001",
        ))
        self.assertEqual(res["code"], 0)
        self.assertGreater(
            self._log_count(tool_name="product", success=True), before,
        )

    # ── 扩展：action 枚举越界 → 1001 ──

    def test_invalid_action_enum(self):
        res = run(call_tool("ticket", user_role=ROLE_ADMIN, action="hack_action"))
        self.assertEqual(res["code"], 1001)
        self.assertIn("action", res["message"])

    # ── 扩展：top_k 超范围 → 1001 ──

    def test_topk_out_of_range(self):
        res = run(call_tool(
            "confluence", user_role=ROLE_ADMIN,
            action="search_document", query="退货", top_k=999,
        ))
        self.assertEqual(res["code"], 1001)
        self.assertIn("top_k", res["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
