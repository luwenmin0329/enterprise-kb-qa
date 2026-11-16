"""重排序模块（占位，Demo 不实现）

【已确认】Demo 阶段不实现重排序（2026-09-14，见 claude-read.md 问题 10）：
SDD 3.4 混合检索设计只到「RRF 融合 → 前置过滤 → 取 Top-5」，无重排序步骤，
SDD 14.1 目录中的 reranker.py 仅保留本占位说明。

生产迭代时如需重排序（如 cross-encoder rerank），在本文件实现。
对外接口建议：rerank(query, candidates) -> List[Dict]，不改变 retriever 的契约。
"""
