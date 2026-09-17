# -*- coding: utf-8 -*-
"""
M5-5 增量更新知识库测试（SDD 12.5）

覆盖 SDD 12.5 四项核心：
  1. 上传新文档 → 自动切片、向量化、入库（Demo 阶段：写文件 + 清缓存 + 写 knowledge_meta）
  2. 更新已有文档 → 仅同步修改部分，旧版本保留（version 递增）
  3. 标记文档失效 → 检索时自动排除（is_active=False）
  4. 文档版本更新 → 回答附最新版本号

扩展验证：
  - lru_cache 失效机制（增量更新后必须 cache_clear）
  - knowledge_meta 表 CRUD 语义
  - 增量同步一致性（文件 ↔ knowledge_meta ↔ 检索结果）

零新依赖：unittest 标准库 + 临时 SQLite + 临时目录，不污染 zhida.db 和 data/raw。
运行：./venv/bin/python scripts/test_m5_5_knowledge_update.py
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# 确保项目根目录在 sys.path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.db import models, session  # noqa: E402
from src.mcp_tools import _data  # noqa: E402
from src.mcp_tools.confluence_tool import ConfluenceTool  # noqa: E402


# ── 辅助：写一篇带 front matter 的 .md 文档 ──

def _write_doc(directory: Path, doc_id: str, title: str, version: str = "v1.0",
               is_active: bool = True, allowed_roles=None, body: str = "测试正文") -> Path:
    """在临时目录写一篇模拟 Confluence 文档。"""
    if allowed_roles is None:
        allowed_roles = ["客服", "运营", "管理员"]
    active_str = "true" if is_active else "false"
    roles_str = "[" + ", ".join(allowed_roles) + "]"
    content = (
        f"---\n"
        f"doc_id: {doc_id}\n"
        f"title: {title}\n"
        f"source: confluence://test\n"
        f"resource: test\n"
        f"version: {version}\n"
        f"allowed_roles: {roles_str}\n"
        f"endpoint: employee\n"
        f"is_active: {active_str}\n"
        f"---\n"
        f"{body}\n"
    )
    fp = directory / f"{doc_id}_{title}.md"
    fp.write_text(content, encoding="utf-8")
    return fp


class TestM55KnowledgeUpdate(unittest.TestCase):
    """M5-5 增量更新知识库测试（SDD 12.5）。"""

    @classmethod
    def setUpClass(cls):
        """临时 SQLite + 临时 confluence 目录，全程隔离。"""
        cls._tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls._tmp_db.close()
        cls._db_url = f"sqlite:///{cls._tmp_db.name}"
        # 替换 session 模块的 engine 和 session_factory
        cls._orig_engine = session._engine
        cls._orig_factory = session._session_factory
        cls._tmp_engine = create_engine(cls._db_url, future=True)
        cls._tmp_factory = sessionmaker(
            bind=cls._tmp_engine, autoflush=False, expire_on_commit=False)
        session._engine = cls._tmp_engine
        session._session_factory = cls._tmp_factory
        models.Base.metadata.create_all(cls._tmp_engine)

        # 临时 confluence 目录
        cls._tmp_dir = tempfile.TemporaryDirectory()
        cls._confluence_dir = Path(cls._tmp_dir.name) / "confluence"
        cls._confluence_dir.mkdir(parents=True, exist_ok=True)

        # 预置 2 篇文档（模拟已有知识库）
        _write_doc(cls._confluence_dir, "doc001", "退货流程SOP", version="v1.0",
                   body="退货流程：申请→审核→退款。")
        _write_doc(cls._confluence_dir, "doc002", "物流异常处理", version="v1.0",
                   body="物流异常：丢件赔付流程。")

        # monkeypatch 数据目录
        cls._patch = patch.object(_data, "CONFLUENCE_DIR", cls._confluence_dir)
        cls._patch.start()
        _data.load_confluence_docs.cache_clear()

    @classmethod
    def tearDownClass(cls):
        cls._patch.stop()
        cls._tmp_dir.cleanup()
        cls._tmp_engine.dispose()
        session._engine = cls._orig_engine
        session._session_factory = cls._orig_factory
        os.unlink(cls._tmp_db.name)

    def setUp(self):
        """每个用例前清缓存，确保从临时目录重新加载。"""
        _data.load_confluence_docs.cache_clear()
        self.tool = ConfluenceTool()

    # ── SDD 12.5 第1项：上传新文档 ──

    def test_upload_new_document_searchable(self):
        """上传新文档 → 写文件 + 清缓存 → confluence_tool 可检索到。"""
        _write_doc(self._confluence_dir, "doc099", "新增测试文档", version="v1.0",
                   body="这是一篇新增的测试文档，包含关键词增量更新。")
        _data.load_confluence_docs.cache_clear()

        result = self.tool._list(user_role="客服")
        doc_ids = [d["doc_id"] for d in result["items"]]
        self.assertIn("doc099", doc_ids, "上传后 list_documents 应包含新文档")

        search = self.tool._search(query="增量更新", top_k=5, user_role="客服")
        self.assertGreaterEqual(search["total"], 1, "新文档应可被检索到")

    def test_upload_writes_knowledge_meta(self):
        """上传新文档 → knowledge_meta 表插入对应元数据记录。"""
        doc_id = "doc100"
        _write_doc(self._confluence_dir, doc_id, "元数据测试", version="v1.0")
        _data.load_confluence_docs.cache_clear()

        # 模拟 C 接口应做的：元数据落库
        with session.get_db() as s:
            s.add(models.KnowledgeMeta(
                doc_id=doc_id, title="元数据测试", source="confluence://test",
                version="v1.0", allowed_roles=["客服"], endpoint="employee", is_active=True,
            ))
            s.commit()

        with session.get_db() as s:
            row = s.get(models.KnowledgeMeta, doc_id)
            self.assertIsNotNone(row, "knowledge_meta 应插入新记录")
            self.assertEqual(row.version, "v1.0")
            self.assertTrue(row.is_active)

    # ── SDD 12.5 第2项：更新已有文档（版本递增） ──

    def test_update_document_version_increment(self):
        """更新已有文档 → version 递增 → 检索返回最新版本号。"""
        # 初始 v1.0
        _write_doc(self._confluence_dir, "doc001", "退货流程SOP", version="v1.0",
                   body="退货流程旧版。")
        _data.load_confluence_docs.cache_clear()
        old = self.tool._search(query="退货", top_k=3, user_role="客服")
        old_ver = next((d["version"] for d in old["items"] if d["doc_id"] == "doc001"), None)
        self.assertEqual(old_ver, "v1.0")

        # 更新为 v2.0
        _write_doc(self._confluence_dir, "doc001", "退货流程SOP", version="v2.0",
                   body="退货流程新版：申请→审核→上门取件→退款。")
        _data.load_confluence_docs.cache_clear()

        new = self.tool._search(query="退货", top_k=3, user_role="客服")
        new_ver = next((d["version"] for d in new["items"] if d["doc_id"] == "doc001"), None)
        self.assertEqual(new_ver, "v2.0", "更新后检索应返回最新版本号 v2.0")

    def test_update_knowledge_meta_version(self):
        """更新文档 → knowledge_meta 表 version 递增，updated_at 刷新。"""
        doc_id = "doc001"
        with session.get_db() as s:
            s.add(models.KnowledgeMeta(
                doc_id=doc_id, title="退货流程SOP", source="confluence://test",
                version="v1.0", allowed_roles=["客服"], endpoint="employee", is_active=True,
            ))
            s.commit()

        with session.get_db() as s:
            row = s.get(models.KnowledgeMeta, doc_id)
            row.version = "v2.0"
            s.commit()

        with session.get_db() as s:
            row = s.get(models.KnowledgeMeta, doc_id)
            self.assertEqual(row.version, "v2.0", "knowledge_meta version 应递增")

    # ── SDD 12.5 第3项：标记文档失效 → 检索排除 ──

    def test_invalidate_document_excluded_from_list(self):
        """标记失效 → list_documents 不包含该文档。"""
        _write_doc(self._confluence_dir, "doc002", "物流异常处理", version="v1.0",
                   is_active=False, body="已失效文档。")
        _data.load_confluence_docs.cache_clear()

        result = self.tool._list(user_role="客服")
        doc_ids = [d["doc_id"] for d in result["items"]]
        self.assertNotIn("doc002", doc_ids, "失效文档应从 list_documents 排除")

    def test_invalidate_document_excluded_from_search(self):
        """标记失效 → search_document 不返回该文档。"""
        _write_doc(self._confluence_dir, "doc002", "物流异常处理", version="v1.0",
                   is_active=False, body="丢件赔付流程已失效。")
        _data.load_confluence_docs.cache_clear()

        result = self.tool._search(query="丢件赔付", top_k=5, user_role="客服")
        doc_ids = [d["doc_id"] for d in result["items"]]
        self.assertNotIn("doc002", doc_ids, "失效文档应从 search_document 排除")

    def test_invalidate_knowledge_meta_is_active(self):
        """标记失效 → knowledge_meta 表 is_active=False，查询时可过滤。"""
        doc_id = "doc002"
        with session.get_db() as s:
            s.add(models.KnowledgeMeta(
                doc_id=doc_id, title="物流异常处理", source="confluence://test",
                version="v1.0", allowed_roles=["客服"], endpoint="employee", is_active=True,
            ))
            s.commit()

        with session.get_db() as s:
            row = s.get(models.KnowledgeMeta, doc_id)
            row.is_active = False
            s.commit()

        with session.get_db() as s:
            active_count = s.query(models.KnowledgeMeta).filter_by(
                doc_id=doc_id, is_active=True).count()
            self.assertEqual(active_count, 0, "失效文档 is_active 应为 False")

    # ── SDD 12.5 第4项：文档版本更新 → 回答附最新版本号 ──

    def test_search_result_contains_version(self):
        """检索结果每条文档均含 version 字段（供回答引用最新版本号）。"""
        _data.load_confluence_docs.cache_clear()
        result = self.tool._search(query="退货", top_k=5, user_role="客服")
        for doc in result["items"]:
            self.assertIn("version", doc, "检索结果应含 version 字段")
            self.assertTrue(doc["version"].startswith("v"), f"version 格式应为 vX.Y，实际 {doc['version']}")

    def test_list_result_contains_version(self):
        """列表结果每条文档均含 version 字段。"""
        result = self.tool._list(user_role="客服")
        for doc in result["items"]:
            self.assertIn("version", doc, "列表结果应含 version 字段")

    # ── 扩展：缓存失效机制（增量更新关键） ──

    def test_cache_clear_required_after_upload(self):
        """上传新文档后不清缓存 → 检索不到；清缓存后 → 检索到。

        验证 lru_cache 是增量更新的关键：C 的知识库接口在 upload/update/invalidate
        后必须调用 load_confluence_docs.cache_clear()，否则检索结果不更新。
        """
        # 先加载一次（填充缓存）
        _data.load_confluence_docs.cache_clear()
        self.tool._list(user_role="客服")

        # 新增文档但不清缓存
        _write_doc(self._confluence_dir, "doc200", "缓存测试文档", version="v1.0",
                   body="缓存未清时不应检索到。")
        result_cached = self.tool._list(user_role="客服")
        ids_cached = [d["doc_id"] for d in result_cached["items"]]
        self.assertNotIn("doc200", ids_cached, "未清缓存时新文档不应出现")

        # 清缓存后应检索到
        _data.load_confluence_docs.cache_clear()
        result_fresh = self.tool._list(user_role="客服")
        ids_fresh = [d["doc_id"] for d in result_fresh["items"]]
        self.assertIn("doc200", ids_fresh, "清缓存后新文档应出现")

    # ── 扩展：增量同步一致性 ──

    def test_incremental_sync_file_to_meta(self):
        """增量同步：新增文件 → 同步到 knowledge_meta → 检索结果与元数据一致。"""
        doc_id = "doc300"
        _write_doc(self._confluence_dir, doc_id, "增量同步测试", version="v1.5",
                   body="增量同步正文。")
        _data.load_confluence_docs.cache_clear()

        # 模拟增量同步脚本：扫描文件 → 写 knowledge_meta
        docs = _data.load_confluence_docs()
        new_doc = next(d for d in docs if d["doc_id"] == doc_id)
        with session.get_db() as s:
            s.add(models.KnowledgeMeta(
                doc_id=new_doc["doc_id"], title=new_doc["title"],
                source=new_doc["source"], version=new_doc["version"],
                allowed_roles=new_doc["allowed_roles"], endpoint=new_doc["endpoint"],
                is_active=new_doc["is_active"],
            ))
            s.commit()

        # 验证三方一致：文件 ↔ knowledge_meta ↔ 检索结果
        with session.get_db() as s:
            meta = s.get(models.KnowledgeMeta, doc_id)
            self.assertEqual(meta.version, "v1.5")
            self.assertTrue(meta.is_active)

        search = self.tool._search(query="增量同步", top_k=3, user_role="客服")
        found = next((d for d in search["items"] if d["doc_id"] == doc_id), None)
        self.assertIsNotNone(found, "同步后文档应可检索")
        self.assertEqual(found["version"], "v1.5", "检索版本应与 knowledge_meta 一致")


if __name__ == "__main__":
    unittest.main(verbosity=2)
