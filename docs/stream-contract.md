# 流式接口契约（方案 A：只流式「最终生成」）

> 编写：A（2026-09-18）｜给 C 的前端与路由对齐用
> 范围：意图识别、RAG 检索、工具调用**同步执行（不流式）**；只有最终答案生成流式输出。

---

## 1. A 对外接口

两个新入口，均为 async generator：

```python
# 消费者端
from src.agents.consumer_agent import run_consumer_agent_stream

async def run_consumer_agent_stream(
    user_query: str,
    *,
    session_id: str,
    consumer_id: str,
    user_role: str = ROLE_CONSUMER,
    endpoint: str = ENDPOINT_CONSUMER,
) -> AsyncIterator[dict]:
    ...

# 员工端
from src.agents.employee_agent import run_employee_agent_stream

async def run_employee_agent_stream(
    user_query: str,
    *,
    user_role: str,
    session_id: str,
    endpoint: str = "employee",
) -> AsyncIterator[dict]:
    ...
```

> 注：员工端当前同步入口名为 `dispatch`，流式入口按契约命名 `run_employee_agent_stream`
> （`handler.py` 会同步导出，`from src.agents.employee_agent.handler import run_employee_agent_stream` 亦可）。

---

## 2. 事件格式（每种事件一个 dict）

### 2.1 状态事件（可选，前端显示「正在检索…」）

```json
{"type": "status", "stage": "intent", "message": "正在识别意图…"}
{"type": "status", "stage": "retrieve", "message": "正在检索知识库…"}
{"type": "status", "stage": "tool", "message": "正在查询业务数据…"}
{"type": "status", "stage": "generate", "message": "正在组织回答…"}
```

- `stage` 取值：`intent` / `retrieve` / `tool` / `generate`
- status 事件可 0 到多个；对应阶段没有执行则不发（如新人培训 Agent 不发 `tool`）

### 2.2 token 事件（核心，逐字内容）

```json
{"type": "token", "content": "根"}
{"type": "token", "content": "据"}
```

- 前端按顺序拼接 `content` 即为流式回答
- **兜底话术不流式**：转人工 / 反问 / 系统繁忙 / 未找到文档等非 LLM 生成的回答，
  以**单个 token 事件**一次性给出完整 `content`，随后直接 done（前端无需特殊分支）

### 2.3 完成事件（正常结束的最后一个事件，有且仅有一个）

```json
{
  "type": "done",
  "state": {
    "answer": "完整回答文本（与全部 token 拼接结果一致）",
    "confidence": 0.62,
    "need_human": false,
    "intent": "售后纠纷",
    "target_agent": "售后纠纷",
    "tools_called": [{"tool": "ticket", "args": {}, "result_count": 3,
                      "duration_ms": 12, "success": true, "error_code": null}],
    "reference_list": [
      {"chunk_id": "doc004_chunk001", "doc_id": "doc004", "source": "after_sales_sop",
       "version": "v4.1", "snippet": "…", "source_label": "售后SOP"}
    ]
  }
}
```

- `state` 与同步版返回一致：`answer / confidence / need_human / intent /
  target_agent / tools_called / reference_list`
- 消费者端额外附 `level`（高/中/低）；员工端低置信度时 `answer` 末尾自带
  「（建议人工复核）」标签（与同步版行为一致）

### 2.4 错误事件（异常时的最后一个事件，之后不再有任何事件）

```json
{"type": "error", "code": 2002, "message": "系统繁忙，请稍后重试"}
```

- `code` 用 SDD 5.3 全局错误码（2001/2002 大模型、3001/3002 MCP、4001/4002 检索等）
- 发生在生成前 → 只发一个 error 事件；发生在生成中途 → 已发的 token 保留，
  再发 error 事件并结束（**不发 done**）

---

## 3. 事件顺序与结束规则

```
成功：status* → token* → done          （done 为最后一个，且只有一个）
失败：status* → token* → error         （error 为最后一个，且只有一个）
```

- done 与 error 互斥，两者必居其一作为流结尾
- 前端判定流结束：收到 done 或 error 即停止消费

---

## 4. 流式范围（不流式的部分）

| 阶段 | 是否流式 | 说明 |
|---|---|---|
| 意图识别（LLM JSON mode） | ❌ 同步 | 需拿到 intent 才能路由 |
| RAG 混合检索 | ❌ 同步 | 需拿到片段才能生成 |
| MCP 工具调用 | ❌ 同步 | 需拿到数据才能生成 |
| 置信度计算 | ❌ 同步 | 在 done 事件里一次性给出 |
| **最终答案生成** | ✅ **流式** | 唯一流式阶段（LLM 逐 token 输出） |

实现备注（A 内部，非契约）：LLM 层需增加流式调用通道（DeepSeek OpenAI 兼容
`stream=True`；备选 Claude 走 SSE 事件流），降级策略与同步版一致。

---

## 5. C 侧接入示意（FastAPI SSE 封装，伪代码）

```python
from fastapi.responses import StreamingResponse

async def consumer_chat_stream(req: ConsumerChatRequest):
    async def event_source():
        async for event in run_consumer_agent_stream(
            req.query, session_id=req.session_id, consumer_id=req.consumer_id,
        ):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    return StreamingResponse(event_source(), media_type="text/event-stream")
```

前端消费：逐条 `JSON.parse(data)`，按 `type` 分支——
`token` 拼接到气泡、`status` 更新状态栏、`done` 落最终 answer + reference_list、
`error` 显示错误提示。

---

## 6. 与同步版的关系

- `run_consumer_agent` / `dispatch` **保留不动**（现有 pytest + 演示脚本 + 非流式场景继续用）
- `*_stream` 版本内部复用同一套图 / 检索 / 工具逻辑，只替换生成环节为流式输出
- 同步版与流式版对同一输入产生的**最终状态完全一致**（done.state == 同步版返回）
