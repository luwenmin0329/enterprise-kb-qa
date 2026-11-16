"""
LangGraph State 统一结构（M3-7）

对应文档：SDD 7.6 / 14.5「统一State」——13 个字段，勿增删、勿改名。

冻结说明：字段定稿后由 A 通知 B/C 冻结（第 6 轮前）；
冻结后任何改动必须三方确认（公共接口冻结原则）。

设计约定（Annotated 修正，见 CLAUDE.md「已知需要修正」表）：
- SDD 14.5 的纯 TypedDict 在多节点写入时，后写节点会整体覆盖先写节点的值。
  追加语义的列表字段用 Annotated[List, operator.add] 声明 reducer，
  多节点分别写入时自动合并为「追加」而非「覆盖」。
- 追加语义字段：context / tools_called / retrieval_result / reference_list
- 覆盖语义字段（intent / target_agent / answer / confidence / need_human
  及标量输入 user_query 等）保持普通类型，后写覆盖前写。
- tools_called 为结构化记录（方案 B，B/C 已确认）：每项对应一次 MCP 工具调用，
  字段见类内注释。

注意：本文件只定义 State，不 import 任何 LangGraph 图构建相关模块。
"""
import operator
from typing import Annotated, Dict, List, TypedDict


class AgentState(TypedDict):
    """双端统一 Agent State（SDD 7.6 / 14.5）。"""

    # ── 输入 ──
    user_query: str                          # 用户提问
    user_role: str                           # 用户角色（constants.py 的 ROLE_* 简称）
    session_id: str                          # 会话ID
    endpoint: str                            # 所属端：consumer / employee（constants.py 的 ENDPOINT_*）
    context: Annotated[List[Dict], operator.add]  # 多轮对话上下文（追加）

    # ── 中间状态 ──
    intent: str                              # 意图分类（覆盖）
    target_agent: str                        # 目标业务Agent（覆盖）
    # 已调用工具（追加）。每个 Dict 对应一次 MCP 工具调用，多节点各自 add，
    # 由 reducer 合并为「追加」而非「覆盖」。Dict 至少包含字段：
    #   tool: str          工具名
    #   args: Dict         调用入参
    #   result_count: int  返回结果条数
    #   duration_ms: int   调用耗时
    #   success: bool      调用是否成功
    #   error_code: int|None  失败时的错误码（成功为 None）
    tools_called: Annotated[List[Dict], operator.add]
    retrieval_result: Annotated[List[Dict], operator.add]  # 检索结果（追加）

    # ── 输出 ──
    answer: str                              # 生成回答（覆盖）
    reference_list: Annotated[List[Dict], operator.add]   # 引用来源列表（追加）
    confidence: float                        # 置信度 0-1（覆盖）
    need_human: bool                         # 是否转人工（覆盖）


# Annotated[List, operator.add] 的字段名（追加语义字段），供 reducer 复刻复用：
# 流式版手动执行节点（不走 graph.ainvoke）时，用它复刻 LangGraph 的合并语义，
# 见 consumer_agent/handler.py 的 _apply_update 与 employee_agent/_common.py 的 apply_update。
# ⚠️ 冻结字段如有调整（新增/移除 Annotated 字段），必须同步更新本元组。
APPEND_FIELDS: tuple[str, ...] = ("context", "tools_called", "retrieval_result", "reference_list")
