# A 模块实现计划（M2-12 ~ M3-12）

> 成员：A（陆文敏）｜日期：2026-09-14
> 依据：`claude-read.md`（15 个问题已全部确认，见其第四节）、`TASKS.md`、`SDD.md`（3.4 / 3.5 / 5.3 / 7.6 / 13 / 14.5）
> 范围：M2-12 ~ M3-12 共 12 个 A 的任务。M3-13 为 A+B 协作，不在本范围，但在第 4 节接口对齐中说明（步 8 的前置）。

---

## 0. 已确认的关键决策（约束本计划）

摘自 `claude-read.md` 第四节，实现时直接照此执行：

| # | 决策 | 影响点 |
|---|---|---|
| 3 | 分块按字符：chunk_size=500，overlap=50 | `chunker.py` |
| 4 | BM25 中文分词用 jieba | `retriever.py` |
| 5 | RRF 的 k=60 | `retriever.py` |
| 6 | retrieval_score = Top-1 cosine 相似度，截断到 [0,1] | `confidence.py` |
| 7 | consistency_score = Top-3 片段两两 jieba 分词 Jaccard 平均 | `confidence.py` |
| 8 | 日志先落文件（logs/ 按天），越权/问答关键日志入库；日志模块由 A 实现 | `src/utils/logger.py` |
| 9 | `src/utils/` 归 A（logger.py、citation.py、helpers.py） | 归入本计划交付物 |
| 10 | reranker.py Demo 不实现，建空文件加注释 | `src/rag/reranker.py` |
| 11 | 过滤后为空返回 `[]` + `filtered_by_permission` 标志；API 层据此区分 1003（权限）与 4002（检索为空） | `retriever.py` 返回契约（完整契约见 4.2 第 3 项） |
| 12 | A 在 `src/rag/pipeline.py` 实现 `ingest_documents()`；B 的 `scripts/ingest_documents.py` 只做参数解析调用 | `pipeline.py` |
| 13 | 消费者角色资源标识定为 `consumer_public`；B 造数据必须带此标签 | `rbac.py` + B 的 M2-4 |
| 14 | 意图识别用 LLM 分类（DeepSeek JSON mode），不用规则匹配 | `agents/` |
| 15 | M3-10/11/12 依赖修正为 M3-7、M3-9、M2-8~11（task.md 原表写 M3-8 是笔误） | 顺序表 |

---

## 一、A 模块实现顺序（M2-12 ~ M3-12）

**核心原则**：先交付别人依赖我的（RBAC，阻塞 B 的 M2-7）；不依赖 B 数据的（LLM、State、chunker）在等数据期间并行做；RAG 检索链等 B 的 M2-4 数据到位后完成；Agent 最后（依赖 B 的 MCP + 我的 RAG）。

| 步 | 任务 | 内容 | 前置依赖（谁提供） |
|---|---|---|---|
| 1 | M2-12 | RBAC 角色-资源映射 + 消费者身份校验 | 无（仅 M1 骨架） |
| 2 | M3-5 / M3-6 | DeepSeek 主模型 + Claude 备选 + 超时降级 | `.env.example` |
| 3 | M3-7 | LangGraph State 定义（Annotated 修正版） | — |
| 4 | M2-13 | 文档预处理 + 分块 + 向量化封装 | 自造小样本即可（放 `tests/fixtures/`），**不等 B** |
| 5 | M2-14 | FAISS 向量库封装 + 入库管线（pipeline.py） | B 的 M2-4 模拟文档 |
| 6 | M3-1 ~ M3-4 | 混合检索 + 前置过滤 + 越权日志 + 置信度（同一验收单元） | 步 5 |
| 7 | M3-9 → M3-8 | 总调度 Agent → 消费者 Agent | 步 2/3/6 + B 的 M2-11 |
| 8 | M3-10 / 11 / 12 | 三个业务 Agent（售后/运营/培训） | B 的 M2-8~11 + M3-13 统一入口（A+B） |

**重排说明**：

- **步 1 RBAC 提前**：B 的 MCP 工具基类（M2-7）二次校验要 `import` 我的 `rbac.py`，我不先交付会阻塞 B 的整个 M2 工具链。
- **步 2 / 3 / 4 并行**：完全不依赖 B 的数据，利用等 M2-4 的时间窗口完成。
- **步 6 合并 M3-1~4 验收**：混合检索 → 前置过滤 → 越权日志 → 置信度是一条数据链，拆开无法端到端验证。
- **步 7 先 M3-9 后 M3-8**：总调度只依赖 LLM（意图识别），可先做；消费者 Agent 还要等 B 的 M2-11 订单工具。
- **步 8 依赖按 #15 修正**：M3-10/11/12 依赖 M3-7、M3-9、M2-8~11，不依赖 M3-8。

---

## 二、每一步的具体交付物

### 步 1 — M2-12 RBAC（`src/permissions/`）

- `rbac.py`：
  - `RoleEnum`：SDD 3.5.1 的 5 类角色枚举（消费者 / 普通客服 / 运营人员 / 新入职员工 / 管理员）
  - `RESOURCE_ROLE_MAP`：10 项资源标识 → 允许角色集合（after_sales_sop / platform_rules / coupon_rules / coupon_config / ticket_public / ticket_sensitive / operation_review / training_manual / product_data / redemption_stats），另加 `consumer_public`（#13）
  - `check_access(user_role, resource_id) -> bool`；非法角色/非法资源一律拒绝（fail-closed）
- `consumer_auth.py`：消费者身份识别，consumer_id 校验（只能查自己的订单）
- `__init__.py`：导出上述符号
- 附带：给 B 的接口契约说明（函数签名 + 枚举值文档，供 M2-7 使用）

### 步 2 — M3-5 / M3-6 LLM 客户端（`src/llm/`）

- `deepseek_client.py`：`DeepSeekClient`，OpenAI 兼容接口（base_url `https://api.deepseek.com`），模型名读 `.env` 不写死，含超时 + 重试，支持 JSON mode（#14 意图识别用）
- `claude_client.py`：`ClaudeClient`，备选模型
- 降级策略（SDD 13.3）：主模型超时 → 切备选；备选也超时 → 返回「系统繁忙」2002
- 两个 client 实现同一调用接口，Agent 层无感切换

### 步 3 — M3-7 LangGraph State（`src/agents/state.py`）

- `AgentState(TypedDict)`，字段分三组：
  - 输入：`user_query` / `user_role` / `session_id` / `endpoint` / `context`
  - 中间：`intent` / `target_agent` / `tools_called` / `retrieval_result`
  - 输出：`answer` / `reference_list` / `confidence` / `need_human`
- **追加语义的列表字段**（`tools_called`、`retrieval_result`）用 `Annotated[List, operator.add]`；**覆盖语义的字段**（`intent`、`answer` 等）保持普通类型
- 定稿后通知 B/C 冻结（见 4.3）

### 步 4 — M2-13 预处理 + 分块 + 向量化（`src/rag/`）

- `chunker.py`：
  - `clean_text()`：清洗
  - `chunk_text()`：chunk_size=500 字符，overlap=50 字符（#3）
  - `build_chunk_metadata()`：绑定 chunk_id / allowed_roles / endpoint / version / source
  - chunk_id 规则：doc_id + 序号，稳定可追溯
- `embedding.py`：
  - `EmbeddingClient`：BAAI/bge-large-zh-v1.5
  - 加载方式可配置（在线下载 / 本地路径，由 `.env` 控制），**不写死**
  - `encode_texts()` 批量编码

### 步 5 — M2-14 FAISS 封装 + 入库管线（`src/rag/`）

- `vector_store.py`：`VectorStore`，`add` / `query` / `save` / `load`，每条向量带权限元数据
- `pipeline.py`：`ingest_documents(docs)` — A 实现完整入库管线（#12）；B 的 `scripts/ingest_documents.py` 只做参数解析后调用
- 用 B 的 M2-4 数据（文档 50 条、4 类目录）跑通首次入库

### 步 6 — M3-1~4 检索链（`src/rag/` + `src/permissions/` + `src/utils/` + `src/llm/`）

- `retriever.py`：
  - `hybrid_retrieve(query, user_role, endpoint, top_k=5)`：向量 Top-20 + BM25 Top-20（jieba，#4）→ RRF 融合（k=60，#5）→ **前置过滤** → Top-5。顺序必须是「RRF 融合 → 前置过滤 → 取 Top-5」，先取 Top-5 再过滤是错的
  - `endpoint`（consumer / employee）：两端数据隔离，只召回该端点的 chunk（与 chunk 元数据 endpoint 字段一致）
  - 降级策略：向量库不可用 → 纯 BM25；embedding 不可用 → 用缓存向量
  - 返回契约：`(results: List[Dict], filtered_by_permission: bool)` 二元组，语义见 4.2 第 3 项
- `reranker.py`：空文件 + 注释（#10，Demo 不实现）
- `src/permissions/prefilter.py`：`filter_by_roles(candidates, user_role)`，剔除越权 chunk，并记录越权日志 `{user_id, user_role, chunk_id, allowed_roles, timestamp}`
- `src/utils/logger.py`（A 实现，#8/#9）：落文件 logs/ 按天；越权、问答关键日志入库。`citation.py`、`helpers.py` 同归 A
- `src/llm/confidence.py`：
  - `confidence = 0.4 * retrieval_score + 0.3 * coverage_score + 0.3 * consistency_score`
  - retrieval_score = Top-1 cosine 相似度截断到 [0,1]（#6）
  - coverage_score 按 SDD 3.4.5 定义实现
  - consistency_score = Top-3 片段两两 jieba 分词 Jaccard 平均（#7）
  - 分级：>0.7 高 / 0.4–0.7 中 / <0.4 低；低置信度消费者端转人工、员工端提示人工复核

### 步 7 — M3-9 总调度 + M3-8 消费者 Agent（`src/agents/`）

- `employee_agent/` 总调度：
  - 意图识别：DeepSeek JSON mode（#14）
  - 路由到售后 / 运营 / 培训三个业务 Agent；**路由置信度低时返回「请选择问题类型」让员工手动选**
- `consumer_agent/`：
  - 5 类意图：售前 / 物流 / 退换货 / 价保 / 投诉
  - 售前 → 商品工具；物流 → 订单工具；退换货与价保 → RAG；**投诉纠纷 → 直接转人工不答复**
  - 生成亲和话术；置信度 <0.4 → 转人工
- 红线：Agent 只经 MCP 工具取业务数据（禁直连 DB）、禁绕过 RAG 直接调大模型、禁无检索依据生成

### 步 8 — M3-10 / 11 / 12 三个业务 Agent（`src/agents/employee_agent/`）

- `after_sales_agent.py`（售后纠纷）/ `ops_agent.py`（运营规则）/ `training_agent.py`（新人培训）
- 并行调 MCP：`asyncio.gather(return_exceptions=True)`，单工具失败不影响其他工具
- 生成答案**必须附 reference_list 和文档版本号**（citation.py 生成引用格式）
- 置信度分级，<0.4 提示人工复核
- 经 M3-13 统一入口调用 MCP（A+B 协作完成，见 4.1）

---

## 三、每一步的验证方式

### 步 1 — RBAC

- `python -c` 直接调用：
  - `check_access("普通客服", "ticket_sensitive")` → **False**
  - `check_access("管理员", "ticket_sensitive")` → **True**
  - `check_access("消费者", "coupon_config")` → **False**；`check_access("消费者", "consumer_public")` → **True**
- 非法角色 / 非法资源 → 拒绝（fail-closed）
- 接口契约同步给 B（M2-7 用）

### 步 2 — LLM 客户端

- 无 key 环境：mock 响应验证「主超时 → 自动切备选 → 备选也超时 → 返回 2002」
- 有 key：对两个模型各发一条真实请求；再强制主模型超时验证切换链路
- JSON mode 输出能被解析为意图 JSON

### 步 3 — State

- 单元构造 state：两个节点先后 add `tools_called` → 验证**列表追加而非覆盖**
- 覆盖语义字段后写覆盖前写
- 字段清单与 SDD 14.5 一致；冻结通知 B/C

### 步 4 — 分块 + 向量化

- 自造 2~3 篇带权限元数据的样本，放 `tests/fixtures/`（不放 `data/raw/`，与 B 的真实数据解耦；tests/ 归 C，落盘前先和 C 打招呼）：
  - 每 chunk ≤500 字符，相邻 chunk overlap=50
  - 每 chunk 元数据 5 字段齐全（chunk_id / allowed_roles / endpoint / version / source）
  - 向量维度与 bge-large-zh-v1.5 一致（1024 维）
- 切换 `.env` 为本地模型路径，验证离线可加载

### 步 5 — FAISS + 入库

- 用 B 的 M2-4 数据：`ingest_documents` 后索引文件生成；按 chunk_id 查询能取回向量 + 元数据
- 索引 save / load 持久化往返一致
- B 的脚本壳能调用我的 pipeline 跑通（对齐验证）

### 步 6 — 检索链（核心验收单元）

- 高权限角色 query → 返回 Top-5，每项带 chunk_id / 版本 / 来源
- 同一 query，`endpoint=consumer` 与 `endpoint=employee` 的检索结果按端隔离（只含对应端点的 chunk）
- 低权限角色查敏感内容 → 越权 chunk 被剔除；过滤后为空 → `results=[]` + `filtered_by_permission=True`（API 层转 **1003**）
- 越权日志落盘：logs/ 当天文件出现 `{user_id, user_role, chunk_id, allowed_roles, timestamp}`
- 正常 query 但无相关内容 → `[]` + flag=False（API 层转 **4002**）——与 1003 可区分
- 降级：向量库路径不存在 → 自动纯 BM25，仍有结果
- 置信度：构造已知 Top-1 相似度 → 分值符合公式；0.7 / 0.4 两个分级边界正确

### 步 7 — 总调度 + 消费者 Agent

- 用假 MCP stub 跑完整 State 流转：输入 → 意图 → 路由 → 工具/检索 → 生成 → 输出
- 投诉类输入 → `need_human=True` 且不生成答案
- 低置信度输入 → 转人工（消费者端）
- 模糊问题 → 返回「请选择问题类型」（员工端）

### 步 8 — 三个业务 Agent

- SDD 14.3 四个员工端案例（商品破损赔付 / 券叠加 / 活动规则 / 新人 SOP）→ 回答带 reference_list + 文档版本号
- 模拟一个工具抛异常 → 其余工具结果正常，流程不中断
- 售前类问题不会被错误路由到业务 Agent（总调度拦截）

---

## 四、需要和 B / C 对齐的接口

### 4.1 与 B 的接口

| # | 接口 | 我方交付 | 对方使用处 | 对齐时间点 |
|---|---|---|---|---|
| 1 | RBAC 契约：`RoleEnum` / `RESOURCE_ROLE_MAP` / `check_access` 签名 | `src/permissions/rbac.py` | B 的 M2-7 MCP 工具基类二次校验 `import` | **步 1 完成即交付** |
| 2 | 模拟数据元数据格式：文档必须带 `allowed_roles`（含 `consumer_public`）/ `endpoint` / `version`（#13） | 元数据字段清单 | B 的 M2-4 造数据 | **必须在 B 造数据前对齐** |
| 3 | `ingest_documents(docs)` 函数签名 | `src/rag/pipeline.py` | B 的 `scripts/ingest_documents.py` 壳调用（#12） | 步 5 完成 |
| 4 | MCP 统一入口（M3-13，A+B）：工具名 / 参数 / 返回结构约定 | 我方 Agent 侧调用约定 | B 侧工具注册与入口实现 | 步 8 前 |
| 5 | 各工具输入输出 schema：M2-8 Confluence / M2-9 工单 / M2-10 商品券 / M2-11 订单 | —（B 提供） | 我的消费者 Agent（用 M2-11）、业务 Agent（用 M2-8~10） | 步 7 前（M2-11）、步 8 前（M2-8~10） |
| 6 | 日志入库表结构：越权日志 / 问答日志 | 我负责落盘，字段格式对齐 | B 的 db 建表（#8） | 步 6 前 |
| 7 | `State.tools_called` 记录结构与 B 工具返回字段的映射 | 冻结后的 State 定义 | B 工具返回结果 | 步 3 冻结后同步 |

### 4.2 与 C 的接口

| # | 接口 | 说明 | 对齐时间点 |
|---|---|---|---|
| 1 | `.env.example` 配置项清单（**A 负责冻结**）：模型名 / base_url / API key、embedding 模型与本地路径、超时与重试参数 | C 部署联调用 | 第 2 轮结束 |
| 2 | LangGraph State 字段（**A 负责冻结**） | C 的 M4-4 / M4-5 调用与前端展示 | 第 6 轮前 |
| 3 | `hybrid_retrieve(query, user_role, endpoint, top_k=5)` 签名与返回契约（完整定义见下方代码块） | C API 层据此区分 **1003**（权限）与 **4002**（检索为空）（#11） | 步 6 完成 |
| 4 | 置信度输出字段 + 三级阈值（0.7 / 0.4） | C 前端「建议人工复核」/ 转人工展示 | 步 6 完成 |
| 5 | 员工端 `reference_list` 引用格式（citation.py 由 A 实现） | C 前端渲染引用块 | 步 8 前 |
| 6 | Agent 入口函数签名：`run_consumer_agent` / `run_employee_agent` | C 的 M4-4 / M4-5 调用 | 步 7 / 步 8 完成 |
| 7 | 联调与测试配合：M4-17/18 前后端联调（A+C）、M5-2 越权测试（A+C） | 按里程碑 4/5 排期 | 对应里程碑 |

**hybrid_retrieve 完整契约**（步 6 交付）：

```python
def hybrid_retrieve(query: str, user_role: str, endpoint: str, top_k: int = 5) -> tuple[List[Dict], bool]:
    """返回 (results, filtered_by_permission)

    - endpoint ∈ {"consumer", "employee"}：两端数据隔离，只召回该端点的 chunk
    - results：通过前置过滤的 Top-5 chunk 列表；每项至少含
      chunk_id / content / allowed_roles / endpoint / version / source
    - filtered_by_permission：本次召回中前置过滤是否剔除过至少一个越权 chunk
      （被剔除的 chunk 已写越权日志，不出现在 results 中）
    - API 层规则：results 为空且 filtered_by_permission=True  → 1003（无权限）
                 results 为空且 filtered_by_permission=False → 4002（检索为空）
    """
```

选二元组而非「每个元素带 filtered_by_permission 字段」：过滤是**召回级的全局结果**，不是单个 chunk 的属性；每元素带标志会重复 N 次，且无法表达「本次召回是否被权限过滤影响」这一查询级语义。

### 4.3 A 负责的冻结点

- **`.env` 配置项**：第 2 轮结束冻结
- **LangGraph State 字段**：第 6 轮前冻结

两个冻结点一经定稿即通知全组；之后任何改动必须三方确认。

---

## 五、最终交付契约补充（2026-09-17 联调后确认）

### 5.1 use_real_agent 开关（.env 控制）

- `src/config/settings.py`：`use_real_agent: bool = False`（默认 False，不破坏现有行为）
- `.env` 配 `USE_REAL_AGENT=true` → 走 A 的真实 Agent；False → 走 C 的 demo_engine 降级
- 用途：C 的 pytest（`tests/conftest.py` 读 `settings.use_real_agent`）、API 路由切换
- 属 A 负责的 .env 冻结点，改配置需群里同步

### 5.2 C 的路由调用约定（与真实签名一致）

```python
# 消费者端（C 的 M4-4）
from src.agents.consumer_agent import run_consumer_agent
result = await run_consumer_agent(
    req.query,
    session_id=req.session_id,
    consumer_id=req.consumer_id,   # 身份 + 订单归属校验（函数内部走 graph config）
)
# result: dict，取 answer / confidence / need_human（另有 level / intent / retrieval_result）

# 员工端（C 的 M4-5）
from src.agents.employee_agent import dispatch   # 或 .handler 别名
result = await dispatch(
    req.query,
    user_role=req.user_role,
    session_id=req.session_id,
)
# result: dict，取 answer / reference_list / confidence / tools_called(List[Dict]→List[str] 转换)
```

完整映射表与差异清单见 `docs/integration-example.md`。

### 5.3 reference_list 最终契约

文档引用（`citation.build_references`）：

```json
{"chunk_id": "doc004_chunk001", "doc_id": "doc004", "source": "after_sales_sop",
 "version": "v4.1", "snippet": "前80字……", "source_label": "售后SOP"}
```

工单引用（`citation.build_ticket_references`，仅售后 Agent 产生）：

```json
{"ticket_id": "T20260001", "solution": "…BP-03全额退款…", "dispute_type": "商品破损", "result": "已退款"}
```

- `source` 已去 `confluence://` 协议前缀；`source_label` 为中文标签（可选字段，前端暂不读）
- 工单引用**无 doc_id / version 键**：C 的 CitationCard 以「doc_id 是否存在」判别文档/工单卡片
- 合并顺序：文档在前、工单在后；工单按 ticket_id 去重；券信息只进答案正文不进引用
- 已知待对齐：CitationCard 渲染 `v{{ ref.version }}` 与 version="v4.1" 会双 v，待 C 定谁改

### 5.4 已知边界（Demo 约定，2026-09-17 确认）

| 边界 | 结论 |
|---|---|
| 工具路径置信度（SDD 未定义） | 成功+有结果→0.9；**无参数反问（未调工具）→0.0**；成功空结果 / 1001 缺参数 / 5002 不存在→0.3（不转人工）；1003 越权及其他失败→0.2（转人工） |
| 反问与失败/空的语义区别 | 反问（conf=0.0）：Agent 主动等待补充信息（如「这个多少钱」无编号无名称），未调工具、无证据；失败/空（conf=0.3）：调了工具但没拿到数据（有调用证据、无业务数据），都不转人工 |
| 售前 keyword 搜索（2026-09-20） | 优先级：product_id（get_product）→ keyword（search_product top-3，total 映射 result_count）→ 反问（不调工具）；搜索零命中→「没找到」话术 conf=0.3；多候选全部进生成依据，由 LLM 提示选择 |
| 案例 3 券异常归口 | 意图 prompt 明确券咨询归「价保」→ RAG 分支；消费者语料无券规则 → 低置信转人工（SDD 14.3 期望行为） |
| 案例 3 置信度边界 | 原 query（无券码）conf=0.466 不转人工（命中价保规则 doc012 的券相关片段）；券码 query（CP2026888）conf≈0.25 稳定转人工；conf=0.405 压线 0.4 不触发——公式边界行为正确 |
| 检索相似度下限 | `RETRIEVAL_SIM_FLOOR=0.5`（constants.py，SDD 13.2「相似度过低→4002」）；低于下限不计命中 |
| BM25 准入 | 有效词（≥2 字）集合重叠判定命中，分数只排序（小语料负 idf 与 OOV 单字噪声见 retriever 注释） |
| 员工端入口命名 | 实现为 `dispatch`（计划文档写 run_employee_agent）；`handler.py` 为兼容别名，两种 import 等价 |
