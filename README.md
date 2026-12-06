# 知答 —— 电商企业双端智能问答 Agent 系统

> 面向电商企业的双端智能问答 Agent 系统（Demo 版）。
> - **消费者端**：AI 客服，覆盖售前 / 物流 / 退换货 / 价保 / 投诉
> - **员工端**：企业知识助手，总调度 + 售后纠纷 / 运营规则 / 新人培训三个业务 Agent，命中多个意图时并行取证、统一汇总生成
>
> 两端共享同一套 RAG 检索、MCP 工具、大模型、向量库能力，但**权限体系、话术风格、数据隔离、输出要求各自独立**。

## 项目文档（唯一权威）

| 文档 | 说明 |
| --- | --- |
| `SDD.md` | 系统设计文档 V2.0（架构 / 模块 / 数据 / 接口 / MCP / Agent / 测试） |
| `SDD-SUPPLEMENT.md` | SDD 补充说明（修正与未写清之处，与 SDD 冲突时**以本文件为准**） |
| `TASKS.md` | 三人分工任务清单（A 架构/RAG/权限/Agent；B MCP/数据/数据库/脚本；C API/前端/测试/文档） |
| `docs/api.md` | API 接口文档（成员 C 维护） |
| `docs/deployment.md` | 部署文档（成员 C 维护） |
| `docs/demo-script.md` | 演示脚本与话术（成员 C 维护） |

## 技术栈

| 组件 | 选型 | 备注 |
| --- | --- | --- |
| 后端 | Python 3.10+ / FastAPI | 异步 API |
| Agent 编排 | LangGraph（最新稳定版） | 不要用 SDD 里的 0.2.0 |
| 大模型 | DeepSeek API（OpenAI 兼容） | 主模型；备选 Claude |
| Embedding | bge-large | 中文向量 |
| 向量库 | FAISS（Demo） | 生产用 Milvus |
| 数据库 | SQLite（Demo 起步） | 生产用 PostgreSQL，代码可切换 `DB_TYPE` |
| 前端 | Vue3 + Vite + Element Plus | 消费者端(5173) + 员工端(5174) 两个独立项目 |

> 依赖版本以实际能装上的最新兼容版为准（见 `requirements.txt`），不照抄 SDD 11.1 的固定版本。

## 快速启动

### 1. 后端

```bash
# 项目根目录
python -m venv venv
# Windows: venv\Scripts\activate
source venv/bin/activate
pip install -r requirements.txt

# 启动 API（默认 8000 端口）
uvicorn src.api.main:app --reload --port 8000
```

- API 文档：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/health>

> **当前阶段说明**：Demo 内存引擎模式下，后端可独立启动（无需数据库/向量库/大模型）。
> A（RAG/Agent）、B（数据库/MCP）模块交付后，按 `docs/api.md` 的「联调 TODO」清单替换即可。

### 2. 前端

```bash
# 消费者端（端口 5173）
cd frontend/consumer
npm install
npm run dev

# 员工端（端口 5174）
cd frontend/employee
npm install
npm run dev
```

- 消费者端：<http://localhost:5173/consumer/chat>（登录/注册页：<http://localhost:5173/login>）
- 员工端：<http://localhost:5174/login>

> 前端已配置开发代理：`/api` 前缀请求转发到 `http://127.0.0.1:8000`。

### 3. 登录与注册

**消费者端**（<http://localhost:5173/login>）
- 页面提供「登录 / 注册」两个 Tab，游客可不登录直接浏览商城。
- **登录**：输入账号 + 密码；演示账号 `consumer_001`，密码 `123456`。
- **注册**：设置账号 + 密码（最少 6 位，需确认密码），注册成功自动登录并跳转首页。
- Demo 说明：注册账号存后端内存（`demo_data.USERS`），**后端重启后注册的账号会丢失**，需重新注册；演示账号不受影响。

**员工端**（<http://localhost:5174/login>）
- 输入账号 + 密码登录；员工账号由管理员分配，不支持自助注册。
- 演示账号见下方表格，密码统一 `123456`。

### 4. 演示账号（密码统一 `123456`）

| 角色 | 账号 |
| --- | --- |
| 消费者 | `consumer_001` ~ `consumer_005`（也可在消费者端自行注册） |
| 客服 | `kefu_001` / `kefu_002` |
| 运营 | `yunying_001` |
| 新人 | `xinren_001` |
| 管理员 | `admin_001` |

## 运行测试

```bash
# 项目根目录（需已安装 requirements.txt）
python -m pytest tests -q                # Linux/macOS
```

当前 59 个用例：消费者/员工/管理接口、统一返回格式、RBAC 越权、消费者身份、多智能体并行调度、性能冒烟。

## 评测（Golden Set 回归）

```bash
PYTHONPATH=. venv/bin/python scripts/eval/run_eval.py --judge        # 全量 34 条用例 + LLM 裁判
PYTHONPATH=. venv/bin/python scripts/eval/run_eval.py --tags 权限隔离 # 单场景
```

| 文件 | 用途 |
| --- | --- |
| `docs/eval-guide.md` | 评测集规范：字段、覆盖矩阵、指标门槛、维护机制 |
| `docs/eval-report.md` | 最新评测报告（指标、失败归因、待办） |
| `data/eval/golden_set.jsonl` | 34 条用例（消费者 / 员工 / 多意图 / 权限） |
| `data/eval/results/` | 逐条明细、聚合指标、报告底稿 |

> 改 Prompt、检索参数、置信度阈值或知识库文档后，跑一遍全量并留档对比，不要凭感觉判断「变好了」。

## 目录结构

```
zhida/
├── src/
│   ├── api/                 # ★成员C：FastAPI 入口、路由、schemas、鉴权、Demo引擎
├── frontend/
│   ├── consumer/            # ★成员C：消费者端（Vite）
│   └── employee/            # ★成员C：员工端 + 管理后台（Vite）
├── tests/                   # ★成员C：API/RBAC/消费者鉴权/性能测试
├── docs/                    # ★成员C：api/deployment/demo-script/architecture/database/mcp
├── SDD.md / SDD-SUPPLEMENT.md / TASKS.md / CLAUDE.md
└── requirements.txt
```

## 关键设计约束（开发必读）

1. **权限两层校验**：RAG 检索**前置过滤**（召回阶段按 `user_role` 过滤）+ MCP 工具**二次校验**；越权写审计日志。
2. **Agent 访问数据**：只能通过 MCP 工具访问业务数据，禁止直连数据库；禁止绕过 RAG 直接调大模型；前端禁止直连数据库/MCP。
3. **大模型输出**：必须基于检索上下文，禁止无依据生成；员工端回答必须附引用；消费者端投诉/纠纷直接转人工；置信度 <0.4 员工端提示人工复核、消费者端转人工。
4. **统一返回格式**：`{"code": 0, "message": "success", "data": {...}, "trace_id": "xxx"}`，错误码严格按 SDD 5.3。
5. **MCP 工具全部只读**：Demo 不允许写业务数据。
6. **敏感信息**：API Key、JWT 密钥只放 `.env`（如 `JWT_SECRET`），不进代码、不进 git。

## 协作规范（详见 TASKS.md / CLAUDE.md）

- 分支模型：`main` ← `develop` ← `feature/*`；每人只在自己目录改代码，跨模块先沟通。
- 公共文件（`requirements.txt`、`.env.example`、`README.md`、`SDD*`、`src/config/`、`src/api/schemas/`）改动前先群里同步。
- 提交信息用 Conventional Commits：`feat(api): ...` / `fix(permissions): ...` / `docs(api): ...`。
