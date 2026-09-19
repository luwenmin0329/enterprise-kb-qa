"""消费者端 Agent（M3-8）：AI 客服。

对外入口：from src.agents.consumer_agent import run_consumer_agent（C 的 M4-4 调用）
流式入口：run_consumer_agent_stream（契约见 docs/stream-contract.md）
图定义：graph.py；提示词：prompts.py；工具封装：tools.py
"""
from .handler import run_consumer_agent, run_consumer_agent_stream

__all__ = ["run_consumer_agent", "run_consumer_agent_stream"]
