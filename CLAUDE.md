# 知答 — 电商企业双端智能问答Agent系统

## 项目定位
面向电商企业的双端智能问答 Agent 系统：
- **消费者端**：AI 客服，覆盖售前/物流/退换货/价保/投诉
- **员工端**：企业知识助手，总调度 + 售后纠纷/运营规则/新人培训三个业务 Agent

两端共享同一套 RAG 检索、MCP 工具、大模型、向量库能力，但**权限体系、话术风格、数据隔离、输出要求各自独立**。

---

## 开发依据（唯一权威）
**所有实现必须以项目根目录的 `SDD.md` 为准**，它是系统设计文档 V2.0。

优先级顺序：
1. `SDD.md` 第 1.3 节「建设范围与交付边界」— 决定做什么、不做什么
2. `SDD.md` 第 14.1 节「工程目录结构」— 决定目录和文件
3. `SDD.md` 第 4 章「数据设计」— 决定表结构
4. `SDD.md` 第 5 章「接口API设计」— 决定接口
5. `SDD.md` 第 7 章 + 14.5 节「State 定义」— 决定 Agent 编排

**当本文档与 SDD.md 冲突时，以 SDD.md 为准；当 SDD.md 内部有歧义时，先问我，不要自行臆断。**

---

## 当前阶段：Demo 版本

- 交付周期：**8 天 Demo**
- 只实现 SDD 1.3.1 中标记 ✅ 的功能
- 只模拟 SDD 1.3.2 中标记 ⚠️ 的部分（用本地模拟数据，不对接真实系统）
- **绝不实现** SDD 1.3.3 中标记 ❌ 的任何内容（多租户、语音、移动端、多语言、主动营销、个性化推荐等）

---

## 技术栈约束

| 组件       | 选择                        | 备注                                |
| ---------- | --------------------------- | ----------------------------------- |
| 语言       | Python 3.10+                | 后端主语言                          |
| Web 框架   | FastAPI                     | 异步 API                            |
| Agent 编排 | LangGraph                   | 用最新稳定版，不要用 SDD 里的 0.2.0 |
| 大模型     | DeepSeek API（OpenAI 兼容） | 主模型；备选 Claude                 |
| Embedding  | bge-large                   | 中文向量                            |
| 向量库     | FAISS（Demo）               | 生产才用 Milvus                     |
| 数据库     | **SQLite（Demo 起步）**     | SDD 允许降级；生产用 PostgreSQL     |
| 前端       | Vue3 + Vite + Element Plus  | 消费者端 + 员工端分开               |
| Node       | 18+                         |                                     |

**依赖版本以实际能装上的最新兼容版为准，不照抄 SDD 11.1 的固定版本号。**

---

## 目录结构
严格按 `SDD.md` 第 14.1 节创建。不要自己发挥、不要多建目录、不要少建目录。

---

## 关键设计约束（务必遵守）

### 1. 权限：两层校验，缺一不可
- **RAG 检索前置过滤**（SDD 3.4.4）：在**召回阶段**按 `user_role` 过滤 chunk 的 `allowed_roles`，不是生成后再过滤
- **MCP 工具二次校验**（SDD 6.x）：MCP 内部再次校验 `user_role`
- 所有越权尝试写入审计日志

### 2. Agent 访问数据的方式
- Agent **只能**通过 MCP 工具访问业务数据，**禁止直连数据库**
- Agent **禁止**绕过 RAG 直接调大模型
- 前端**禁止**直连数据库或 MCP

### 3. 大模型输出
- 必须基于检索上下文，**禁止无依据生成**
- 员工端回答**必须**附原文引用（reference_list）
- 消费者端投诉/纠纷类**直接转人工**，不自行答复
- 置信度 < 0.4：员工端提示「建议人工复核」，消费者端转人工

### 4. 置信度公式（SDD 3.4.5）

confidence = 0.4 * retrieval_score + 0.3 * coverage_score + 0.3 * consistency_score

阈值：>0.7 高 / 0.4–0.7 中 / <0.4 低

### 5. 混合检索（SDD 3.4.3）
向量 Top-20 + BM25 Top-20 → RRF 融合 → 取 Top-5

### 6. LangGraph State
用 SDD 14.5 的定义。**注意**：多节点合并字段（如 `tools_called`、`retrieval_result`）建议用 `Annotated[list, operator.add]`，避免状态被覆盖。

### 7. MCP 工具全部只读
Demo 阶段不允许任何写业务数据的操作。

---

## 已知需要修正 / 忽略的地方

| 位置      | 问题                                      | 处理方式                                                     |
| --------- | ----------------------------------------- | ------------------------------------------------------------ |
| SDD 2.5.3 | 引用了本地图片 `D:\hqyj_ai\...png`        | 图片不存在，忽略                                             |
| SDD 11.1  | `langgraph==0.2.0`、`openai==1.30.0` 过旧 | 用最新兼容版                                                 |
| SDD 11.1  | 依赖里没有 DeepSeek SDK                   | DeepSeek 走 OpenAI 兼容接口即可                              |
| SDD 14.5  | `TypedDict` 多节点合并问题                | 用 `Annotated` 修正                                          |
| SDD 1.3.2 | 大模型写「DeepSeek API」                  | 代码里调 DeepSeek，与此项目 Claude Code 的配置是两回事，不要混 |

---

## 工作方式（重要）

**分批推进，不要一口气搭完整个项目。**

### 每轮开始前
1. 先说明这一轮要做什么、涉及哪些文件
2. 等我确认后再动手
3. 不确定的地方先问我，不要臆断

### 每轮结束后
1. 列出创建/修改了哪些文件
2. 说明怎么验证（命令 + 预期结果）
3. 等我验证通过，再开始下一轮

### 推荐的推进顺序
1. 读 SDD + 复述理解 + 给分批计划（**不写代码**）
2. 搭骨架：目录 + requirements.txt + .env.example + config
3. 数据库模型 + 初始化 SQL
4. 模拟数据生成脚本
5. RAG 模块（核心，重点验证前置过滤）
6. MCP 工具（4 类）
7. Agent（LangGraph，双端）
8. API 层（FastAPI 路由）
9. 前端（消费者端 + 员工端）
10. 全链路跑通 + 测试

### 代码风格
- 中文注释（关键逻辑必须注释）
- 函数职责单一，对应 SDD 里的模块边界
- 错误码严格按 SDD 5.3 全局错误码规范
- 日志按 SDD 8.4 分类

---

## 环境说明

- 开发环境：WSL2 Ubuntu 22.04
- 项目路径：`~/projects/enterprise-kb-qa`
- 大模型 API Key 等敏感信息放 `.env`，**不要写进代码**
- `.env` 已在 `.gitignore` 中

---

## 不要做的事

- ❌ 不要实现 SDD 1.3.3 里的 ❌ 项

- ❌ 不要直连数据库（Agent 层）

- ❌ 不要跳过 RAG 前置权限过滤

- ❌ 不要绕过 MCP 二次校验

- ❌ 不要编造数据或代码里硬编码 API Key

- ❌ 不要一次改超过一个模块

- ❌ 不要在未经确认的情况下删除已有文件

  # 团队分工

  ```
  ## 团队协作（3 人 + Git）
  
  ### 成员与分工
  
  | 成员 | 代号 | 负责模块 | 主要目录 |
  |---|---|---|---|
  | 陆文敏 | **A** | 架构 / RAG / 权限 / Agent 引擎 | `src/rag/`、`src/permissions/`、`src/agents/`、`src/llm/` |
  | 成员B | **B** | MCP 工具 / 数据 / 数据库 / 脚本 | `src/mcp_tools/`、`src/db/`、`scripts/`、`data/` |
  | 成员C | **C** | API / 前端 / 测试 / 文档 | `src/api/`、`frontend/`、`tests/`、`docs/` |
  
  **职责边界**：每个人**只在自己负责的目录里改代码**。跨模块改动先沟通，不要直接改别人的目录。
  
  ### 共享文件（改动必须协调）
  
  以下文件**多人会碰**，改动前先在群里说一声，改完立刻 push：
  
  - `requirements.txt`
  - `.env.example`
  - `README.md`
  - `CLAUDE.md` / `SDD.md` / `SDD-SUPPLEMENT.md`
  - `src/config/`（配置、常量、提示词）
  - `src/api/schemas/`（接口模型，前后端共用）
  
  ### Git 分支模型
  ```

  

  main ← 稳定分支，只接受 PR 合并，不直接 push
  ↑
  develop ← 集成分支，日常合并到这里
  ↑
  feature/* ← 每人自己的功能分支

  text

  ```
  **分支命名规范**：
  ```

  

  feature/A-rag-retriever # A 做 RAG 检索
  feature/B-mcp-ticket-tool # B 做工单工具
  feature/C-employee-chat-api # C 做员工端接口
  fix/A-prefilter-empty-result # 修 bug
  docs/C-api-doc # 文档

  text

  ```
  **提交信息规范**（Conventional Commits）：
  ```

  

  feat(rag): 实现向量+BM25混合检索
  fix(permissions): 修正前置过滤空结果错误码
  docs(api): 补充员工端接口说明
  chore(deps): 升级 langgraph 到最新版

  text

  ```
  ### 日常协作流程
  
  1. 每天开工先同步：
     ```bash
     git checkout develop
     git pull
     git checkout -b feature/<你的分支名>
  ```

  

  1. 写完一个**可独立验证**的小功能就 commit，不要攒一大堆
  2. 完成一个功能后 push 并开 PR 到 `develop`
  3. PR 需要**至少 1 人 review** 才能合并
  4. `develop` 稳定后由 A 合并到 `main`

  ### 冲突预防规则（重要）

  - **不要两个人同时改同一个文件**，尤其是 `src/config/`
  - 公共接口（函数签名、API schema、State 字段）一旦定下，改动必须**先通知另外两人**
  - 每个人负责的目录加一个 `.gitkeep` 占位，避免目录空着不被 git 跟踪
  - 遇到冲突不要乱删，先沟通再解决

  ### Claude Code 协作注意

  - **每次让 Claude 改代码前，先 `git status` 确认工作区干净**
  - **让 Claude 动手前，先 commit 当前进度**，方便回退
  - **不要让 Claude 跨模块大改**，尤其不要让它动别人负责的目录
  - 每次让 Claude 做一件事，做完你验证、commit，再做下一件