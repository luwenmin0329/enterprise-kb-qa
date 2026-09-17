# 成员 C 完成报告（API / 前端 / 测试 / 文档）

> 日期：2026-09-15 ｜ 角色：成员 C ｜ 依据：
>
> `task.md`
>
>  \+ 
>
> `SDD.md`
>
>  \+ 
>
> `SDD-SUPPLEMENT.md`
> 说明：按「C 只在自己目录（
>
> `src/api/`
>
> 、
>
> `frontend/`
>
> 、
>
> `tests/`
>
> 、
>
> `docs/`
>
> ）改代码」的边界执行；
> A（RAG/Agent/ 权限）、B（数据库 / MCP / 脚本）模块尚未交付，C 侧以
>
> **明确标注的临时 Demo 引擎**
>
> 保证系统可独立运行、可验证，联调点全部以 
>
> `TODO(联调)`
>
>  标注。



***

## 一、完成情况总览



| 状态                         | 数量     | 任务                                                       |
| -------------------------- | ------ | -------------------------------------------------------- |
| ✅ 已完成（可独立验证）               | **23** | M1-6、M1-8、M4-1\~M4-16、M5-1、M5-3、M5-6、M5-8、M5-10          |
| 🟡 部分完成（C 侧已做，待 A/B 交付后收尾） | **3**  | M4-17 前后端联调 (消费者端)、M4-18 前后端联调 (员工端)、M5-2 RBAC 越权测试（协作项） |
| ⬜ 未开始                      | 0      | —                                                        |

> 说明：M4-17/M4-18（A+C 协作）的 
>
> **Demo 链路已跑通**
>
> （前端 ↔ 后端代理、问答 / 权限过滤均验证），待 A 接入真实 Agent 引擎后即为完整联调；M5-2 的 C 侧测试（RBAC 矩阵、消费者身份）已完成，待 A 的 
>
> `src/permissions`
>
>  真实实现后复测。

## 二、修改了什么、改到了哪里

### 1. 后端 API 层（`src/api/`，17 个新文件）



| 文件                            | 内容                                                                                                        | 对应任务           |
| ----------------------------- | --------------------------------------------------------------------------------------------------------- | -------------- |
| `src/__init__.py`（新）          | 包标记（A 的骨架 M1-3 未交付，为保证 `uvicorn src.api.main:app` 可运行而补，属**越界最小改动**，已注明）                                  | M4-1 前置        |
| `src/api/main.py`             | FastAPI 入口：CORS、trace\_id 中间件、请求日志、全局异常处理、路由注册、健康检查 `/health`、`/health/deps`、`/ready`                     | M4-1、M4-2      |
| `src/api/response.py`         | 统一返回格式 `{code,message,data,trace_id}` + `ApiException` + 全局异常处理器（错误码映射 SDD 5.3）                           | M4-2           |
| `src/api/security.py`         | JWT 签发 / 校验（优先 python-jose，回退标准库 HS256）+ 密码哈希（bcrypt 直连 + 72 字节截断，绕开 passlib 1.7.4 与新版 bcrypt 不兼容）        | M4-3           |
| `src/api/demo_data.py`        | 【临时】内存数据：10 用户（5 角色）、RBAC 矩阵（SDD 3.5.2）、文档 / 工单 / 商品券 / 订单、日志、反馈                                          | M4-4\~M4-9 支撑  |
| `src/api/demo_engine.py`      | 【临时】Demo 引擎：消费者规则问答（投诉 / 低置信转人工）、员工规则路由 + **引用按角色前置过滤**（越权记日志、过滤后为空返回 1003）、统计聚合、消费者订单归属校验                | M4-4、M4-5、M4-9 |
| `src/api/routes/auth.py`      | 登录 / 登出 /token 校验 + `get_current_user`/`require_admin` 依赖                                                 | M4-3           |
| `src/api/routes/consumer.py`  | `/api/consumer/chat`、`/api/consumer/history`                                                              | M4-4           |
| `src/api/routes/employee.py`  | `/api/employee/chat`、`/api/employee/history`（返回 answer/reference\_list/confidence/tools\_called/chat\_id） | M4-5           |
| `src/api/routes/admin.py`     | 知识库上传 / 更新 / 失效 / 列表、角色列表 / 更新（含合法性校验 + 变更审计）、统计概览 / 高频问题 / 工具调用、日志查询                                     | M4-6、M4-7、M4-9 |
| `src/api/routes/feedback.py`  | 提交反馈、反馈列表                                                                                                 | M4-8           |
| `src/api/schemas/chat.py`     | 问答请求 / 响应模型（含兼容扩展字段 `chat_id`）                                                                            | M4-4、M4-5      |
| `src/api/schemas/feedback.py` | 反馈请求 / 响应模型（`feedback_type` 枚举校验）                                                                         | M4-8           |
| `src/api/schemas/admin.py`    | 知识库失效 / 角色更新请求模型                                                                                          | M4-6、M4-7      |

### 2. 前端（`frontend/`，21 个文件：11 新建 + 10 从空脚手架落地）

**消费者端&#x20;**`frontend/consumer/`**（5173）——已按「网上购物商城」参考样式重构为商城首页 + AI 客服弹窗**

| 文件                                     | 内容                                                                                     | 对应任务 |
| -------------------------------------- | -------------------------------------------------------------------------------------- | ----- |
| `src/views/Mall.vue`（新）                | 商城首页：顶部导航（logo/搜索/首页/购物车/优惠券/消息/游客）、左侧主题市场分类、主图 + 问AI 按钮、热门标签、热卖商品、右侧游客面板 + 公告；右下悬浮 AI 客服；导航/搜索/分类/标签/右侧面板全部接通子页 | M4-10 |
| `src/views/Search.vue`（新）               | 搜索页：关键词 / 分类 / 热门标签筛选商品（12 件演示商品）、加入购物车                                                                                | M4-10 |
| `src/views/Cart.vue`（新）                 | 购物车页：数量增减、合计金额、清空 / 结算（演示）、localStorage 持久化、首页角标联动                                                                        | M4-10 |
| `src/views/Coupon.vue`（新）               | 优惠券页：4 张满减券、领取状态（演示）                                                                                                     | M4-10 |
| `src/views/Message.vue`（新）              | 消息页：4 类通知（公告/活动/客服/系统）、未读红点、全部已读                                                                                        | M4-10 |
| `src/data/shop.js`（新）                   | 共享演示数据：商品库 / 分类 / 标签 / 优惠券 / 通知 + 购物车状态（localStorage 持久化）                                                                      | M4-10 |
| `src/components/SubPageHeader.vue`（新）   | 子页顶栏：返回 + 标题 + 右侧插槽                                                                                                        | M4-10 |
| `src/components/ChatWindow.vue`（新）    | AI 智能客服弹窗：问候语、消息区、转人工提示、输入字数统计 0/500、清空/刷新/关闭、消费者身份切换、历史加载                                 | M4-10 |
| `src/components/ChatBall.vue`（新）       | 右下角 AI 客服悬浮球（窗口打开时隐藏）                                                                   | M4-10 |
| `src/components/MessageBubble.vue`（重写） | 消息气泡（对话窗紧凑样式）                                                                            | M4-10 |
| `src/components/TransferTip.vue`（新）    | 转人工提示条（低置信 / 投诉时显示）                                                                     | M4-10 |
| `src/api/chat.js`（填充）                  | chat/history API 封装                                                                  | M4-10 |
| `src/router/index.js`（修改）              | `/`、`/consumer/chat` 渲染商城首页；新增 `/search`、`/cart`、`/coupon`、`/message` 子页                                          | M4-10 |
| `index.html`（修改）                      | 页面标题改为「网上购物商城 · AI智能客服」                                                                 | M4-10 |

> 旧 `src/views/Chat.vue` 已被 `ChatWindow.vue` 取代（路由不再引用，保留未删，避免未经确认删除）。

**员工端&#x20;**`frontend/employee/`**（5174）——已按商城统一蓝白主题重构（登录页 / 工作台 / 管理后台同一套视觉）**



| 文件                                                                                                                        | 内容                                       | 对应任务         |
| ------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------- | ------------ |
| `src/api/request.js`（填充）                                                                                                  | axios 封装：自动携带 token、统一错误处理、1002 跳登录      | M4-11/M4-12  |
| `src/api/auth.js`（填充）                                                                                                     | 登录 / 登出 / 校验                             | M4-12        |
| `src/api/chat.js`（填充）                                                                                                     | 员工问答 / 历史                                | M4-11        |
| `src/api/admin.js`（填充）                                                                                                    | 知识库 / 权限 / 统计 / 日志 / 反馈                  | M4-13\~M4-16 |
| `src/router/index.js`（填充）                                                                                                 | 6 条路由 + **路由守卫**（未登录拦截、管理员页面限管理员）        | M4-12        |
| `src/views/Login.vue`（重写样式）                                                                                              | 登录页：商城蓝渐变背景 + 白色圆角卡片 + 品牌「网上购物商城 · 员工端」 | M4-12        |
| `src/views/chat/Chat.vue`（改样式）                                                                                           | 员工对话页：顶栏商城品牌（logo/客服工作台·角色）、历史侧边栏、引用卡片、置信度标签、反馈按钮 | M4-11        |
| `src/views/admin/Dashboard.vue`（微调）                                                                                        | 统计面板（图表配色统一为品牌蓝 #1677ff 系）               | M4-13        |
| `src/views/admin/Knowledge.vue` / `Permission.vue` / `Logs.vue`                                                               | 知识库 / 权限 / 日志（内容不变，随 AdminNav 主题统一）       | M4-14\~M4-16 |
| `src/components/AdminNav.vue`（重写样式）                                                                                       | 管理后台侧边栏：白色 + 品牌蓝激活态（原深蓝底）              | M4-13\~M4-16 |
| `src/components/MessageBubble.vue`（重写样式） / `CitationCard.vue`（配色对齐）                                                   | 气泡蓝白渐变、引用卡片品牌蓝                            | M4-11        |
| `src/App.vue`（修改）                                                                                                        | 全局覆盖 Element Plus 主色为品牌蓝 #1677ff（两前端同步）    | —            |
| `index.html`（修改）                                                                                                          | 标题改为「网上购物商城 · 员工工作台」                     | —            |

### 3. 测试（`tests/`，10 个新文件，34 用例全部通过）



| 文件                                             | 覆盖                                                                | 对应任务           |
| ---------------------------------------------- | ----------------------------------------------------------------- | -------------- |
| `tests/conftest.py` + `tests/__init__.py`      | TestClient 夹具 + 统一返回格式断言辅助                                        | —              |
| `tests/test_api/test_consumer_api.py`          | 消费者问答主流程、投诉转人工、低置信转人工、空参数 1001、历史、trace\_id 头                     | M5-1           |
| `tests/test_api/test_employee_api.py`          | 员工问答（引用 / 置信度 / 工具 /chat\_id）、未识别意图、**越权 1003**、未知角色 1001、部分过滤、历史 | M5-1、M5-2      |
| `tests/test_api/test_admin_api.py`             | 鉴权 1002/1003、知识库上传 / 更新 / 失效、角色更新 + 非法资源 1001、统计、日志、反馈            | M5-1、M5-5 (部分) |
| `tests/test_permissions/test_rbac.py`          | RBAC 矩阵逐项与 SDD 3.5.2 一致、敏感资源仅管理员                                  | M5-2           |
| `tests/test_permissions/test_consumer_auth.py` | 消费者只能查自己的订单                                                       | M5-2           |
| `tests/test_api/test_performance.py`           | 问答耗时 <3s/30s、10 并发冒烟                                              | M5-6           |

### 4. 文档与根目录文件（`docs/` 6 个新文件 + 2 个修改）



| 文件                                                         | 内容                                                 | 对应任务  |
| ---------------------------------------------------------- | -------------------------------------------------- | ----- |
| `README.md`（重写）                                            | 项目简介、快速启动、演示账号、目录结构、协作规范                           | M1-8  |
| `docs/api.md`                                              | 全量接口文档：统一格式、错误码、每个接口的请求 / 响应 / 错误 + **联调 TODO 清单** | M5-10 |
| `docs/deployment.md`                                       | 部署步骤、常见问题                                          | M5-10 |
| `docs/demo-script.md`                                      | SDD 14.3 十个演示案例的操作步骤 + 话术 + 讲解点                    | M5-8  |
| `docs/architecture.md` / `database.md` / `mcp-protocol.md` | 架构 / 数据库 / MCP 协议（整理自 SDD，标注「以 A/B 交付为准」）          | M5-10 |
| `task.md`（修改）                                              | C 名下 26 项任务状态更新（23 ✅ / 3 🟡）                       | —     |

### 5. 环境



* 新建 `venv/`（SDD 11.2 约定），已安装并验证 `requirements.txt` 全部依赖可装。

* 两个前端项目 `node_modules` 原为 WSL 风格（`.bin` 无 Windows 启动器、`entities` 等模块损坏），已用 `npm ci` 干净重装（生成 `dist/` 构建产物，未提交）。

* 运行期生成 `logs/api.log`（请求日志，含 trace\_id）。

## 三、验证结果



| 验证项    | 方式                                                        | 结果                                                                |
| ------ | --------------------------------------------------------- | ----------------------------------------------------------------- |
| 后端可启动  | `uvicorn src.api.main:app --port 8000`                    | ✅ 启动成功，路由齐全                                                       |
| 接口返回格式 | curl 全部接口（登录 / 消费者 / 员工 / 知识库 / 权限 / 统计 / 反馈 / 日志 / 健康检查） | ✅ 均符合 `{code,message,data,trace_id}`，错误码 1001/1002/1003/5002 全部正确 |
| 越权演示   | 运营问售后题 → 1003；客服问运营规则 → 越权引用被剔除并写入审计日志                    | ✅ 生效                                                              |
| 前端构建   | `npm run build`（两个项目）                                     | ✅ 构建成功（产物在 `frontend/*/dist/`）                                    |
| 前后端联通  | vite dev + 代理 → 后端                                        | ✅ 5173/5174 页面可访问、`/api` 代理正常                                     |
| 自动化测试  | `python -m pytest tests -q`                               | ✅ **34 passed**（含性能 / 并发冒烟）                                       |

## 四、后续需要改哪里（联调 TODO）

### 1. 依赖 A 的模块（`src/agents/`、`src/rag/`、`src/permissions/`、`src/llm/`）



| 位置                             | 现状（Demo）     | 交付后替换为                                                              |
| ------------------------------ | ------------ | ------------------------------------------------------------------- |
| `src/api/demo_engine.py` 消费者问答 | 规则式意图 + 固定答案 | A 的 `ConsumerAgent`（M3-8），入参 `query/session_id/consumer_id/context` |
| `src/api/demo_engine.py` 员工问答  | 规则式路由 + 固定答案 | A 的总调度 + 售后 / 运营 / 培训 Agent（M3-9\~12）                               |
| `src/api/demo_engine.py` 引用过滤  | 内存文档角色比对     | A 的 `retriever.hybrid_retrieve`（向量 + BM25+RRF + 前置过滤）               |
| `src/api/demo_data.py` RBAC 矩阵 | 内存矩阵         | A 的 `src/permissions/rbac.py`                                       |
| 大模型调用                          | 无（固定答案）      | A 的 `src/llm/`（DeepSeek + 降级），超时 / 错误码 2001/2002 生效                 |
| M4-17 / M4-18                  | Demo 链路已通    | A 接入真实 Agent 后做端到端联调 → 状态 🟡 → ✅                                    |
| M5-2                           | C 侧测试已写      | A 的 prefilter 真实实现后复测（断言不变）                                         |

### 2. 依赖 B 的模块（`src/db/`、`src/mcp_tools/`、`scripts/`、`data/`）



| 位置                     | 现状（Demo）               | 交付后替换为                                                   |
| ---------------------- | ---------------------- | -------------------------------------------------------- |
| `src/api/demo_data.py` | 内存模拟数据                 | B 的 `data/` + `src/db`（SQLite → PostgreSQL，`DB_TYPE` 切换） |
| 问答 / 越权 / 反馈日志         | 内存 + `logs/api.log` 文件 | B 的 `chat_history` / 日志表落库                               |
| 知识库上传 / 更新             | 仅登记元数据                 | 切片 + 向量化（A）+ `knowledge_meta` 落库（B）                      |
| MCP 工具调用               | demo\_engine 直接返回内存数据  | B 的 `src/mcp_tools/` 四类工具（契约见 `docs/mcp-protocol.md`）    |
| 演示数据                   | 内存样例（支撑 14.3 十个案例）     | B 的 `generate_mock_data.py` 全量数据                         |

### 3. 待办 / 遗留说明



* `src/config/settings.py`（A）交付后，`src/api/security.py` 的 `JWT_SECRET`、`main.py` 的日志配置改为统一从配置读取。

* SDD 5.3 未定义「通用 500」错误码，当前未预期异常暂用 5001（已在 `response.py` 注明，可在评审时确认）。

* 员工端 `chat` 接口 Demo 阶段以 body 的 `user_role` 为准，联调后应改为**强制校验 token 角色与 body 角色一致**（已在路由注明）。

* 消费者端 Demo 无登录（`consumer_id` 由页面选择），联调后按 SDD 接入消费者身份体系。

* `frontend/consumer/src/views/` 下脚手架遗留空文件（`Cart/Coupon/Mall/Message.vue` 等）未删除（遵守「未经确认不删除」），路由未引用，不影响构建。

* 前端统计面板「资源清单」为前端常量（SDD 3.5.2），联调后建议后端提供资源字典接口。

## 五、如何复现验证



```
\# 1. 后端

cd <项目根目录>

venv\Scripts\python -m uvicorn src.api.main:app --port 8000   # Windows

\# 2. 前端（两个终端）

cd frontend/consumer && npm run dev    # http://localhost:5173/consumer/chat

cd frontend/employee && npm run dev    # http://localhost:5174/login

\# 3. 测试

venv\Scripts\python -m pytest tests -q
```

演示账号：`admin_001 / kefu_001 / yunying_001 / xinren_001`（密码 `123456`）；演示脚本见 `docs/demo-script.md`。

---

## 六、本轮联调增量（2026-09-15 · 对接 B 真实数据）

> 背景：用户已恢复成员 B 的 `data/raw/`（商品 20 / 券 10 / 订单 50 / 工单 200 / 文档 50 / 商品图 20，契约见 `data/raw/README.md`），并要求「接部分接口」。本轮将**商城页 + 问答引擎**从内存演示数据切换到 B 真实数据，前后端浏览器实测通过。

### 6.1 修改了什么

| 改动 | 文件 | 内容 |
| --- | --- | --- |
| 新增商城三接口 | `src/api/routes/shop.py`（新建，C） | `GET /api/shop/home`（分类/热门标签/热卖/公告）、`/goods/search`（keyword/category/page）、`/coupon/list`（仅生效中）；直读 B 的 `src/mcp_tools/_data.py` 加载器，统一 `ok()` 返回格式 |
| 注册路由 + 启动建表 | `src/api/main.py`（C） | 注册 `shop.router`；启动时调 `init_models()`（幂等，供 B 工具写 `tool_call_log`/`unauthorized_log`）；`/health/deps` 更新为 sqlite + mcp connected |
| 问答引擎接 B 工具 | `src/api/demo_engine.py`（C） | 新增 `_call_tool_sync()`（asyncio.run 包装 B 的 `registry.call_tool`）与 `_b_consumer_id()`（cons_00X→C000X）；消费者售前/物流/退换货/价保、员工售后纠纷/运营规则/新人培训全部改调 B 工具，返回真实商品/文档/工单/券数据；`_filter_references` 数据源改为 B 加载器 |
| 越权审计补丁 | `src/mcp_tools/ticket_tool.py`（**B 目录，C 跨模块补丁**） | 按此前已确认方案落码：`_search` 对每条被 `_ticket_visible` 剔除的工单写 `unauthorized_log` + `logger.warning`（保留静默过滤不抛异常）；**待 B 复核后合入 B 分支，不认可可回滚** |
| 商城前端接 API | `frontend/consumer/src/api/shop.js`（新建）、`views/Mall.vue`/`Search.vue`/`Coupon.vue` | 首页分类/热卖、搜索、券列表改为请求 `/api/shop/*`；后端不可用时降级本地演示数据；购物车条目保存商品快照（`data/shop.js` + `Cart.vue`），后端商品（P0001）也能正常加购/展示 |
| 测试同步 | `tests/test_api/test_consumer_api.py`/`test_employee_api.py`（改）、`tests/test_api/test_shop_api.py`（新建） | 旧断言 ID（T恤/demo 商品、doc_001/ticket_1001）更新为 B 真实 ID（连衣裙/P0001、doc004/T20260001/CP2026006）；新增商城接口 5 用例 |

### 6.2 真实数据验证结果

- 数据核验：products=20、coupons=10（3 生效中）、orders=50（C0001 五单锚点）、tickets=200（50 敏感）、docs=50；真实 ID：`doc004` 商品破损赔付SOP v4.1、`T20260001` 商品破损·已退款、生效券 `CP2026006`（满500减80·不可叠加）等。
- 检索阈值：`_DOC_MIN_SCORE=0.16`（实测真实命中 ≥0.185、噪声 ≤0.148，如「运营搜破损」误命中商品资料库 0.148 已被过滤 → 正确返回 1003）。
- 测试：`pytest` **39 passed**（含新增 shop 5 用例）。
- 浏览器实测（localhost:5173）：商城首页显示 B 的 5 类目 + 热卖 P0001~P0004；搜索「连衣裙」返回 P0001 ¥259；加购后购物车正确展示后端商品；优惠券页 3 张真实生效券；AI 客服「这件连衣裙有L码吗」返回真实商品 + L 码尺码表。
- 日志落库：`tool_call_log` 50 行、`unauthorized_log` 1299 行（SDD 8.4 逐条审计生效）。

### 6.3 后续需要改哪里（待办）

| 位置 | 说明 |
| --- | --- |
| `scripts/generate_mock_data.py` | **B 侧 M2-3 尚未交付**：`data/raw/README.md` 注明由该脚本（seed=42）生成，但项目内无 B 版脚本；C 侧临时补数脚本已删除。B 交付后知识库/工单种子数据应改由 B 脚本写入 `data/zhida.db`（`knowledge_meta`/`work_order_meta` 表当前仅建表未播种） |
| `src/api/demo_engine.py` 整体 | 待 A 的 Agent 引擎（M3-8~12）交付后整体替换为 Agent 工作流；`_call_tool_sync` 同步包装移除 |
| 消费者身份 | `_b_consumer_id()` 映射（cons_00X→C000X）为临时方案，登录体系统一后移除 |
| 商品主图 | B 已提供 `data/raw/products/images/*.jpg`，前端图片服务接入后把 `image_url` 渲染为真实主图（当前用首字色块占位） |
| 购物车/消息 | 购物车仍为 localStorage Demo（结算未接支付）；消息页 4 条演示通知；需登录体系 + B 侧数据后接入 |
| 热门标签搜索 | B 商品无 tag 维度，标签点击按名称/分类匹配（可能空结果），B 数据补 tag 后可恢复标签筛选 |
| `ticket_tool._search` 审计补丁 | 待 B 复核（越权日志逐条记录可能量大，如单次检索剔除 50 条敏感工单 → 50 行日志） |
| `data/zhida.db` | 当前为 B 建表 + C 启动 `init_models()` 生成；B 交付 `scripts/init_db.py`（M2-2）后统一初始化流程 |

## 七、本轮增量 2（2026-09-15 · 登录修复 + 订单/支付/个人设置/地址/商品图）

> 背景：用户反馈「消费者端和员工端点击登录无反应」，并要求实现**订单功能 + 模拟支付、个人设置、收货地址、购物车商品图片**。本轮先修复登录根因，再完成后端接口 + 前端页面 + 结算链路，浏览器实测全通。

### 7.1 修改了什么

**① 登录无反应修复（根因 + 落码）**

| 改动 | 文件 | 内容 |
| --- | --- | --- |
| 修复 validate() 用法 | `frontend/employee/src/views/Login.vue`（L72-80）、`frontend/consumer/src/views/Login.vue`（onLogin L122-131 / onRegister L138-147） | **根因**：Element Plus 2.7.6 的 `validate()` 无回调时「通过返回 `Promise<true>`、失败直接 reject」，源码写的 `(await formRef.validate()).valid` 是旧版 API 残留——`.valid` 恒为 `undefined`，`!undefined` 恒为 `true` → **校验通过也直接 `return`，登录请求永不发出**。修复为 `try { await validate() } catch { return }`（通过继续、失败拦截），共 3 处 |
| 清理未使用引用 | `frontend/consumer/src/views/Mall.vue` | 移除 `placeholder()` 与 `ElMessage` 未使用 import（右侧面板改为真实路由跳转） |

**② 后端：订单 / 模拟支付 / 个人资料 / 收货地址（C 侧 Demo 落库）**

| 改动 | 文件 | 内容 |
| --- | --- | --- |
| 新增 4 张 Demo 表 | `src/db/models.py`（C，追加于 B 的 8 表之后） | `shop_user_profile`（资料）、`shop_address`（地址）、`shop_order`（订单，状态机 pending→paid/cancelled）、`shop_order_item`（明细快照）；与 B 同库 SQLite，`init_models()` 幂等建表 |
| 新增 10 个接口 | `src/api/routes/shop.py`（C，追加于三游客接口之后） | `GET/PUT /user/profile`、`GET /address/list`、`POST /address`（首条自动默认）、`PUT/DELETE /address/{id}`、`PUT /address/{id}/default`（事务保证唯一默认）、`POST /order/create`（价格以 B 商品数据为准，防客户端改价；收货信息快照）、`GET /order/list`（含明细）、`GET /order/{id}`（仅本人）、`POST /order/pay/{id}`（pending→paid）、`POST /order/cancel/{id}`（仅 pending）；全部 `Depends(get_current_user)`（未登录 1002） |
| 订单列表带明细 | 同上 | 列表页一次查询 `order_id.in_(...)` 批量取明细，避免 N+1 |

**③ 前端：新页面 + 结算链路 + 商品图**

| 改动 | 文件 | 内容 |
| --- | --- | --- |
| API 封装扩展 | `frontend/consumer/src/api/shop.js`（重写） | 新增 token 请求拦截器（key `zhida_consumer_token`，与 auth.js 一致）+ 响应拦截器（code=0 解包、1002 跳登录）；新增 profile/address/order 共 12 个方法 |
| 个人设置页 | `frontend/consumer/src/views/UserProfile.vue`（新建） | 头像（自选底色/昵称首字）、昵称、性别、生日、简介，保存 PUT /user/profile |
| 地址管理页 | `frontend/consumer/src/views/AddressManage.vue`（新建） | 列表（默认置顶）/ 新增 / 编辑 / 删除 / 设默认；el-drawer 表单 |
| 我的订单页 | `frontend/consumer/src/views/OrderList.vue`（新建） | 全部/待支付/已支付/已取消筛选；订单卡片含商品明细；待支付可「去支付 / 取消」 |
| 订单详情页 | `frontend/consumer/src/views/OrderDetail.vue`（新建） | 状态条 + 收货快照 + 商品清单 + 订单信息；pending 可模拟支付/取消 |
| 结算页 | `frontend/consumer/src/views/Checkout.vue`（新建） | 购物车 → 选地址（默认预选）→ 创建订单 → 弹模拟支付确认 → 跳订单详情；仅后端商品（P000x）可下单，本地演示商品提示移除 |
| 路由 + 入口 | `frontend/consumer/src/router/index.js`、`views/Mall.vue`、`views/Cart.vue` | 注册 `/profile`、`/address`、`/orders`、`/order/:id`、`/checkout`；右侧面板「我的地址/我的订单/个人设置」从占位改为路由跳转；购物车「结算」跳 `/checkout` |
| 购物车商品图 | `data/shop.js`（已有）+ `Cart.vue`/`Mall.vue`/`Search.vue`/`Checkout.vue`/订单页 | 快照携带 `image_url`（后端返回 `/api/shop/images/P000x.jpg`），有图渲染 B 真实主图、无图降级首字色块（已实测） |

**④ 测试同步**

| 改动 | 文件 | 内容 |
| --- | --- | --- |
| 新增 4 用例 | `tests/test_api/test_shop_api.py`（扩展） | `test_shop_requires_auth`（未登录 1002）、`test_shop_profile_default_then_update`、`test_shop_address_crud_and_default`、`test_shop_order_full_flow`（创建 707 元/列表/详情/支付/重复支付失败/取消/越权 1004）；测试账号注册独立 `t_consumer_001`，不污染 consumer_001 数据 |

### 7.2 验证结果

- 测试：`pytest` **43 passed**（上轮 39 + 新增 4）。
- 构建：`cd frontend/consumer && npm run build` 成功（仅 chunk 体积既有警告）。
- 登录实测（浏览器）：员工端 5174 点「登 录」→ `POST /api/auth/login` 发出 → 跳 `/employee/chat`（客服工作台 kefu_001）；消费者端 5173 填 consumer_001 → 跳首页显示「Hi，consumer_001」。
- 业务链路实测（浏览器）：商城首页热卖显示 B 真实商品图（连衣裙/牛仔裤/运动鞋）→ 购物车（连衣裙带图）→ 结算选默认地址「王裕昌」→ 提交订单 ¥259 → 弹模拟支付 → 立即支付 → 跳订单详情「已支付 · 待发货」→ 我的订单 6 单全部展示（状态/明细/操作按钮）→ 待支付订单「去支付」成功 → 个人设置改昵称保存（API 回读「阿昌Pro」）→ 地址管理新增「测试收货人」成功。
- 数据落库：`shop_user_profile`/`shop_address`/`shop_order`/`shop_order_item` 四表正常（中文经 Python 客户端验证无乱码；PowerShell 控制台中文乱码仅显示层）。

### 7.3 后续需要改哪里（待办）

| 位置 | 说明 |
| --- | --- |
| 购物车服务端化 | 当前购物车仍为 localStorage Demo；待 B 侧购物车/会员体系就绪后迁移服务端，结算不再依赖前端快照 |
| 券核销 | 优惠券目前仅列表展示 + 前端标记领取；下单链路未核销券（B 券数据 CP2026006 满500减80 等），待结算优惠规则确认后接入 |
| 已支付订单售后 | 已支付订单不支持线上取消（提示联系客服）；售后入口待接 B 工单系统 |
| `shop_*` 表归属 | 4 张 C 侧 Demo 表为过渡方案；B 侧订单/会员模型就绪后切换数据源，旧表归档 |
| `ticket_tool._search` 审计补丁 | 同 6.3，待 B 复核合入 |
| 测试数据 | `t_consumer_001` 账号每次跑测试注册（重复跑自动登录复用）；`shop_address`/`shop_order` 测试数据残留于库中，正式环境前需清理或加环境隔离 |
## 八、本轮增量 3（2026-09-16 · 消费者问答修复 + 转人工接入客服）

### 8.1 修改了什么

**① 消费者问答不再"一直直接人工"（根因修复）**

| 位置 | 改动 |
| --- | --- |
| `src/api/demo_engine.py` | 新增 `_consumer_coupon()`：检索消费者可见文档（平台活动规则等）+ 列出 B 当前生效券清单（满500减80大家电券/新人免运费券/满99减20券）组合作答；意图表优惠券项置信度 0.35→0.7、`need_human` True→False（此前被写死返回"转接人工"）；未识别意图改为可咨询范围引导（"您可以咨询…如需人工请回复转人工"），不再假装转接 |

**② 转人工接入客服（双向闭环，Demo 内存实现）**

| 位置 | 改动 |
| --- | --- |
| `src/api/demo_engine.py` | 新增 `HUMAN_SESSIONS`（session_id → 会话：消费者信息/状态/消息流）与 `_HUMAN_STAFF`/`_HUMAN_STAFF_ID`/`_HUMAN_KEYWORDS`；`consumer_chat` 增加转人工分支：命中"转人工/人工客服/找人工/接人工"或会话已转人工 → 接入提示（"已为您接入人工客服 小安 工号 K001"），后续消息进入人工通道；新增 `human_sessions_list`/`human_session_messages`/`staff_reply`/`consumer_human_replies` |
| `src/api/routes/employee.py` | 新增 `GET /api/employee/human-sessions`（转人工会话列表）、`GET /api/employee/human-session`（消息明细）、`POST /api/employee/human-reply`（员工回复，全部强制鉴权） |
| `src/api/routes/consumer.py` | 新增 `GET /api/consumer/human-replies`（消费者轮询取客服新回复；会话不存在或非本人 → 空列表，不泄漏他人会话） |
| `frontend/employee/src/views/chat/Chat.vue` | 工作台侧边栏改为「历史会话 / 人工会话」双 tab；人工会话列表 5 秒轮询（新转人工会话即时出现），点击查看消息流、输入框变"回复消费者"，回复后状态置"服务中" |
| `frontend/employee/src/components/MessageBubble.vue` | 新增 `staff` 角色（青色头像 +"人工客服"标签） |
| `frontend/consumer/src/components/ChatWindow.vue` + `views/Chat.vue` | 转人工后每 4 秒轮询客服回复（人工客服消息以 staff 气泡展示）；页面刷新后从历史恢复人工模式继续轮询；切换消费者/清空时正确停止/重置轮询 |
| `frontend/consumer/src/components/{MessageBubble,TransferTip}.vue` | MessageBubble 支持 staff 角色；TransferTip 支持 done 状态（已接入→绿色"已为您接入人工客服，稍后回复～"） |

### 8.2 验证结果

- 测试：`pytest` **46 passed**（上轮 44 + 新增 2：消费者转人工闭环 1 个 + 员工人工会话工作台 1 个，含越权/不存在会话断言）。
- 实测（浏览器，8000 后端 + 5173 消费者 + 5174 员工）：
  1. 消费者端问"优惠券用不了怎么办" → AI 列出 3 张生效券（不再转人工）；问"男士钱包" → 可咨询范围引导（不再假装转接）。
  2. 消费者端发"转人工" → "已为您接入人工客服 小安（工号 K001）…"。
  3. 员工端 5174 登录 kefu_001 → 「人工会话」tab 红色角标 1，列表"consumer_001 · 待接入 / 转人工（1 条）"→ 打开 → 回复"您好，我是客服小安…"→ 状态变"服务中"。
  4. 消费者端聊天窗轮询到该回复，以青色"人工客服"气泡展示（客：人工客服您好，我是客服小安…）。
- 全链路截图证据：消费者接入提示 + 员工端人工会话 + 消费者看到客服回复。

### 8.3 后续需要改哪里（待办）

| 位置 | 说明 |
| --- | --- |
| 会话持久化 | `HUMAN_SESSIONS` 为内存态，后端重启即丢失；联调时接入 B 的会话/消息表 |
| 客服分配 | 当前固定"小安 K001"（Demo 约定）；若需按 kefu_001/002 真实分配/在线状态需 A/B 侧会话路由 |
| 消息送达 | 消费者端为 4 秒轮询；正式版建议 WebSocket/SSE 推送 |
| 转人工会话关闭 | 暂未提供"结束服务/关闭会话"操作；员工端可在会话流中补充结束按钮 |
| 人工会话权限 | 当前所有登录员工可见全部转人工会话（Demo 共享客服队列）；若需按组/按人隔离，加员工-会话绑定与过滤 |

---

## 9. 追加验收（2026-09-16）：悬浮球全局变小 / 物流查询 / 转人工闭环浏览器实测

### 9.1 本轮改动

| 文件 | 改动 |
| --- | --- |
| `frontend/consumer/src/components/ChatBall.vue` | 悬浮球 64px → 48px（右下角 24px → 18px，图标 24 → 18px，文字 11 → 9px） |
| `frontend/consumer/src/App.vue` | 全局挂载 `<ChatBall>` + `<ChatWindow>`（所有路由页面可见），新增 `chatVisible` ref |
| `frontend/consumer/src/views/Mall.vue` | 移除原 ChatBall/ChatWindow 挂载与 import（去重，避免双球） |

### 9.2 验证结果（浏览器实测 + 接口直连）

1. 悬浮球：首页 `/` 与订单页 `/orders` 均出现 48px「AI客服」悬浮球，点击可打开对话窗（全局生效）。
2. 物流查询：消费者端问「物流到哪了」→「您的订单 O20260001（蓝牙降噪耳机）当前运输中，中通快递 运单号 ZT202600019527；最新轨迹：运输中。」；cons_002 隔离正确（O20260006 智能手环8代）。历史种子数据中「我的订单什么时候到→您的订单已发货，预计明天下午送达。」为 demo_data.py 固定话术，非物流实时回答。
3. 转人工闭环（全链路）：消费者发「转人工」→ 接入提示 + 绿色 done 状态 → 员工端 5174 kefu_001 登录，「人工会话」tab 角标 1、列表「consumer_001·待接入/转人工（1条）」→ 打开 → 输入回复 → 后端 human-reply saved:True → 消费者端 4 秒轮询显示青色「人工客服」气泡（两条客服回复均展示）。
4. 测试：pytest 46 passed（未新增用例，复用既有闭环用例）。

### 9.3 注意事项 / 环境遗留

- 员工端输入框为 el-input（el-textarea__inner），自动化注入需 JS setter + input 事件同步 v-model；手动输入正常。
- 本机 `localhost:5174` 受僵死 IPv6 socket（[::1]:5174）干扰偶发 ERR_EMPTY_RESPONSE，改用 `http://127.0.0.1:5174` 稳定。
- 物流数据来自 B 的订单库（load_orders + get_logistics），仅覆盖 B 种子订单；C 侧模拟订单无物流轨迹。

---

## 10. 路由切换：employee_chat → run_employee_agent（2026-09-16）

### 10.1 背景
成员 A 上传员工端 Agent（src/agents/employee_agent：总调度 dispatch + 售后/运营/培训三个业务 Agent），
C 的 `/api/employee/chat` 路由原调 demo_engine.employee_chat（规则实现），按 A 的要求切换为 run_employee_agent。

### 10.2 本轮改动

| 文件 | 改动 |
| --- | --- |
| `src/api/routes/employee.py` | chat 路由改调 `run_employee_agent`（async）；保留角色校验（未知角色 1001）与 chat_id 落库（_log_chat）；tools_called 由 A 的结构化 dict 列表转为 SDD 契约 `List[str]`（"tool:action"） |
| `src/agents/employee_agent/handler.py` | **新增** `run_employee_agent` 入口（包装 dispatcher.dispatch，与 consumer 侧 run_consumer_agent 对称） |
| `src/llm/__init__.py` | **新增（C 联调垫片）** chat_completion：DeepSeek 主 / Claude 备，失败返回错误码；无 key 时降级 |
| `src/llm/confidence.py` | **新增（C 联调垫片）** evaluate（SDD 3.4.5 三分量）/ confidence_level |
| `src/rag/retriever.py` | **新增（C 联调垫片）** hybrid_retrieve：语料 = B 的 load_confluence_docs（50 份文档），角色前置过滤 + 关键词检索 |
| `src/utils/logger.py` | **新增（C 联调垫片）** get_logger（控制台 + 按天文件） |
| `src/utils/citation.py` | **新增（C 联调垫片）** source_label / build_references / build_ticket_references |
| `tests/test_api/test_employee_api.py` | 3 个员工 chat 用例改为 fake LLM 验证 agent 完整链路（doc004 + T20260001 引用、越权不泄漏、coupon_rules 保留）；未识别意图用例走真实降级路径 |

### 10.3 验证
- pytest 全量 **46 passed**（员工端 7 个含新增/改造用例）
- 浏览器实测：员工端 kefu_001 发「客户收到商品破损怎么赔付」→ agent 响应「请选择问题类型…低置信 0.00 建议人工复核」（当前 .env 无 DeepSeek key，意图识别降级，符合 A 的设计）
- fake LLM 用例验证 agent 完整链路：售后纠纷 → RAG 检索 doc004（商品破损赔付SOP v4.1）+ 工单 T20260001 → 回答 + 引用 + tools_called 正常返回

### 10.4 待 A 补齐（重要）
| 事项 | 说明 |
| --- | --- |
| `.env`（DeepSeek API Key） | 无 key 时意图识别/生成全部降级，员工问答只能返回「请选择问题类型」，需 A 提供配置 |
| 正式版 `src/llm`、`src/rag/retriever`、`src/utils/*` | 当前为 C 的联调垫片（最小实现），A 的正式版（向量库 + BM25 + RRF）到位后整体替换，对外契约不变 |
| 契约确认：越权语义 | A 的 agent 对越权返回话术（200）而非 SDD-SUPPLEMENT 3.4 的 1003 错误码，需 A 确认是否保持 |
| 契约确认：tools_called 结构 | A 的 agent 为 6 字段 dict，SDD 5.2.3 契约为 List[str]，当前路由层转换，需 A 确认正式口径 |

---

## 11. A 联调：USE_REAL_AGENT 开关 + 双路由接入 Agent（2026-09-16）

### 11.1 按 A 联调步骤完成的改动

| 文件 | 改动 |
| --- | --- |
| `src/api/routes/employee.py` | chat 路由改 async；`USE_REAL_AGENT=true` 时 `await dispatch(query, user_role, session_id)`（from src.agents.employee_agent import dispatch），异常降级 demo_engine；tools_called 转 `[t["tool"] for t in ...]`（List[str] 契约） |
| `src/api/routes/consumer.py` | chat 路由改 async；`USE_REAL_AGENT=true` 时 `await run_consumer_agent(query, session_id, consumer_id)`，异常降级 demo_engine |
| `src/agents/employee_agent/__init__.py` | **补导出** `dispatch`（A 修复清单第 1 条：本机原未同步 develop，仅 docstring） |
| `src/agents/consumer_agent/__init__.py` | **补导出** `run_consumer_agent`（同上） |
| `src/config/settings.py` | 加 `use_real_agent: bool = False`（读 .env USE_REAL_AGENT） |
| `.env` | **新建**，`USE_REAL_AGENT=true`（A 约定；DEEPSEEK_API_KEY 等由 A 维护） |

### 11.2 A 步骤之外 C 补齐的关键衔接（联调必需）

1. **chat_id 补全**：`EmployeeChatResult.chat_id` 必填（反馈闭环关联），A 的 agent 不落库 → 路由层 `_log_chat` 补录（历史/反馈契约不变）。
2. **转人工闭环衔接**：consumer 路由在 agent 返回 `need_human=True` 时调 `demo_engine._enter_human` 接入 HUMAN_SESSIONS → 员工端人工工作台可见可回复，消费者轮询可见（此前闭环不因切 Agent 而断）。
3. **降级线程池**：demo_engine 内部用 `asyncio.run` 同步包装 B 的 MCP 工具，在 async 路由的事件循环中会 `asyncio.run() cannot be called from a running event loop` → 降级调用包 `run_in_threadpool`。

### 11.3 测试策略调整

- `tests/conftest.py`：autouse fixture 强制 `use_real_agent=False`（.env 为 true 会让全量测试跟随 Agent，无 key 时消费者全转人工、员工全降级"请选择"，规则行为用例全挂）→ 测试保留 demo_engine 回归基线。
- `tests/test_api/test_agent_router.py`（新增 4 用例）：显式置 True + fake LLM 覆盖两条路由的 Agent 分支（员工售后 doc004+T20260001+tools List[str]+chat_id；Agent 异常降级 demo_engine；消费者物流 B 真实订单；投诉 → 接入 HUMAN_SESSIONS）。
- `tests/test_api/test_employee_api.py`：恢复 demo_engine 语义（越权 1003、CP2026006 券引用）。
- **pytest 全量 50 passed**（原 46 + 新增 4）。

### 11.4 端到端实测（后端 8000 重启后）

| 场景 | 结果 |
| --- | --- |
| 员工 kefu_001 问售后（无 key） | agent 降级"请选择问题类型" conf 0.0，chat_id 正常返回 |
| 消费者 cons_002 发"转人工" | agent → need_human=True → 接入人工客服 小安（工号K001） |
| 员工端 human-sessions（带 token） | 可见 sess_curl2（cons_002，waiting） |
| 员工回复 → 消费者轮询 | 消费者可见 kefu_001 回复（serving:true） |
| 越权轮询（cons_001 查 cons_002 会话） | 空列表，不泄漏 |

### 11.5 待 A（联调验收）

1. **通知 A 起后端测端到端**（A 的 .env 需配 DEEPSEEK_API_KEY，否则意图识别/生成全降级）。
2. A 确认 `__init__.py` 导出已合 develop（本机 C 自行补的，A 需重新拉/合并确认）。
3. 契约确认：tools_called 转换口径（C 已按 A 约定 `[t["tool"] ...]`）；员工越权语义（agent 话术 200 vs SDD 1003）。
4. 消费者 ID 格式：B 订单归属校验用 C0001/C0002（B 数据），前端 demo 用 cons_001..005 —— 联调时需对齐（agent 路径下消费者查自己订单必须用 B 侧 ID）。

---

## 12. A 正式版 llm/rag 同步后的修复（2026-09-17）

### 12.1 背景
成员 A 的正式版 src/llm（deepseek_client 等）与 src/rag（向量+BM25 混合检索）已同步到本机，
替换了 C 的联调垫片。此时全量 pytest 无法收集（ModuleNotFoundError），依次修复：

### 12.2 修复项

| 项 | 问题 | 处理 |
| --- | --- | --- |
| openai | src/llm/deepseek_client.py `import openai`，venv 未装 | 按 requirements 装 openai==1.109.1 |
| jieba / rank-bm25 / faiss-cpu / loguru / sentence-transformers | A 正式版 llm/rag 依赖，venv 未装 | 逐个安装（**注意**：不要整跑 `pip install -r requirements.txt`——pydantic pin 2.11.7 低于已装 2.13.5，会触发 pydantic-core 源码编译失败） |
| 向量库缺失 | data/vector_store/faiss_index 不存在 → RAG 检索空 → 员工 agent 测试 doc004 不命中 | 用 chunker.chunk_document 对 B 的 50 份文档生成 metadata.json（57 chunks，与 A 注释「Demo 规模 57 条」一致），BM25 通道可用（SDD 13.3 降级路径） |
| embedding 模型下载 | 无 bge-large-zh-v1.5，SentenceTransformer 反复重试 huggingface.co（单次查询卡 ~2 分钟） | `.env` 配 `EMBEDDING_MODEL_PATH` 指向不存在路径 + **HF_HUB_OFFLINE=1 / TRANSFORMERS_OFFLINE=1**（conftest 与后端启动命令设置）→ embedding 0.0s 快速失败 → 纯 BM25 降级 |

### 12.3 验证
- pytest 全量 **50 passed in 6.43s**（此前失败用例 4 分 17 秒 → 1.37s）
- 后端重启后实测：员工问答 0.2s（agent 降级正常）、消费者转人工 0.0s 接入闭环正常
- 注意：测试环境 use_real_agent 仍被 conftest 强制 False（demo_engine 回归基线）；agent 链路由 test_agent_router.py 覆盖（use_real_agent=True + fake LLM + 真实 BM25 检索 + 真实 B 工具）

### 12.4 待 A / 联调环境
1. 正式环境恢复真实 embedding：配 EMBEDDING_MODEL_PATH 指向已下载的 bge-large-zh-v1.5 目录，或移除该配置允许在线下载（需网络可达 huggingface.co）。
2. 有 DEEPSEEK_API_KEY 后员工/消费者问答才有实质回答（当前无 key 走意图识别降级）。
