# -*- coding: utf-8 -*-
"""临时：构建 faiss 向量索引（文档入库）"""
import os
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
sys.path.insert(0, ".")

from src.config.settings import settings, BASE_DIR
from src.rag.loader import load_directory
from src.rag.pipeline import ingest_documents
from src.rag.vector_store import VectorStore

docs = load_directory(str(BASE_DIR / "data/raw/confluence"))
print("加载文档:", len(docs))
if not docs:
    print("无文档，退出")
    sys.exit(1)

store = ingest_documents(docs)
print("编码入库 chunks:", store.size())
store.save(str(BASE_DIR / settings.vector_store_path))
print("索引已保存到:", BASE_DIR / settings.vector_store_path)
