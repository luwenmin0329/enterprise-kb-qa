# 联调对接示例：API 层 ↔ A 的 Agent（M4-17 / M4-18）

> 给 C 的对接文档（A 编写，2026-09-16）
> 对应代码：`src/agents/consumer_agent/handler.py`、`src/agents/employee_agent/dispatcher.py`
> 两个入口都是 async，FastAPI 路由里直接 `await` 即可。

---

## 0. 入口总览

| 端 | 入口函数 | 签名 |
|---|---|---|
| 消费者端 | `run_consumer_agent` | `await run_consumer_agent(user_query, *, session_id, consumer_id, user_role="消费者", endpoint="consumer", user_id=None) -> dict` |
| 员工端 | `dispatch` | `await dispatch(user_query, *, user_role, session_id, endpoint="employee") -> dict` |

> 注：计划文档里员工端入口叫 `run_employee_agent`，当前实现名为 `dispatch`。如需改名为
> `run_employee_agent` 保持契约一致，告诉 A（一行改动）。

**C 不需要手工组装 State**：两个入口内部完成「HTTP 参数 → initial_state → 图执行」，
下面第 1、2 节展示内部组装逻辑（供联调排查时对照），C 只需按示例传参。

---

## 1. 消费者端（M4-17）

### 1.1 调用示例

```python
from src.agents.consumer_agent.handler import run_consumer_agent
from src.api.schemas.chat import ConsumerChatRequest, ConsumerChatResult

async def consumer_chat(req: ConsumerChatRequest) -> ConsumerChatResult:
    final = await run_consumer_agent(
        user_query=req.query,
        session_id=req.session_id,
        consumer_id=req.consumer_id,   # ⚠️ 身份校验 + 订单归属校验都靠它
        # user_role / endpoint 有默认值（消费者 / consumer），可不传
        # user_id=当前登录用户ID,       # 可选：越权日志的 user_id，有就传
    )
    return ConsumerChatResult(
        answer=final["answer"],
        confidence=final["confidence"],
        need_human=final["need_human"],
    )
```

### 1.2 initial_state 内部如何组装（联调排查用）

```python
# handler 内部等价逻辑——C 不用写，但对照字段如下：
initial = {
    "user_query": req.query,        # 必填
    "user_role":  "消费者",         # 必填（常量 ROLE_CONSUMER）
    "session_id": req.session_id,   # 必填
    "endpoint":   "consumer",       # 必填（常量 ENDPOINT_CONSUMER）
    "context":    [],               # 多轮上下文（Demo 先传空列表）
    "intent":     "pending",        # 哨兵值，图内覆盖，C 无需关心
    "target_agent": "", "tools_called": [], "retrieval_result": [],
    "answer": "", "reference_list": [], "confidence": 0.0, "need_human": False,
}
```

### 1.3 consumer_id 走 config（⚠️ 关键）

`consumer_id` **不在 State 里**（State 已冻结），经 `graph.ainvoke` 的 config 传入：

```python
final = await graph.ainvoke(
    initial,
    config={"configurable": {"consumer_id": req.consumer_id, "user_id": req.user_id}},
)
```

`run_consumer_agent` 已封装这一步；C 只需要把 `consumer_id` 作为函数参数传进来。
图内的身份校验节点和订单工具归属校验（B 侧二次校验）都从 config 读它。

### 1.4 返回字段 → ConsumerChatResult 对照

| final 字段 | API 字段 | 说明 |
|---|---|---|
| `final["answer"]` | `answer` | 兜底话术 / 转人工话术 / 生成回答之一 |
| `final["confidence"]` | `confidence` | 0-1；RAG 路径=公式分，工具路径=0.9/0.3/0.2（Demo 约定） |
| `final["need_human"]` | `need_human` | 投诉、工具失败、低置信度 → True |
| `final["level"]` | — | 额外字段（高/中/低），schema 没有，需要展示再让 C 加 |

---

## 2. 员工端（M4-18）

### 2.1 调用示例

```python
from src.agents.employee_agent.dispatcher import dispatch
from src.api.schemas.chat import EmployeeChatRequest, EmployeeChatResult

async def employee_chat(req: EmployeeChatRequest) -> EmployeeChatResult:
    final = await dispatch(
        user_query=req.query,
        user_role=req.user_role,     # 客服 / 运营 / 新人 / 管理员
        session_id=req.session_id,
        # endpoint 默认 "employee"，可不传
    )
    return EmployeeChatResult(
        answer=final["answer"],
        reference_list=final["reference_list"],
        confidence=final["confidence"],
        tools_called=[t["tool"] for t in final["tools_called"]],  # ⚠️ List[Dict] → List[str]
        chat_id=...,  # C 侧写 chat_history 后自增生成（SDD 4.1.5）
    )
```

### 2.2 initial_state 内部如何组装

```python
# dispatch 内部等价逻辑——C 不用写，但对照字段如下：
initial = {
    "user_query": req.query,         # 必填
    "user_role":  req.user_role,     # 必填（决定 RAG 前置过滤 + MCP 二次校验）
    "session_id": req.session_id,    # 必填
    "endpoint":   "employee",        # 必填
    "context":    [],                # 多轮上下文（Demo 先传空列表）
    "intent": "", "target_agent": "", "tools_called": [], "retrieval_result": [],
    "answer": "", "reference_list": [], "confidence": 0.0, "need_human": False,
}
```

### 2.3 返回字段 → EmployeeChatResult 对照

| final 字段 | API 字段 | 说明 |
|---|---|---|
| `final["answer"]` | `answer` | 低置信度时答案末尾自带「（建议人工复核）」标签 |
| `final["reference_list"]` | `reference_list` | 结构见第 3 节，前端渲染引用块 |
| `final["confidence"]` | `confidence` | 0-1 |
| `final["tools_called"]` | `tools_called` | **State 里是 List[Dict]（结构化记录），schema 是 List[str]，需转换**（见 2.1） |
| `final["intent"]` / `final["target_agent"]` | — | 路由信息，可写入日志 / chat_history（SDD 8.4 问答日志） |
| `final["need_human"]` | — | 员工端恒为 False（转人工仅消费者端语义；低置信度用答案标签表达） |

---

## 3. reference_list 结构（前端渲染字段）

每项当前结构（`src/utils/citation.py` 生成）：

```json
{
    "chunk_id": "doc004_chunk001",
    "doc_id":   "doc004",
    "source":   "confluence://after_sales_sop",
    "version":  "v4.1",
    "snippet":  "《商品破损赔付SOP》前 80 字……"
}
```

前端渲染「来源名 v版本」标签的两种方式：

```python
# 方式 A（推荐，当前即可用）：渲染时生成标签
from src.utils.citation import source_label
label = source_label(ref)          # "after_sales_sop v4.1"
```

> 方式 B：如果希望 reference_list 每项**直接内嵌** `source_label` 字段（省一次 import），
> 告诉 A，一行改动。当前按契约只输出 5 个字段。

---

## 4. 已知差异 / 待对齐清单

| # | 差异 | 现状 | 建议 |
|---|---|---|---|
| 1 | 员工端入口函数名 | 实现为 `dispatch`，计划文档写 `run_employee_agent` | C 需要哪种名字说一声，A 一行改 |
| 2 | `tools_called` 类型 | State 为 List[Dict]（tool/args/result_count/duration_ms/success/error_code），schema 为 List[str] | 2.1 已给转换；若 C 想保留结构化记录，改 schema 为 List[Dict]（SDD 8.4 工具调用日志用结构化） |
| 3 | `reference_list` 无 `source_label` | 字段由 `source_label(ref)` 生成 | 见第 3 节方式 B |
| 4 | 消费者端 schema 无 `reference_list` | 消费者端 RAG 回答的引用未返回 | Demo 可接受；如需展示，C 加字段，A 返回值里已有 |
| 5 | `chat_id` | 由 C 写 chat_history 生成（A 不碰库） | C 在路由里持久化问答记录（SDD 4.1.5） |

---

## 5. 联调注意事项

1. **embedding 模型路径**：部署环境 `.env` 需设 `EMBEDDING_MODEL_PATH=/root/bge-model`（本机模型），否则首次调用会尝试在线下载且网络不通。
2. **两个入口都可能调用大模型**（意图识别 + 生成），首次联调会有 1-3 秒延迟，属正常。
3. **异常不抛出**：Agent 内部已兜底（转人工话术 / 系统繁忙话术），C 的路由层不需要 try/except 包裹，但仍建议统一异常处理以防未预期错误。
4. **越权日志**：RAG 过滤与 MCP 二次校验都会写 SQLite `unauthorized_log`，C 的越权测试（M5-2）可直接查表断言。
