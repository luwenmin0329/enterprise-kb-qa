"""新人培训业务 Agent（M3-12）。

空壳（步 7 占位）：步 8 接入 RAG 混合检索 + MCP 工具（Confluence/培训手册），
生成带 reference_list 与文档版本号的回答。
对外接口 run(state) -> dict 保持稳定，步 8 只换实现。
"""
from src.agents.state import AgentState


async def run(state: AgentState) -> dict:
    """占位实现：返回占位回答（步 8 替换）。"""
    return {
        "answer": f"【新人培训 Agent 占位】关于「{state['user_query'][:20]}」的处理方案将在步 8 提供。",
    }
