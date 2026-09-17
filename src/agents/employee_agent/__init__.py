"""员工端 Agent（M3-9 总调度；M3-10~12 业务 Agent 步 8 实现）。

对外入口（两种 import 路径等价，handler.py 是对外别名）：
    from src.agents.employee_agent import dispatch
    from src.agents.employee_agent.handler import dispatch
"""
from .dispatcher import dispatch

__all__ = ["dispatch"]
