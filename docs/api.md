# 知答 API 接口文档

> 维护人：成员 C（陆文敏负责的模块由本人维护；本文件属 C 的 `docs/` 目录）
> 依据：SDD 第 5 章（接口 API 设计）+ SDD-SUPPLEMENT 7（接口细节要求）
> 状态：✅ 已实现（Demo 内存引擎） / 🔜 待 A/B 联调替换

## 0. 通用约定

### 0.1 统一返回格式（SDD 5.2）

所有 `/api` 接口返回：

```json
{ "code": 0, "message": "success", "data": { }, "trace_id": "16位十六进制" }
```

- `trace_id`：每个请求唯一，写入响应头 `X-Trace-Id` 与日志（`logs/api.log`），用于追踪。
- 错误时 `data` 为 `null`，`message` 为错误说明。

### 0.2 全局错误码（SDD 5.3）

| code | 含义 | HTTP | 触发场景 |
| --- | --- | --- | --- |
| 0 | 成功 | 200 | - |
| 1001 | 参数错误 | 400 | 参数缺失/格式错误/未知角色/非法资源/密码错误 |
| 1002 | 未登录 | 401 | 无 token / token 过期或无效 |
| 1003 | 无权限 | 403 | 非管理员访问管理接口；RAG 前置过滤后为空 |
| 2001 | 大模型调用失败 | 500 | 预留（联调后生效） |
| 2002 | 大模型超时 | 504 | 预留 |
| 3001 | MCP 工具调用失败 | 500 | 预留（B 交付后生效） |
| 3002 | MCP 工具超时 | 504 | 预留 |
| 4001 | 向量检索失败 | 500 | 预留 |
| 4002 | 检索结果为空 | 200 | 预留（Demo 引擎未使用） |
| 5001 | 数据库操作失败 / 服务器内部错误 | 500 | 未预期异常（SDD 未定义通用 500 码，暂用 5001） |
| 5002 | 数据不存在 | 404 | 文档/角色/问答记录不存在 |

### 0.3 鉴权方式

- 登录获取 `token`（JWT，HS256，24h 有效）；后续请求头带 `Authorization: Bearer <token>`。
- 管理后台接口（`/api/admin/*`、反馈列表）必须管理员 token；员工端 chat 可选 token（Demo 兼容 body 传 `user_role`）。
- 密钥来自 `.env` 的 `JWT_SECRET`，未配置时使用 Demo 默认值（仅限本地）。

### 0.4 接口前缀与版本

Demo 使用 `/api/xxx`（SDD-SUPPLEMENT 7.3：Demo 可省略 `/v1`）。新增接口按 `/api/v1/xxx` 预留版本机制。

---

## 1. 鉴权接口（SDD 5.2.1）

### POST /api/auth/login

登录，返回 token 与角色。

请求：

```json
{ "username": "admin_001", "password": "123456" }
```

响应 data：

```json
{ "token": "eyJ...", "user_role": "管理员", "endpoint": "employee", "username": "admin_001" }
```

错误：1001（用户名或密码错误）。

### POST /api/auth/logout

登出（无状态 JWT，前端清除 token 即可）。

请求：`{ "token": "..." }`（可空）。响应 data：`{ "success": true }`。

### GET /api/auth/verify

校验 token。Header：`Authorization: Bearer <token>`。

响应 data：`{ "valid": true, "user_role": "管理员", "username": "admin_001", "endpoint": "employee" }`。错误：1002。

---

## 2. 消费者端接口（SDD 5.2.2）

### POST /api/consumer/chat

消费者问答。Demo 为规则式意图识别；🔜 联调后调 A 的 ConsumerAgent。

请求：

```json
{ "query": "我的订单什么时候到？", "session_id": "sess_001", "consumer_id": "cons_001" }
```

响应 data：

```json
{
  "answer": "您的订单已发货，预计明天下午送达。",
  "confidence": 0.85,
  "need_human": false
}
```

行为约定（SDD 3.2.1）：投诉/纠纷、低置信度（<0.4）→ `need_human: true`，回答为转人工话术。

### GET /api/consumer/history?consumer_id=&session_id=

消费者历史（session_id 可空）。响应 data：`{ "history_list": [...] }`。

---

## 3. 员工端接口（SDD 5.2.3）

### POST /api/employee/chat

员工问答。Demo 为规则式路由（售后纠纷/运营规则/新人培训）；🔜 联调后调 A 的总调度 + 业务 Agent。

请求：

```json
{ "query": "客户收到商品破损，应该如何处理？", "user_role": "客服", "session_id": "sess_002" }
```

响应 data：

```json
{
  "answer": "根据《商品破损赔付处理SOP v3.2》，……",
  "reference_list": [
    { "doc_id": "doc_001", "source": "confluence://after_sales_sop", "version": "v3.2" },
    { "ticket_id": "ticket_1001", "solution": "全额赔付并补发" }
  ],
  "confidence": 0.82,
  "tools_called": ["search_document", "search_ticket", "get_product"],
  "chat_id": 104
}
```

> `chat_id` 为兼容扩展字段（SDD 5.2.3 未定义），供反馈接口关联，属 SDD 5.4 允许的新增字段。

行为约定：
- 引用按角色**前置过滤**：越权引用剔除并记审计日志；过滤后为空 → **1003 无权限**（SDD-SUPPLEMENT 3.4）。
- 未识别意图 → 低置信度（<0.4）+「请选择问题类型」。
- 未知角色 → 1001。

### GET /api/employee/history?user_id=&session_id=

员工历史（均可空）。响应 data：`{ "history_list": [...] }`。

---

## 4. 知识库管理接口（SDD 5.2.4，需管理员）

### POST /api/admin/knowledge/upload

上传文档（multipart/form-data）。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| file | file | txt/md 文件 |
| allowed_roles | string | 允许角色，逗号分隔，如 `客服,管理员` |
| endpoint | string | `employee` / `consumer` |

响应 data：`{ "doc_id": "doc_011", "status": "uploaded" }`。
🔜 联调：切片+向量化入库（A 的 rag），元数据落 B 的 knowledge_meta。

### PUT /api/admin/knowledge/update

更新文档（multipart：`doc_id` + `file`）。响应 data：`{ "doc_id": "...", "status": "updated" }`。

### PUT /api/admin/knowledge/invalidate

失效文档。请求：`{ "doc_id": "doc_002" }`。响应 data：`{ "doc_id": "...", "status": "invalidated" }`。错误：5002。

### GET /api/admin/knowledge/list?page=&size=

文档列表（分页）。响应 data：`{ "doc_list": [...], "total": 9, "page": 1, "size": 20 }`。

---

## 5. 权限管理接口（SDD 5.2.5，需管理员）

### GET /api/admin/role/list

角色列表。响应 data：`{ "role_list": [ { "role_id": 1, "role_name": "消费者", "allowed_resources": [...], ... } ] }`。

### PUT /api/admin/role/update

更新角色权限。请求：

```json
{ "role_id": 2, "allowed_resources": ["after_sales_sop", "coupon_rules", "ticket_public"] }
```

- 非法资源 → 1001（SDD 3.5.4 步骤2 合法性校验）。
- 变更写入审计日志（`/api/admin/logs` 的 `admin` 类型）。
- 🔜 联调：改调 A 的 `src/permissions/rbac.py`。

---

## 6. 反馈接口（SDD 5.2.6）

### POST /api/feedback/submit

提交反馈。请求：

```json
{ "chat_id": 104, "feedback_type": "正确", "reason": "可选理由" }
```

- `feedback_type` ∈ {正确, 错误, 部分有误}，否则 1001。
- `chat_id` 不存在 → 5002。

### GET /api/feedback/list?page=&size=（需管理员）

反馈列表。响应 data：`{ "feedback_list": [...], "total": 3 }`。

---

## 7. 后台统计接口（SDD 5.2.7 / 3.7.3，需管理员）

### GET /api/admin/stats/overview?date_range=7d

响应 data：

```json
{
  "total_chats": 9,
  "confidence_dist": { "high": 7, "mid": 0, "low": 2 },
  "bad_feedback_count": 1,
  "date_range": "7d"
}
```

### GET /api/admin/stats/top_questions?date_range=7d&top_n=10

响应 data：`{ "question_list": [ { "query": "...", "count": 2 } ] }`。

### GET /api/admin/stats/tool_usage?date_range=7d

响应 data：`{ "tool_stats": [ { "tool": "get_product", "count": 4 } ] }`。

### GET /api/admin/logs?page=&size=&filters=

日志查询。`filters` 逗号分隔：`chat`（问答）/ `unauthorized`（越权）/ `admin`（管理），空=全部。

响应 data：`{ "log_list": [...], "total": 4, "page": 1, "size": 20 }`。

---

## 8. 健康检查（SDD 9.1，非 /api 前缀，返回原始 JSON）

| 接口 | 返回 |
| --- | --- |
| GET /health | `{ "status": "ok" }` |
| GET /health/deps | `{ "database": "ok(memory)", "vector_store": "not_connected", "mcp": "not_connected", "llm": "not_connected" }` |
| GET /ready | `{ "ready": true }` |

---

## 9. 联调 TODO 清单（A/B 交付后替换）

| 位置 | 现状（Demo） | 联调替换 |
| --- | --- | --- |
| `src/api/demo_engine.py` 消费者问答 | 规则式意图 + 固定答案 | 调 A `src/agents/consumer_agent`（M3-8） |
| `src/api/demo_engine.py` 员工问答 | 规则式路由 + 固定答案 | 调 A 总调度 + 售后/运营/培训 Agent（M3-9~12） |
| `src/api/demo_engine.py` 引用过滤 | 内存文档角色比对 | 调 A `src/rag/retriever.hybrid_retrieve`（前置过滤） |
| `src/api/demo_data.py` | 内存模拟数据 | B 的 `data/` + `src/db`（SQLite/PostgreSQL） |
| `src/api/demo_data.py` RBAC 矩阵 | 内存矩阵 | A `src/permissions/rbac.py` |
| 问答/越权/反馈日志 | 内存 + `logs/api.log` 文件 | B 的日志表（chat_history/user_feedback 等） |
| 知识库上传/更新 | 仅登记元数据 | A 切片向量化 + B 落库 |
| 大模型调用 | 无（固定答案） | A `src/llm/`（DeepSeek + 降级） |
