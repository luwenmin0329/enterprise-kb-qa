# SDD.md 补充说明（给 Claude 的开发指令）

> **用途**：本文件是 `SDD.md` 的配套补充，只讲 SDD 里**没写清、写错、缺失、易误读**的地方。
> **优先级**：当本文件与 `SDD.md` 冲突时，以 **本文件为准**（因为本文件是对 SDD 的修正和补充）。
> **配合使用**：`CLAUDE.md`（总规则）+ `SDD.md`（主体设计）+ 本文件（细节修正）。

---

## 1. 环境与依赖修正

### 1.1 依赖版本（SDD 11.1 已过时）

SDD 里写的版本号是固定的老版本，**不要照抄**。请按下面原则处理：

| 包                      | SDD 写的 | 实际处理                                                     |
| ----------------------- | -------- | ------------------------------------------------------------ |
| `langgraph`             | 0.2.0    | 用最新稳定版（`pip install langgraph`）                      |
| `langchain`             | 0.2.0    | 用最新稳定版                                                 |
| `openai`                | 1.30.0   | 用最新版（调 DeepSeek 的 OpenAI 兼容接口）                   |
| `fastapi`               | 0.110.0  | 用最新稳定版                                                 |
| `uvicorn`               | 0.27.0   | 用最新稳定版                                                 |
| `faiss-cpu`             | 1.7.4    | 用最新版                                                     |
| `sentence-transformers` | 2.7.0    | 用最新版                                                     |
| `psycopg2-binary`       | 2.9.9    | **Demo 用 SQLite，先不装**；生产再用 `psycopg2` 或 `asyncpg` |
| `pydantic`              | 2.6.0    | 用最新 v2                                                    |
| `python-jose`           | 3.3.0    | 用最新版（或改用 `pyjwt`）                                   |

**额外需要补的包**（SDD 没列但会用到）：
- `rank-bm25` — BM25 关键词检索
- `python-multipart` — FastAPI 上传文件
- `python-dotenv` — 读 .env
- `sqlalchemy` — ORM（Demo 用 SQLite）
- `jieba` — 中文分词（BM25 需要）
- `httpx` — 异步 HTTP 调用

**做法**：先写一份能装上的 `requirements.txt`，`pip install` 验证通过再继续。

### 1.2 DeepSeek 接入方式

SDD 1.3.2 写"大模型：DeepSeek API"。具体接入方式：

- DeepSeek 提供 **OpenAI 兼容接口**，用 `openai` SDK 调用即可
- Base URL：`https://api.deepseek.com`
- 模型名以 DeepSeek 官方文档为准（**不要写死模型名**，放 `.env` 里）

**注意**：这里代码里调用的 DeepSeek API，与开发时用的 Claude Code 本身配置的模型是**两回事**，不要混淆。代码里该调 DeepSeek 就调 DeepSeek。

### 1.3 bge-large 模型的获取方式（SDD 未说明）

SDD 只说用 bge-large，没说怎么部署。**Demo 阶段建议**：

方案A（推荐）：用 sentence-transformers 直接加载
model = SentenceTransformer('BAAI/bge-large-zh-v1.5')
首次运行会自动下载（约 1.3GB）

方案B：如果网络受限，先在 .env 里配置本地模型路径
EMBEDDING_MODEL_PATH=/path/to/local/bge-large

**要求**：把 embedding 的加载写成可配置，方便切换在线/本地。

### 1.4 数据库：Demo 先用 SQLite

SDD 写的是 PostgreSQL/MySQL，但 1.4.2 注明"Demo 可用 SQLite 降级"。

**明确要求**：
- Demo 阶段**默认用 SQLite**，文件放 `data/zhida.db`
- 用 SQLAlchemy，表结构按 SDD 第 4 章定义
- **但代码要写成可切换的**：通过 `.env` 里的 `DB_TYPE` 切换 sqlite / postgresql
- 不要为了 SQLite 写死 SQL，避免以后迁移困难

---

## 2. LangGraph State 修正（重要）

SDD 14.5 给的 State 定义用了朴素 `TypedDict`，**在 LangGraph 多节点场景下会有问题**：

- 多个节点都往 `tools_called`、`retrieval_result` 里 append 时，后写的会**覆盖**前写的
- 需要用 `Annotated` + reducer 来正确合并

**正确写法参考**：

```python
from typing import TypedDict, List, Dict, Annotated
import operator

class AgentState(TypedDict):
    # 输入
    user_query: str
    user_role: str
    session_id: str
    endpoint: str  # consumer / employee
    context: Annotated[List[Dict], operator.add]

    # 中间状态
    intent: str
    target_agent: str
    tools_called: Annotated[List[str], operator.add]
    retrieval_result: Annotated[List[Dict], operator.add]

    # 输出
    answer: str
    reference_list: Annotated[List[Dict], operator.add]
    confidence: float
    need_human: bool
```

**消费者端和员工端 State 同理**，凡是要"追加"的列表字段都用 `Annotated[List, operator.add]`。

**注意**：如果某个字段是"覆盖"语义（比如 `intent`、`answer`），就保持普通类型，不要加 Annotated。

## 3. 权限前置过滤（最易写错的地方）

SDD 3.4.4 强调"前置过滤必须在召回阶段执行"。这点极易写错，明确要求：

### 3.1 正确顺序

text

```
1. 向量检索 Top-20
2. BM25 检索 Top-20
3. RRF 融合 → 得到候选列表
4. 【前置过滤】按 user_role 过滤候选，剔除 allowed_roles 不含该角色的 chunk
5. 取 Top-5 返回
```



### 3.2 错误做法（禁止）

- ❌ 先取 Top-5，再过滤权限 → 过滤后可能只剩 1-2 条，甚至为空
- ❌ 先生成答案，再检查答案里有没有无权限内容
- ❌ 只在 MCP 层校验，RAG 层不校验

### 3.3 越权日志

过滤时如果剔除了 chunk，**必须**记录越权日志：

text

```
{user_id, user_role, chunk_id, allowed_roles, timestamp}
```



### 3.4 空结果处理

如果过滤后结果为空，返回错误码 **1003**（无权限），而不是 4002（检索为空）。要区分这两种情况。

------

## 4. MCP 工具的落地方式（SDD 未明确）

SDD 第 6 章定义了 MCP 工具的接口，但**没说具体怎么实现 MCP Server**。Demo 阶段建议：

### 4.1 简化方案（推荐 Demo 用）

不真的起 4 个独立的 MCP Server 进程，而是：

- 在 `src/mcp_tools/` 下用 Python 类实现工具
- 每个工具类提供标准接口：`tool_name`、`input_schema`、`invoke(**kwargs)`
- 内部做权限二次校验
- Agent 通过统一入口调用这些工具类

**好处**：Demo 简单、快；后续要拆成真 MCP Server 时，接口不变，只改传输层。

### 4.2 权限二次校验（必做）

每个工具方法内部**第一件事**就是校验 `user_role`：

python

```
def search_ticket(self, query, dispute_type, user_role):
    if not self._check_permission(user_role, resource='ticket_public'):
        log_unauthorized(...)
        raise PermissionDenied(code=1003)
    ...
```



### 4.3 超时控制

SDD 说超时 3 秒。**实现要求**：用 `asyncio.wait_for` 或类似机制真正做超时控制，不要只写在文档里。

### 4.4 单工具失败不影响其他

SDD 6.5 说"单工具失败不影响其他工具"。**实现要求**：并行调用多个工具时，用 `asyncio.gather(..., return_exceptions=True)`，单个失败只记日志，不抛异常中断。

------

## 5. 模拟数据（SDD 未给样例）

SDD 要求 `scripts/generate_mock_data.py` 生成模拟数据，但**没给数据样例**。要求你自己合理造，且满足：

### 5.1 数据量（按 SDD 4.1.7）

| 类型     | 数量                          |
| :------- | :---------------------------- |
| 用户     | 10 条（覆盖 5 类角色）        |
| 文档     | 50 条（分布在 4 个目录）      |
| 工单     | 200 条                        |
| 商品     | 若干                          |
| 优惠券   | 若干                          |
| 订单     | 若干                          |
| 对话历史 | 1000 条（可选，用于统计面板） |

### 5.2 数据要真实可用

- 文档内容要**像真的业务文档**，能被检索到、能回答示例问题
- 工单要有明确的 `dispute_type` 和 `solution`
- **必须能支撑 SDD 14.3 的演示案例**（见下节）

### 5.3 权限标签要对

每条数据都要有 `allowed_roles`，且要**故意制造一些越权场景**，方便测试前置过滤：

- 有些 chunk 只给「管理员」
- 有些只给「运营」
- 有些只给「客服」
- 有些公开给所有人

------

## 6. 演示案例（SDD 14.3，必须能跑通）

搭建完后，**下面这些场景必须能用**：

| 端       | 场景             | 涉及能力                       |
| :------- | :--------------- | :----------------------------- |
| 消费者端 | 尺码咨询         | 商品工具调用                   |
| 消费者端 | 物流查询         | 订单工具 + consumer_id 校验    |
| 消费者端 | 优惠券使用异常   | RAG 检索 + 低置信度转人工      |
| 员工端   | 商品破损赔付     | 文档 + 工单 + 商品三源检索     |
| 员工端   | 优惠券叠加不生效 | 文档 + 券工具                  |
| 员工端   | 平台活动报名规则 | 运营规则 + 版本号              |
| 员工端   | 新人售后SOP学习  | 培训资料权限隔离               |
| 管理员端 | 知识库文档维护   | 上传 + 增量同步                |
| 管理员端 | 权限配置         | RBAC 角色配置                  |
| 管理员端 | 统计面板         | 问答量 + 置信度分布 + 高频问题 |

**要求**：模拟数据生成时，要保证这些案例**有对应数据**，不是空跑。

------

## 7. 接口实现的细节要求

### 7.1 统一返回格式（SDD 5.2）

json

```
{"code": 0, "message": "success", "data": {...}, "trace_id": "xxx"}
```



- **所有**接口都必须符合这个格式
- `trace_id` 每个请求唯一，写入日志方便追踪
- 错误码严格按 SDD 5.3

### 7.2 鉴权

SDD 5.2.1 定义了登录接口。**Demo 简化**：

- 可以用简单 JWT
- 也可以先做假 token（只要接口形态对即可）
- **但 `user_role` 必须真实传递到下游**，权限校验才有效

### 7.3 接口前缀

SDD 5.4 说"Demo 可省略版本号"。**建议**：

- Demo 直接用 `/api/xxx`，不加 `/v1`
- 但代码里预留版本号机制，方便后续加

------

## 8. 前端落地（SDD 3.1）

### 8.1 目录结构有疑点

SDD 14.1 里前端分 `frontend/consumer/` 和 `frontend/employee/`，各带独立 `package.json`。

**建议**：

- Demo 用一个 Vite 项目 + 两套路由更省事
- 但如果严格按 SDD，就建两个独立项目
- **不确定时问我**

### 8.2 页面清单（按 SDD 3.1.4 路由表）

消费者端：

- `/consumer/chat` 消费者对话页

员工端：

- `/employee/chat` 员工对话页
- `/admin/dashboard` 统计面板
- `/admin/knowledge` 知识库管理
- `/admin/permission` 权限配置
- `/admin/logs` 日志查看

### 8.3 优先级

Demo 时间紧，前端**先做核心对话页**，管理后台可后置。

------

## 9. SDD 里缺失、需要自己补的

以下内容 SDD **没写或写得不够**，需要你在实现时合理补充，但**补充前先跟我确认**：

| 缺失项                          | 说明                                                         |
| :------------------------------ | :----------------------------------------------------------- |
| 密码哈希方案                    | SDD 只写了 `password_hash` 字段，没说用什么算法。建议 bcrypt |
| JWT 密钥管理                    | 放 `.env`                                                    |
| 分块的具体实现                  | SDD 说 chunk_size=500/overlap=50，但按字符还是 token？建议按字符 |
| BM25 中文分词                   | SDD 没说，建议用 jieba                                       |
| RRF 的 k 值                     | SDD 只说用 RRF，没说参数。常用 k=60                          |
| 置信度的 retrieval_score 归一化 | SDD 说"归一化 0-1"，具体方法需定                             |
| consistency_score 怎么算        | SDD 说"无矛盾为 1"，具体算法需定                             |
| 日志落库还是落文件              | SDD 8.4 说记录，但没说存哪。Demo 建议先落文件 + 关键日志入库 |

**原则**：遇到这些空白，**先问我，不要自己拍板**，避免做出来跟预期不符。

------

## 10. 文档里引用的本地资源（忽略）

SDD 2.5.3 引用了：

text

```
![](D:\hqyj_ai\project\知答企业问答系统\...业务流程图.png)
```



**这张图不存在**，忽略即可，不要尝试读取或处理。

------

## 11. 分批推进的验收标准

每轮结束后，你需要能回答"怎么验证"。参考：

| 轮次 | 交付物          | 验证方式                                  |
| :--- | :-------------- | :---------------------------------------- |
| 1    | 阅读 + 分批计划 | 复述准确，计划合理                        |
| 2    | 骨架            | `pip install -r requirements.txt` 成功    |
| 3    | 数据库          | 跑初始化脚本，SQLite 文件生成，表结构正确 |
| 4    | 模拟数据        | 生成脚本能跑，数据文件有内容              |
| 5    | RAG             | 能给一个 query，返回带权限过滤的 Top-5    |
| 6    | MCP 工具        | 每个工具能独立调用，权限校验生效          |
| 7    | Agent           | 给定输入，能跑完整 State 流转             |
| 8    | API             | 接口能返回符合 SDD 5.2 格式的响应         |
| 9    | 前端            | 页面能打开，能发消息                      |
| 10   | 全链路          | SDD 14.3 演示案例能跑通                   |

------

## 12. 最后的提醒

1. **SDD 是权威，但有坑**：本文档修正的地方以本文档为准，其余以 SDD 为准。
2. **遇到空白先问**：SDD 没写清的地方（见第 9 节），先问我再动手。
3. **分批推进**：不要一口气搭完，每轮验证后再继续。
4. **不要臆断**：任何不确定的地方，先问，不要自己加需求或改设计。
5. **敏感信息**：API Key、密码等只放 `.env`，不进代码、不进 git。

```
## 13. 三人协作的技术约定

### 13.1 公共接口冻结时间点

以下内容一旦确定，**改动必须通知全组**：

| 内容 | 冻结时机 | 负责人 |
|---|---|---|
| 数据库表结构（SDD 第 4 章） | 第 3 轮结束 | B |
| API 请求/响应 schema（SDD 第 5 章） | 第 5 轮前 | C |
| LangGraph State 字段（SDD 14.5） | 第 6 轮前 | A |
| MCP 工具入参/出参（SDD 第 6 章） | 第 5 轮前 | B |
| `.env` 配置项 | 第 2 轮结束 | A |

**冻结后要改**：先在群里同步，三方确认后一次性改完，不要各改各的。

### 13.2 模块间的"契约"

三人分头开发，靠**接口契约**解耦。每个模块交付时，必须提供：

- **输入**：明确的参数结构（dict / pydantic model）
- **输出**：明确的返回结构
- **错误**：可能的错误码
- **示例**：一段能跑的调用示例

举例（A 交付 RAG 模块给 C 用）：
```python
# src/rag/retriever.py 对外接口
def hybrid_retrieve(
    query: str,
    user_role: str,
    endpoint: str,
    top_k: int = 5,
) -> List[Dict]:
    """
    返回：
    [
      {
        "chunk_id": str,
        "doc_id": str,
        "content": str,
        "source": str,
        "version": str,
        "score": float,
      },
      ...
    ]
    错误：
      - 检索为空 → 返回 []
      - 权限过滤后为空 → 返回 []
    """
```



**C 不需要知道 A 内部怎么实现**，只要按契约调用即可。

### 13.3 联调顺序

按依赖关系，从底层往上联调：

text

```
第 1 阶段：B 交付 数据库 + 模拟数据
   ↓
第 2 阶段：A 交付 RAG（依赖数据）
   ↓
第 3 阶段：B 交付 MCP 工具（依赖数据）
   ↓
第 4 阶段：A 交付 Agent（依赖 RAG + MCP）
   ↓
第 5 阶段：C 交付 API（依赖 Agent）
   ↓
第 6 阶段：C 交付 前端（依赖 API）
   ↓
第 7 阶段：三方一起跑通 SDD 14.3 演示案例
```



**每个阶段结束**，交付方要提供：

- 一份可运行的示例（脚本或 curl）
- 对应的验证方式

### 13.4 每日同步

- **每天结束**：各自 push 到自己的 feature 分支
- **每天开始**：`git pull develop`，看别人的进展
- **每 2 天**：开一次 15 分钟短会，对齐接口、暴露阻塞
- **联调阶段**：每天合并一次 `develop`，跑一次全链路

### 13.5 代码 review 重点

PR 合并前，review 人重点看：

- 是否越界改了**别人负责的目录**
- 是否遵守了**权限前置过滤**（A 的代码）
- 是否遵守了**MCP 二次校验**（B 的代码）
- 是否遵守了**统一返回格式**（C 的代码）
- 是否把**敏感信息写进了代码**（所有人）

### 13.6 给 Claude 的协作指令

三人各自用 Claude Code 时，建议在各自分支上，让 Claude 遵守：

> "你只负责修改我指定的目录，不要动其他目录的文件。如果发现必须改公共文件，先告诉我，不要直接改。"

这样避免三人同时让 Claude 改 `src/config/` 之类的公共文件，造成冲突