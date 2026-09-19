"""员工端 Agent 对外入口（兼容 C 的 import 习惯）。

实际实现见 dispatcher.py。用法：
    from src.agents.employee_agent.handler import dispatch
    from src.agents.employee_agent.handler import run_employee_agent_stream
"""
from .dispatcher import dispatch, run_employee_agent_stream

__all__ = ["dispatch", "run_employee_agent_stream"]
