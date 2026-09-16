# 联调对接示例：API 层 ↔ A 的 Agent（M4-17 / M4-18）

> 给 C 的对接文档（A 编写，2026-09-16 更新：示例与真实签名对齐）
> 对应代码：`src/agents/consumer_agent/handler.py`、`src/agents/employee_agent/dispatcher.py`
> 两个入口都是 async，FastAPI 路由里直接 `await` 即可。

---

## 0. 入口总览（真实签名）

| 端 | 导入 | 签名 |
|---|---|---|
| 消费者端 | `from src.agents.consumer_agent import run_consumer_agent` | `async def run_consumer_agent(user_query, *, session_id, consumer_id, user_role="消费者", endpoint="consumer", user_id=None) -> dict` |
| 员工端 | `from src.agents.employee_agent import dispatch` | `async def dispatch(user_query, *, user_role, session_id, endpoint="employee") -> dict` |

> 注：计划文档里员工端入口叫 `run_employee_agent`，当前实现名为 `dispatch`。如需改名保持契约一致，告诉 A（一行改动）。

**C 不需要组装 State**：initial_state 的组装（user_query / user_role / session_id / endpoint / context 等）
和图执行都在函数内部完成，C 只需按下面示例传散参数。

---

## 1. 消费者端（M4-17）

### 1.1 C 的路由调用

```python
from src.agents.consumer_agent import run_consumer_agent
from src.api.schemas.chat import ConsumerChatRequest, ConsumerChatResult

async def consumer_chat(req: ConsumerChatRequest) -> ConsumerChatResult:
    result = await run_consumer_agent(
        req.query,
        session_id=req.session_id,
        consumer_id=req.consumer_id,   # ⚠️ 身份校验 + 订单归属校验都靠它
        # user_role / endpoint 有默认值（消费者 / consumer），可不传
        # user_id=当前登录用户ID,       # 可选：越权日志的 user_id，有就传
    )
    return ConsumerChatResult(
        answer=result["answer"],
        confidence=result["confidence"],
        need_human=result["need_human"],
    )
```

### 1.2 consumer_id 的传递（⚠️ 关键）

`consumer_id` **不在 State 里**（State 已冻结），函数内部经 `graph.ainvoke` 的
`config={"configurable": {"consumer_id": ..., "user_id": ...}}` 传给图——
身份校验节点和订单工具归属校验（B 侧二次校验）都从 config 读它。
**C 只需要把 `consumer_id` 作为函数参数传入**，config 封装在函数内部，不用自己拼。

### 1.3 返回 dict → ConsumerChatResult 字段映射

| result 字段 | API 字段 | 说明 |
|---|---|---|
| `result["answer"]` | `answer` | 兜底话术 / 转人工话术 / 生成回答之一 |
| `result["confidence"]` | `confidence` | 0-1；RAG 路径=公式分，工具路径=0.9/0.3/0.2（Demo 约定） |
| `result["need_human"]` | `need_human` | 投诉、工具失败、低置信度 → True |
| `result["level"]` | — | 额外字段（高/中/低），schema 没有，需要展示再让 C 加 |
| `result["intent"]` / `result["retrieval_result"]` / `result["tools_called"]` | — | 中间信息，可写日志 / chat_history |

---

## 2. 员工端（M4-18）

### 2.1 C 的路由调用

```python
from src.agents.employee_agent import dispatch
from src.api.schemas.chat import EmployeeChatRequest, EmployeeChatResult

async def employee_chat(req: EmployeeChatRequest) -> EmployeeChatResult:
    result = await dispatch(
        req.query,
        user_role=req.user_role,     # 客服 / 运营 / 新人 / 管理员（决定 RAG 前置过滤 + MCP 二次校验）
        session_id=req.session_id,
        # endpoint 默认 "employee"，可不传
    )
    return EmployeeChatResult(
        answer=result["answer"],
        reference_list=result["reference_list"],
        confidence=result["confidence"],
        tools_called=[t["tool"] for t in result["tools_called"]],  # ⚠️ List[Dict] → List[str]
        chat_id=...,  # C 侧写 chat_history 后自增生成（SDD 4.1.5）
    )
```

### 2.2 返回 dict → EmployeeChatResult 字段映射

| result 字段 | API 字段 | 说明 |
|---|---|---|
| `result["answer"]` | `answer` | 低置信度时答案末尾自带「（建议人工复核）」标签 |
| `result["reference_list"]` | `reference_list` | 结构见第 3 节，前端渲染引用块 |
| `result["confidence"]` | `confidence` | 0-1 |
| `result["tools_called"]` | `tools_called` | **State 里是 List[Dict]（结构化记录），schema 是 List[str]，需转换**（见 2.1） |
| `result["intent"]` / `result["target_agent"]` | — | 路由信息，可写入日志 / chat_history（SDD 8.4 问答日志） |
| `result["need_human"]` | — | 员工端恒为 False（转人工仅消费者端语义；低置信度用答案标签表达） |

---

## 3. reference_list 结构（前端渲染字段）

文档引用每项（`src/utils/citation.py` 生成）：

```json
{
    "chunk_id": "doc004_chunk001",
    "doc_id":   "doc004",
    "source":   "after_sales_sop",
    "version":  "v4.1",
    "snippet":  "前 80 字原文……",
    "source_label": "售后SOP"
}
```

工单引用每项（仅售后 Agent 产生，**无 doc_id / version 键**，前端据此判别为工单卡片）：

```json
{
    "ticket_id": "T20260001",
    "solution": "判定严重破损，按条款BP-03全额退款+免费退货。",
    "dispute_type": "商品破损",
    "result": "已退款"
}
```

- 文档引用在前、工单引用在后（合并顺序已保证）
- `source` 已去 `confluence://` 协议前缀；`source_label` 为中文标签（如「售后SOP」），前端暂不读
- 前端渲染「来源名 v版本」可用 `from src.utils.citation import source_label; source_label(ref)`

---

## 4. 已知差异 / 待对齐清单

| # | 差异 | 现状 | 建议 |
|---|---|---|---|
| 1 | 员工端入口函数名 | 实现为 `dispatch`，计划文档写 `run_employee_agent` | C 需要哪种名字说一声，A 一行改 |
| 2 | `tools_called` 类型 | State 为 List[Dict]（tool/args/result_count/duration_ms/success/error_code），schema 为 List[str] | 2.1 已给转换；若 C 想保留结构化记录，改 schema 为 List[Dict]（SDD 8.4 工具调用日志用结构化） |
| 3 | 版本徽标双 v | A 的 `version` 为 `"v4.1"`，CitationCard 渲染 `v{{ ref.version }}` 会显示 `vv4.1` | C 去掉组件里的 `v` 前缀，或 A 把 version 改成 `"4.1"`（一行） |
| 4 | 消费者端 schema 无 `reference_list` | 消费者端 RAG 回答的引用未返回 | Demo 可接受；如需展示，C 加字段，A 返回值里已有 |
| 5 | `chat_id` | 由 C 写 chat_history 生成（A 不碰库） | C 在路由里持久化问答记录（SDD 4.1.5） |

---

## 5. 联调注意事项

1. **embedding 模型路径**：部署环境 `.env` 需设 `EMBEDDING_MODEL_PATH=/root/bge-model`（本机模型），否则首次调用会尝试在线下载且网络不通。
2. **两个入口都可能调用大模型**（意图识别 + 生成），首次联调会有 1-3 秒延迟，属正常。
3. **异常不抛出**：Agent 内部已兜底（转人工话术 / 系统繁忙话术），C 的路由层不需要 try/except 包裹，但仍建议统一异常处理以防未预期错误。
4. **越权日志**：RAG 过滤与 MCP 二次校验都会写 SQLite `unauthorized_log`，C 的越权测试（M5-2）可直接查表断言。
