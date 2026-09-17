# 知答 部署文档（Demo）

> 维护人：成员 C · 依据：SDD 11（部署设计）+ SDD-SUPPLEMENT 1（环境依赖修正）
> 当前状态：Demo 内存引擎模式（后端不依赖数据库/向量库/大模型即可启动）

## 1. 环境要求

| 依赖 | 版本 |
| --- | --- |
| Python | 3.10+（本机验证 3.14.7 可运行） |
| Node.js | 18+（本机验证 v22.23.2） |
| npm | 随 Node（本机 10.9.8） |
| git | 2.40+（可选，A 负责建仓） |

## 2. 后端部署

### 2.1 创建虚拟环境并安装依赖

```bash
# Windows PowerShell
cd <项目根目录>
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt

# Linux / WSL
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2.2 配置 .env（可选）

```env
# 鉴权（不配置则使用 Demo 默认密钥，仅限本地）
JWT_SECRET=your_secret_here
# 日志目录（可选，默认 logs/）
LOG_DIR=logs
```

> 生产/联调阶段按 SDD 11.3 补充：`DEEPSEEK_API_KEY`、`DB_TYPE`、`VECTOR_STORE_PATH`、`EMBEDDING_MODEL` 等（由 A/B 提供配置项清单后统一）。

### 2.3 启动 API

```bash
uvicorn src.api.main:app --reload --port 8000
```

验证：

```bash
curl http://127.0.0.1:8000/health          # {"status":"ok"}
curl http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d '{"username":"admin_001","password":"123456"}'
```

- Swagger 文档：http://127.0.0.1:8000/docs
- 日志文件：`logs/api.log`（含 trace_id）

## 3. 前端部署

两个独立 Vite 项目：

```bash
# 消费者端（5173）
cd frontend/consumer
npm install
npm run dev

# 员工端（5174）
cd frontend/employee
npm install
npm run dev
```

- 消费者端：http://localhost:5173/consumer/chat
- 员工端：http://localhost:5174/login（演示账号见 README）

> 开发代理：两个项目的 `vite.config.js` 已将 `/api` 转发到 `http://127.0.0.1:8000`。
> 若后端不在 8000，修改对应 `target`。

## 4. 生产构建（可选）

```bash
cd frontend/consumer && npm run build    # 产物 dist/
cd frontend/employee && npm run build
```

## 5. 运行测试

```bash
# 项目根目录
.\venv\Scripts\python -m pytest tests -q
```

## 6. 联调后补充步骤（A/B 交付后）

| 步骤 | 内容 | 负责 |
| --- | --- | --- |
| 1 | `scripts/init_db.py` 建库（SQLite → `data/zhida.db`） | B |
| 2 | `scripts/generate_mock_data.py` 生成模拟数据 | B |
| 3 | `scripts/ingest_documents.py` 文档分块 + 向量化入库（FAISS） | A |
| 4 | 配置 `.env`：`DB_TYPE`、`DEEPSEEK_API_KEY` 等 | A |
| 5 | 替换 `src/api/demo_engine.py` 为真实 Agent 调用（见 `docs/api.md` §9） | C+A |
| 6 | 全链路跑通 SDD 14.3 十个演示案例 | 三方 |

## 7. 常见问题

| 问题 | 处理 |
| --- | --- |
| `bcrypt`/`passlib` 报错 | 新版 bcrypt 与 passlib 1.7.4 不兼容；本项目已直接使用 `bcrypt` 库并做 72 字节截断，无需 passlib |
| 前端 `vite` 命令找不到 | `node_modules/.bin` 缺 Windows 启动器（如从 WSL 复制）→ 执行 `npm ci` 重装 |
| 端口占用 | 默认 8000/5173/5174；后端 `--port` 改端口后同步改 vite 代理 target |
| 中文乱码 | 文本文件统一 UTF-8；PowerShell 下用 `-Encoding UTF8` 读写 |
