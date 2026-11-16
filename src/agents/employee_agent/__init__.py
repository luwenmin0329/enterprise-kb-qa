"""员工端 Agent（M3-9 总调度；M3-10~12 业务 Agent 步 8 实现）。

对外入口（两种 import 路径等价，handler.py 是对外别名）：
    from src.agents.employee_agent import dispatch
    from src.agents.employee_agent.handler import dispatch
流式入口：run_employee_agent_stream（契约见 docs/stream-contract.md）
"""
from .dispatcher import dispatch, run_employee_agent_stream

__all__ = ["dispatch", "run_employee_agent_stream"]
