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

---

## 13. 转人工重复提示修复（2026-09-17）

### 13.1 现象（用户实测反馈）
消费者端转人工后：问"这件T恤有L码吗" → "正在为您跟进" + 弹"正在为您转接人工客服"；
员工端回复"有"后，消费者发"1" → 再次弹"正在为您转接人工客服，请稍候～"（重复转接提示）。

### 13.2 根因（两层）
1. **后端**：转人工后用户消息仍走 Agent（路由只在 need_human 时 _enter_human，没有短路）。
   无 key 时意图识别失败 → 每次都 need_human=True；有 key 时消息可能被识别成普通意图
   → need_human=False → 员工端人工会话看不到用户后续消息。
2. **前端**：Chat.vue / ChatWindow.vue 的已接入判定 `human = answer.includes("已为您接入人工客服")`，
   转人工后的消息 answer 是"客服小安：…"（跟进话术）→ human=false → TransferTip 显示
   "正在为您转接人工客服"（done=false）→ 每次发消息都重复弹转接提示。

### 13.3 修复
| 位置 | 改动 |
| --- | --- |
| `src/api/routes/consumer.py` | chat 路由加**转人工短路**：`session_id in HUMAN_SESSIONS` → 直接 `_enter_human`（不过 Agent），员工端可见后续消息、话术稳定为"客服小安：…" |
| `frontend/consumer/src/views/Chat.vue` | `human = humanMode.value \|\| answer.includes("已为您接入人工客服")` |
| `frontend/consumer/src/components/ChatWindow.vue` | 同上 |

### 13.4 验证
- 新增测试 `test_consumer_chat_after_human_shortcircuit`（转人工后消息断言不走 Agent：fake LLM 被调用即失败；返回"客服小安：…"；员工端可见后续消息）
- pytest 全量 **51 passed**（7.2s）
- HTTP 实测：转人工 → 员工回复"这件T恤有L码" → 消费者再发"有L码吗" → 返回"客服小安：这件T恤有L码"（不再重复转接提示）

---

## 14. 人工会话体验修复（2026-09-17，第二轮）

### 14.1 现象（用户实测反馈，两张截图）
1. 员工回复消费者后，消费者端客服的回复没有气泡（"客服小安：你好"以白底 AI 气泡渲染，几乎看不见）；
2. 转人工后每次发消息都重复弹"已为您接入人工客服"提示（TransferTip 挂在每条 needHuman 消息后）；
3. 员工端人工会话聊天方向反了（客服消息在左、消费者消息在右）；
4. 员工端缺少"结束对话"按钮。

### 14.2 修复清单
| 端 | 文件 | 改动 |
| --- | --- | --- |
| 后端 | `src/api/demo_engine.py` | 新增 `end_human_session()`：人工会话从 HUMAN_SESSIONS 移除，消费者再发消息回到 AI 通道 |
| 后端 | `src/api/routes/employee.py` | 新增 `POST /api/employee/human-end`（鉴权）+ `HumanEndRequest` 模型 |
| 员工端 | `components/MessageBubble.vue` | **客服本人消息改到右侧**（staff 用 row-reverse）；新增 `consumer` 角色（左侧浅灰气泡），消费者消息不再显示为"我" |
| 员工端 | `views/chat/Chat.vue` | 人工会话 consumer → `role="consumer"`；输入区新增红色"结束对话"按钮 + `endHuman()` |
| 员工端 | `api/chat.js` | 新增 `endHumanSession()` |
| 消费者端 | `components/ChatWindow.vue`、`views/Chat.vue` | ① 转人工后的客服跟进话术改用「人工客服」青色气泡渲染（去"客服小安："前缀）；② `transferTip` 仅首次转人工消息为 true，模板 `v-if="m.needHuman && m.transferTip"` → 提示只出现一次 |

### 14.3 验证
- 新增测试 `test_employee_end_human_session`（转人工 → 员工结束 → 列表移除 → 消费者再发消息不再短路人工、回到正常问答）
- pytest 全量 **52 passed**（6.6s）
- WSL 环境 HTTP 实测（服务在 WSL，Windows 经 wslrelay 转发）：转人工 → 员工回复"这件T恤有L码" → 消费者再发消息返回"客服小安：这件T恤有L码" → 结束对话 `ended=True` → 消费者再发消息回到 AI 问答（不再转人工）

### 14.4 运行环境说明（重要）
- 实际服务运行在 **WSL**（/home/wyc/workdir/5-KnowAnswer），Windows 端口由 wslrelay 转发；
- WSL 副本此前残缺（src 缺 mcp_tools/rag/llm/agents/config/utils/db、缺 data/、.env、tests），本次已补齐（备份在 WSL /tmp/pp_backup_0917）；
- WSL 后端用系统 python3 -m uvicorn 启动（项目 venv 未装 uvicorn），启动命令：
  `cd /home/wyc/workdir/5-KnowAnswer && nohup python3 -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 > /tmp/uvicorn_0917.log 2>&1 &`
- 前端 Vite（5173/5174）在 WSL 内，文件同步后 HMR 自动热更，浏览器刷新即可。

---

## 15.（2026-09-17 晚）「对话还是有问题」第三轮：历史气泡修复同步 + WSL 服务与端口转发重建

> 本轮**代码改动集中在 loadHistory 修复**（历史客服回复以青色 staff 气泡渲染），其余工作是 **WSL 真实项目识别 + 服务常驻方式 + Windows→WSL 端口转发重建 + 全链路 API 冒烟**。

### 15.1 现象与根因
- 用户截图（消费者端）：历史记录里"客服小安："的回复以**白底 AI 气泡**显示，且刷新后不恢复人工轮询 → 观感"客服回复不像客服"。
- 根因：`loadHistory()` 把历史 `answer` 一律按 `role:'ai'` 渲染，未识别"客服小安："前缀；刷新后 `startPolling` 条件只认 `humanMode`，不认历史中的客服消息。

### 15.2 本轮代码改动（loadHistory 修复，上一轮已改、本轮核对并已同步真实项目）
| 端 | 文件 | 改动 |
| --- | --- | --- |
| 消费者端 | `frontend/consumer/src/views/Chat.vue` | `loadHistory`：`answer.includes('客服小安')` → `role:'staff'` 青色气泡 + 去前缀；`startPolling` 条件加 `\|\| answer.includes('客服小安')` |
| 消费者端 | `frontend/consumer/src/components/ChatWindow.vue` | 同上同步修复 |

- **已同步**到 WSL 真实项目 `/home/wyc/workdir/5-KnowAnswer/enterprise-kb-qa/frontend/consumer/src/views/Chat.vue`、`components/ChatWindow.vue`（17:13 用户同步 + 17:23 重启 Vite 后生效）。

### 15.3 WSL 环境识别（重要更正）
- **真实项目 = `/home/wyc/workdir/5-KnowAnswer/enterprise-kb-qa/`**（含 src 全目录、frontend/（consumer+employee）、data/、tests/、requirements.txt、SDD.md 等，缺 .env 已从 Windows 补）。
- **外层 `/home/wyc/workdir/5-KnowAnswer/` 是无效副本**（曾误同步 src/data/.env/tests，Vite/uvicorn 实际不跑这里；其下 frontend/ 与 enterprise-kb-qa/frontend 结构相同但 inode 不同）——**后续只改 enterprise-kb-qa，勿再动外层**。
- 第 14.4 节写的 `/home/wyc/workdir/5-KnowAnswer` 启动路径以此处为准更正为 `enterprise-kb-qa`。

### 15.4 服务启动方式修复
- 现象：`nohup ... &` 在 `wsl.exe -e` 会话退出后进程被清理（uvicorn 启动慢更容易被清；Vite 快逃过），`setsid` 也时好时坏（该 WSL 发行版为 Ubuntu 桌面安装器环境，非交互后台进程不稳定）。
- 最终稳定方式：**长驻 WSL 会话托管**（后台任务持有 `wsl.exe bash -c '...exec 服务'`，会话不退出 → 进程常驻），三个服务分别托管：
  - 后端：`wsl.exe -e bash -c 'cd /home/wyc/workdir/5-KnowAnswer/enterprise-kb-qa && exec python3 -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000'`
  - 消费者前端：`cd .../enterprise-kb-qa/frontend/consumer && exec /home/wyc/.nvm/versions/node/v24.16.0/bin/node ./node_modules/.bin/vite --host`（5173）
  - 员工前端：`cd .../enterprise-kb-qa/frontend/employee && exec .../node ./node_modules/.bin/vite --host --port 5174`
- 用户自行在 **WSL 交互终端**启动同样稳定（终端保持打开即可），命令见 15.6。

### 15.5 Windows→WSL 端口转发重建（本轮关键）
- 背景：原 wslrelay 进程（PID 15412）被杀后**不再自动恢复**（重启 WSL 后 wslrelay 只短暂出现、不转发 5173/5174），Windows 侧 localhost:5173/5174 无法访问；`localhost` 解析优先 IPv6 `::1`，而 portproxy 只监听 IPv4 → 曾误判"000 不通"。
- 最终方案（已生效，管理员 UAC 确认执行）：
  1. **netsh portproxy**：`0.0.0.0:5173/5174/8000 → 192.168.10.9 同端口`（iphlpsvc PID 5472 监听）；
  2. **Windows 防火墙入站放行**：`netsh advfirewall firewall add rule name="WSL Dev 5173/5174/8000" dir=in action=allow protocol=TCP localport=5173/5174/8000`；
  3. 另尝试了 Hyper-V 防火墙（New-NetFirewallHyperVRule / Set-NetFirewallHyperVVMSetting），命令在此环境可能不受支持，未作为依赖。
- 验证结果（Windows 侧 curl）：
  - `127.0.0.1:5173 → 200`、`127.0.0.1:5174 → 200`、`127.0.0.1:8000 → 404`（FastAPI 正常响应，/api/health 未定义属正常）；
  - 直连 `192.168.10.9:5173/5174 → 200`、`192.168.10.9:8000 → 404`；
  - 浏览器实测 `http://127.0.0.1:5173/consumer/chat` 正常渲染商城首页 + AI 悬浮球（"网上购物商城 · AI智能客服"）。

### 15.6 全链路 API 冒烟（转人工闭环，Windows 侧脚本 `smoke_test.py`）
1. 消费者 `POST /api/consumer/chat`（"转人工"，cons_001/api_test_001）→ `need_human=true`，已有会话返回"客服小安：正在为您跟进" ✅
2. 员工 `POST /api/auth/login`（kefu_001/123456）→ token ✅
3. 员工 `GET /api/employee/human-sessions` → 会话 `api_test_001`（waiting，message_count 2）✅
4. 员工 `POST /api/employee/human-reply`（字段为 **text**，非 message）→ `saved:true` ✅
5. 消费者 `GET /api/consumer/human-replies` → 轮询到 `from:staff, text:"您好，这里是客服小安"` ✅
6. 消费者 `GET /api/consumer/history` → 历史含"已为您接入人工客服 小安（工号 K001）…" ✅

### 15.7 后续还需要改哪里（待办）
1. **loadHistory 转接提示样式**：接入话术"已为您接入人工客服 小安（工号 K001）"**不含连续串"客服小安"**（"人工客服 小安"中间有空格）→ 历史记录里这条会被判为 `role:'ai'` 白泡。建议 loadHistory 判定加 `\|\| answer.includes('已为您接入人工客服')`，或将其渲染为绿色转接提示样式（与 TransferTip 一致）。
2. **DEEPSEEK_API_KEY**（A 负责配置）：当前无 key → agent 只能降级 demo 引擎，真实问答能力（意图识别/LLM 回复）待 A 配 key 后验收。
3. **embedding 模型**：当前 `EMBEDDING_MODEL_PATH=model_cache/bge-local-not-exist` + HF 离线 → 纯 BM25 通道；待 A 提供模型或恢复在线后切换正式检索。
4. **netsh connectaddress 与 WSL IP 绑定**：`192.168.10.9` 是当前 WSL IP（动态）；**WSL 重启后若 IP 变化**，需用 `wsl.exe hostname -I` 查新 IP 并更新三条 portproxy（删除重建）。建议用户固定 WSL IP（/etc/wsl.conf 或路由器 DHCP 保留）。
5. **测试补强**：转人工接入提示的 loadHistory 分支可补一条前端单测（可选）。
6. **报告第 14.4 节路径更正**：已在本节 15.3 说明，正式版可回改 14.4。

### 15.8 本轮验证方式与覆盖
- 浏览器渲染：bu 打开 127.0.0.1:5173/consumer/chat，页面正常（商城导航 + 搜索 + 购物车/优惠券/消息 + 问AI 悬浮球）；
- API 闭环：smoke_test.py 6 步全过（转人工 → 登录 → 会话列表 → 回复 → 轮询 → 历史）；
- 端口：WSL 内 8000/5173/5174 全监听；Windows 127.0.0.1 三端口全通；
- 未覆盖：浏览器内完整人工对话 UI 流程（受 bu 工具 RPC 不稳定限制，UI 级留用户复测）；真实 LLM 问答（无 key）。

---

## 16.（2026-09-17 深夜）「转人工对话出现问题」第四轮：消费者端转人工显示修复（根因三层）

> 用户再投两张截图：消费者端转人工后，① 顶部出现橙色"正在为您转接人工客服，请稍候~"（本应绿色"已接入"）；② "已为您接入人工客服 小安（工号 K001）…"以普通白泡/AI 样式显示；③ 客服跟进话术"正在为您跟进"显示为 AI 白泡而非人工客服气泡。

### 16.1 根因（三层叠加）
1. **WSL 的消费者端 `MessageBubble.vue` 是旧版**（`grep staff` = 0 次）：不认识 `role='staff'` → 渲染成默认 AI 白泡样式。**这是"客服回复像 AI"的直接原因**（此前几轮只同步了 Chat.vue/ChatWindow.vue，漏了 MessageBubble.vue）。
2. **`loadHistory()` 拉全量历史**（`sessionId: ''`）→ 历史最后一条含"客服小安："→ 误 `startPolling()` → `humanMode=true` → 新会话发"转人工"被当成"已有会话"处理（`firstTransfer=false`）→ 接入话术以 staff 气泡整段显示、不出现绿色接入提示。
3. **`send()` 的 `firstTransfer` 判定未排除"客服小安："回复**：已有会话时后端返回 `"客服小安：正在为您跟进，请稍候～"`（`need_human=true`）→ 前端误判为"首次转人工"→ 显示橙色"正在为您转接"（done=false）+ AI 白泡。

### 16.2 修复清单（全部已同步 WSL enterprise-kb-qa 真实项目）
| 端 | 文件 | 改动 |
| --- | --- | --- |
| 消费者端 | `components/MessageBubble.vue` | **同步新版**（含 `role='staff'`：青色"客"头像 + `#e6fffb` 气泡 + "人工客服"标签）。此前 WSL 是旧版（staff=0），此为显示问题的直接根因 |
| 消费者端 | `components/ChatWindow.vue`、`views/Chat.vue` | ① `loadHistory` 改 `sessionId: sessionId.value`（按当前会话拉历史，不再被旧会话的转人工记录误启轮询）；② 历史接入提示（`ans.includes('已为您接入人工客服')`）→ `content:''` + `transferTip:true` + `human:true` → 只显示绿色提示条，不显示白泡全文；③ `send()`：`firstTransfer` 加 `!ans.includes('客服小安')`（已有会话的"客服小安：…"回复不算首次转接）；`isStaffReply` 加 `|| ans.includes('客服小安')`；首次转接 `content:''`（消息本体留空，由绿色 TransferTip 承担接入提示） |

### 16.3 验证（浏览器实测 127.0.0.1:5173）
- **首次转人工**（新会话）：`[我] 转人工` → 绿色 `transfer-tip done`"已为您接入人工客服，稍后回复～"；**无** staff/AI 接入话术气泡 ✅
- **已有会话跟进**：同会话再发消息 → `msg-row staff`"客 人工客服 正在为您跟进，请稍候～"（青色客服气泡）✅
- **历史记录**：转接提示 → 绿色提示条；"客服小安："回复 → 青色 staff 气泡 ✅
- 后端 probe：`sess_xxx` 会话 `POST /api/consumer/chat`（"转人工"）→ `answer="客服小安：正在为您跟进，请稍候～"`、`need_human=true` ✅
- 员工端（图 A 截图）：方向正确（客服右/消费者左）、绿色"人工客服 你好"气泡——上轮已修，本轮无需改动 ✅

### 16.4 后续还需要改哪里
1. **loadHistory 跨会话显示取舍**：本轮改为只显示当前会话历史（避免旧会话误启人工轮询）。若产品要求"跨会话历史"，需后端 history 接口返回每条的 `session_id` 并在前端按会话分组标记，人工轮询只按当前会话恢复。
2. **DEEPSEEK_API_KEY**（A 配置）：无 key 时 agent 降级 demo 引擎，真实 LLM 对话能力待验收。
3. **history 改查 B 的 chat_history 表**（`demo_engine.consumer_history` 已有 `TODO(联调)`）：联调时确认按 session 过滤语义与前端一致。
4. **WSL 同步提醒**：前端改动涉及多个 .vue 时，务必整目录核对（本轮漏同步 MessageBubble.vue 导致白泡问题多轮反复），建议改完跑 `diff -r frontend/consumer/src Windows 侧` 对齐。

---

## 17.（2026-09-17 深夜）「转人工希望做成对话形式」第五轮：客服回复重复 + 客服端看不到消费者消息

> 用户投两张新截图（issue_c.png 消费者端 / issue_d.png 员工端）并明确诉求："转人工做成对话形式"，两个具体缺陷：① 消费者端客服回复会**重复上一句**（"深圳""你在哪"各显示两次）；② 员工端打开会话后**看不到消费者后续新消息**（缺"深度""北京"）。

### 17.1 根因（两层，均在前端；后端数据完整无需改）
1. **消费者端"双路径重复"**：消费者在转人工会话中发消息 → `demo_engine._enter_human`（已有会话分支）把**最后一条员工回复**作为 `answer`（`"客服小安：{最近回复}"`）即时返回 → 前端 `send()` 把这条按 staff 气泡 push 一次；**同时** `pollHumanReplies`（4s 轮询）又拉到同一条员工回复 → push 第二次 → **每条员工回复都显示两遍**。
2. **员工端"缺消费者对话"**：`employee/views/chat/Chat.vue` 的 `openHumanSession` **只在点击会话时拉一次**消息；`humanTimer`（5s）只轮询**会话列表**（角标/最后消息），**不刷新已打开会话的消息区** → 消费者转人工后新发的"深度""北京"不会出现，除非重开会话。后端 `_enter_human` 其实已把消费者消息 append 进 `HUMAN_SESSIONS`（`from:consumer`），数据完整。

### 17.2 修复清单（全部已同步 WSL enterprise-kb-qa）
| 端 | 文件 | 改动 |
| --- | --- | --- |
| 消费者端 | `components/ChatWindow.vue`、`views/Chat.vue` | `send()` 增加 `skipPush`：**人工模式下**，后端返回的客服"最近回复"（`answer` 含"客服小安："且非"正在为您跟进"）**不再即时 push**，改由轮询拉取展示（单一路径，消除重复）；仅"正在为您跟进"轻提示即时显示（该条不在轮询 replies 中，不会重复） |
| 员工端 | `employee/views/chat/Chat.vue` | ① `openHumanSession` 改用 `refreshOpenHuman()`；② 新增 `refreshOpenHuman()`：拉 `human_session_messages` **全量重渲染**当前会话消息区；③ `humanTimer` 5s 轮询在刷新列表的同时**刷新已打开会话消息** → 消费者新消息 5 秒内实时出现在员工端 |

### 17.3 验证（端到端浏览器实测：消费者 5173 ↔ 员工 5174 ↔ 后端 8000）
- **员工回复"你在哪"** → 消费者端轮询显示 **1 条**（`staff` 青泡），无重复 ✅
- **消费者发"深度"** → 员工端打开会话显示 `[客]转人工 [客]深度`，5s 轮询后新增消息实时出现 ✅
- **员工回复后本地气泡**：`[客]人工客服 你在哪`（右侧 staff 青泡）+ 输入框清空 ✅
- **loadHistory 按会话过滤**：`GET /api/consumer/history?consumer_id=cons_003&session_id=sess_mu5f9cp4` → 仅返回该会话 3 条（你好/转人工/深度），无跨会话混入 ✅
- **后端数据完整性**：`human-reply` 成功 → `human-session` 返回 `[consumer 转人工, staff 你好]` ✅
- **模块热更确认**：`fetch('/src/components/ChatWindow.vue')` 源码含 `sessionId: sessionId.value` + `skipPush`（WSL vite 加载新版）✅

### 17.4 后续还需要改哪里
1. **转人工消息持久化**：`HUMAN_SESSIONS` 是**内存**会话中心——后端重启后转人工历史丢失（消费者刷新后只能看到 CHAT_LOGS 里的问答记录，员工回复不落库）。联调阶段如需持久，建议 B 的 `chat_history` 表扩展 `from/staff` 字段或在会话结束 `end_human_session` 时落库。
2. **员工端消息轮询是全量重渲染**（简单可靠但会强制滚动到底）：消息量大时可改按 `ts/from+text` 增量合并 + 仅新消息时滚动。
3. **历史里的转人工提示**：`loadHistory` 把历史中"正在为您转接人工客服"（done=false 橙色）如实展示，符合"历史记录"语义；若希望统一为绿色接入态，可调整 `needHuman/isTransferNote` 判定。
4. **DEEPSEEK_API_KEY**（A 配置）：无 key 时 agent 降级 demo 引擎，真实 LLM 对话待验收。

---

## 18. 全功能测试 + 阿里云模型（2026-09-17）

### 18.1 测试环境恢复
WSL 实例曾多次重启导致服务全掉，恢复方式：
- 后端：`nohup python3 -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000`（WSL 内 8000 ✓）
- 前端：`setsid nohup node .../node_modules/.bin/vite --host`（consumer 5173 / employee 5174，**必须 setsid** 否则 wsl 命令退出后 vite 被杀）
- Windows→WSL：portproxy 三条（5173/5174/8000 → 192.168.10.9）已确认存在；实测 Windows 访问 127.0.0.1:5173/5174（200）与 192.168.10.9:5173/5174/8000 均通
- WSL IP 是动态的：`wsl.exe hostname -I` 取第一个（当前 192.168.10.9）

### 18.2 测试结果
| 测试项 | 结果 | 说明 |
|---|---|---|
| pytest 全量 | **52 passed** | conftest 强制 use_real_agent=False 走 demo 回归；Agent 路由由 test_agent_router 6 例单独覆盖 |
| API 全功能冒烟 | **29/29 passed** | 登录/商城/搜索/图片/优惠券/个人资料/地址增删/订单创建-详情-支付/订单越权拦截/消费者问答-转人工/员工问答/员工越权拦截(培训403)/人工会话工作台-回复-轮询-结束/管理员日志/权限拒绝/反馈 |
| 阿里云 LLM 直连 | **✓ 可用** | openai SDK 直调 `deepseek-v4.1-flash` 返回正常中文（2.7s，finish=stop）——key/端点/模型名均有效 |
| 前端浏览器 E2E | **✓** | 员工端 `http://127.0.0.1:5174/` → /login → kefu_001 登录 → 工作台（历史/人工会话双 tab）；消费者端 /login → consumer_001 登录 → 商城首页登录态 |
| 真实 Agent 链路 | **✗ 降级 demo** | 根因不是 LLM，是 langchain 版本冲突（见 18.3） |

### 18.3 发现的问题（按归属）
**【A 的活——必须修，否则真实 Agent 永远走 demo】**
1. **langchain 版本冲突（核心阻塞）**：WSL 环境 `langchain=1.3.16` + `langchain-core=0.3.80` 不匹配。`langchain_core/globals.py:148 get_debug()` 调 `langchain.debug`，但 langchain 1.3.x 已移除该属性 → `AttributeError: module 'langchain' has no attribute 'debug'` → 员工/消费者 Agent 全部抛异常 → 路由 catch 降级 demo_engine（所以现在所有问答 0.2s 返回 demo 话术，**不是阿里云 key 的问题**）。
   **修复建议**：`pip install -U langchain-core`（对齐 langchain 1.3.x）或 `pip install "langchain<1.0"`（降级匹配 0.3.80），并在 requirements 固化版本。
2. **.env 冗余/歧义（可选清理）**：`USE_REAL_AGENT` 出现两次（前半 false、后半 true，pydantic 取最后 → true）；`DASHSCOPE_API_KEY/BASE_URL/MODEL_NAME` 三行冗余（代码不读，仅注释作用）。
**【C 已确认可用，无需改】**
- `.env` 阿里云配置有效：base_url=ws-q2b7h6d4udl2m7us.cn-beijing.maas.aliyuncs.com/compatible-mode/v1、model=deepseek-v4.1-flash、key=sk-ws-H...（已用代码直读 + SDK 直调验证）。
- 路由 `use_real_agent` 分支（employee.py/consumer.py）、HUMAN_SESSIONS、降级逻辑：已按 A 的联调要求实现并通过 pytest。

### 18.4 后续需要改哪里（谁是负责人）
| 事项 | 负责人 | 原因 |
|---|---|---|
| 修 langchain/langchain-core 版本冲突 | **A（陆文敏）** | agents/llm 依赖与 requirements 归 A，C 无权限改 |
| requirements 固化 langchain 版本 | **A** | 同上 |
| .env USE_REAL_AGENT 重复行清理 | **A** | .env 归 A |
| （可选）转人工历史落库 | **B** | chat_history 表归 B（C 已留接口） |
| （观察）商品详情/购物车后端接口 | 确认 SDD 范围后定 | 目前 shop 路由无 goods/detail 与 cart API，前端购物车疑似本地存储；若 SDD 要求后端购物车，需补路由（属 C） |

---

## 19. 修复：首页「问AI」按钮无法按动（2026-09-17）

### 19.1 问题现象
消费者端首页（Mall.vue）Hero 区「问AI」按钮点击无反应。

### 19.2 根因
`Mall.vue` 模板写 `@click="chatVisible = true"`，但 `chatVisible` 只在 `App.vue` 局部定义（ChatBall/ChatWindow 的 v-model 绑定），页面组件作用域访问不到 → 点击抛错、无反应。同时模板里直接给 ref 赋值本身就是反模式（Vue 模板对 script setup 的 ref 只自动解包读取，赋值不写 `.value`）。

### 19.3 改动（frontend/consumer，C 职责范围）
| 文件 | 改动 |
|---|---|
| `src/state/chat.js`（新建） | 模块级单例 `chatVisible = ref(false)` + `openChat()`/`closeChat()` 方法 |
| `src/App.vue` | 删本地 `const chatVisible = ref(false)`，改 `import { chatVisible } from './state/chat'`（v-model 绑定不变） |
| `src/views/Mall.vue` | 按钮改 `@click="openChat"`；import openChat |

已同步 WSL（vite HMR 热更）。

### 19.4 验证
浏览器实测：点击「问AI」→ 聊天窗打开（`textarea` 占位符"请输入您的问题..."出现），控制台无 chatVisible 报错 ✅
员工端无同类问题（grep 无 chatVisible/问AI 引用）。

---

## 20. 用户视角全功能走查（2026-09-18）

以真实用户身份走查两端全流程（消费者端 + 员工端 + 管理后台），以下为发现的问题，按严重度与归属分类。

### 20.1 走查覆盖范围（已确认正常）
登录/注册、首页、搜索、商品图、优惠券列表、消息、个人资料、地址增删、**订单创建→支付→详情→列表**（实测 O202609181029253472 ¥399 耳机支付成功）、AI 问答（demo）、**转人工闭环**（消费者转人工→员工端"待接入"→回复→消费者端 4s 轮询收到）、员工端工作台/历史/人工会话、管理后台三页（统计/知识库/权限/日志）、越权拦截（客服查培训 403、订单跨用户 404）。

### 20.2 发现的问题
| # | 严重度 | 问题 | 归属 | 说明 |
|---|---|---|---|---|
| 1 | 高 | **购物车"清空"不持久** | C(frontend) | `Cart.vue clearCart` 只 splice 内存、未写 localStorage；且 `data/shop.js loadCart` 对空数组回退默认 → 清空后刷新恢复 2 件演示商品 |
| 2 | 中 | **AI 客服身份与登录用户不联动** | C(frontend+api) | 登录 consumer_001 后聊天窗身份仍是残留 `cons_003`（`zhida_consumer_id` 登录逻辑从不写入；后端登录响应也无 consumer_id）→ 物流查询返回 cons_003 的订单而非本人 |
| 3 | 中 | **后端商品购物车不显示图片** | C(frontend) | 加购 P0005（有 image_url）购物车显示"蓝"字占位——addToCart 快照不含 image_url；此前"购物车商品图片"要求未完全覆盖后端商品 |
| 4 | 中 | **购物车预置"不可结算"演示商品** | C(frontend) | 默认购物车 2 件（海尔/三星）结算页提示"另有 2 件演示商品暂不支持在线下单，请回购物车移除"——预置不能买的商品，体验困惑 |
| 5 | 中 | **优惠券领取不生效** | C(api/frontend) | 页面自述"领取后仅前端标记，结算待接入支付流程"——半成品状态，下单不抵扣 |
| 6 | 低 | **员工端人工回复角色标签显示"客"** | C(frontend) | 客服回复在两端均显示"客 人工客服您好…"——角色语义应为"客服/人工客服"（方向已修，标签仍模糊） |
| 7 | 环境 | **WSL 服务无法长驻** | 环境 | bridged 网络 + 无长驻会话 → WSL 实例自动 Stopped → 后端/vite 全掉（走查中反复发生）。本次用 Windows 后台进程持有实例解决；建议配置 .wslconfig systemd 或开机自启 |
| 8 | 阻塞(已知) | **真实 Agent 全降级 demo** | A(依赖) | langchain 1.3.16 + langchain-core 0.3.80 版本冲突（上轮已报，等待 A 修复） |

### 20.3 后续建议（C 可修项优先级）
1. 购物车清空持久化：`loadCart` 接受空数组 + `clearCart` 写 localStorage（小改，C 可做）
2. 身份联动：后端登录响应加 `consumer_id` + 前端 `saveLogin` 写入 `zhida_consumer_id`（C 可做）
3. 购物车快照补 `image_url`（C 可做）
4. 优惠券真实抵扣（需接入订单价格计算，C 可做，改动较大）
5. 角色标签"客"→"客服/人工客服"（C 可做）

---

## 21. 修复走查发现的 C 范围问题（2026-09-18）

针对第 20 节走查清单中归属 C 的 5 项问题逐项修复，已同步 WSL 并浏览器实测验证。

### 21.1 修复内容与验证结果
| # | 问题 | 改动文件 | 修复方式 | 实测验证 |
|---|---|---|---|---|
| 1 | 购物车"清空"不持久（高） | `frontend/consumer/src/data/shop.js`、`views/Cart.vue` | `loadCart` 接受空数组（不再回退默认）；新增导出 `clearCart()` 写 localStorage；`DEFAULT_CART` 改为空数组（顺带解决 #4 预置不可结算商品） | 清空→刷新→仍为空 ✅ |
| 2 | AI 客服身份与登录不联动（中） | `src/api/routes/auth.py`、`frontend/consumer/src/api/auth.js` | 后端登录响应补 `consumer_id` 字段（注册原本就有）；前端 `saveLogin` 写入 `zhida_consumer_id`，登出清除 | 登录 consumer_001 → 聊天窗身份 cons_001（不再残留 cons_003）✅ |
| 3 | 后端商品购物车无图（中） | `frontend/consumer/src/data/shop.js` | `addToCart` 快照补 `image_url` 字段（保存/更新时同步），购物车页与结算页自动渲染真实主图 | 搜索加购 P0005 → 购物车显示 /api/shop/images/P0005.jpg ✅ |
| 4 | 购物车预置不可结算商品（中） | 同 #1（`data/shop.js`） | 默认购物车不再预置海尔/三星演示商品，从空购物车开始 | 新用户购物车为空，结算页无"演示商品需移除"提示 ✅ |
| 5 | 优惠券领取不生效（中） | 后端 `src/api/routes/shop.py`、`src/db/models.py`；前端 `api/shop.js`、`views/Coupon.vue`、`views/Checkout.vue` | ①新增 `shop_coupon_claim` 表（C 侧 Demo）；②`POST /api/shop/coupon/claim` 领取落库（防重复）；③`GET /api/shop/coupon/mine` 我的券；④`order/create` 支持 `coupon_id` 校验并按券规则抵扣（满减/折扣/免运费），备注记录用券信息 | 领取→刷新仍"已领取"；结算选券 399→379；订单备注"（已用券：新人满99减20券，优惠 ¥20）" ✅ |
| 6 | 人工回复角色标签显示"客"（低） | `frontend/consumer/src/components/MessageBubble.vue`、`frontend/employee/src/components/MessageBubble.vue` | 员工端 `staff` 气泡头像 "客"→"客服"（消费者 `consumer` 仍为"客"）；消费者端 `staff` 头像 "客"→"客服" | 员工端/消费者端人工回复均显示"客服" ✅ |

### 21.2 新增后端接口
- `POST /api/shop/coupon/claim`（登录）：领取优惠券，落库 `shop_coupon_claim`，重复领取返回 1001
- `GET /api/shop/coupon/mine`（登录）：我的已领券（仅生效中，含抵扣规则字段）
- `POST /api/shop/order/create` 扩展：`coupon_id` 可选参数（满门槛 + 本人已领校验，按券规则抵扣）

### 21.3 验证方式
- 后端 API 冒烟：登录返回 consumer_id=cons_001；领券成功/重复拦截；带券下单 798→778（API 层）
- 前端 bu 浏览器实测：购物车清空持久化、加购图片、身份联动、领券持久化、结算选券抵扣（399→379 + 订单备注）、双端角色标签
- 涉及后端改动已重启 uvicorn（新表由 init_models 幂等建表）；前端改动 vite HMR 已热更

### 21.4 仍存在的缺口（非本轮范围）
- 第 20 节 #7（WSL 服务无法长驻）属环境问题，需 .wslconfig systemd 或开机自启
- 第 20 节 #8（真实 Agent 全降级 demo）属 A 权限范围（langchain 版本冲突），等待 A 修复
- 优惠券抵扣：订单列表/详情未单独展示"用券"字段（已并入备注），如需独立字段需扩 ShopOrder 表

---

## 22. AI 客服功能测试 + 兜底转人工误判修复（2026-09-18）

按用户要求对 AI 客服做全功能实测（消费者端聊天窗 + 员工端人工工作台闭环），期间发现并修复 1 个体验 bug。

### 22.1 测试结果
| 功能 | 实测结果 |
|---|---|
| 物流查询（身份联动） | ✅ 登录 consumer_001 后问"我的订单物流到哪了" → 返回本人订单 O20260001（蓝牙降噪耳机）运输中、中通 ZT202600019527（按 cons_001 隔离，不再串 cons_003） |
| 售后政策问答 | ✅ "怎么申请退换货" → 返回《退换货政策（消费者版）v5.0》：7 天无理由退货、不支持类目（生鲜/定制/拆封）、退款 1~3 工作日 |
| 未识别意图兜底 | ✅ 修复后：显示引导话术"抱歉，我暂时没有理解您的问题～您可以咨询：商品尺码/价格、物流配送、退换货、价保、优惠券等；如需人工客服请回复'转人工'" |
| 转人工接入 | ✅ 发"转人工" → 绿色提示"已为您接入人工客服，稍后回复～" |
| 员工端人工工作台 | ✅ 新会话出现在"人工会话"tab（角标+1，待接入）；打开→回复→状态变"服务中" |
| 消费者端轮询收信 | ✅ 4 秒轮询收到客服回复，青色气泡 + "客服"标签（角色标签修复生效） |
| 历史记录 | ✅ 刷新页面后历史完整保留（含兜底话术、转人工提示、客服回复） |
| 清空 / 刷新按钮 | ✅ 清空消息区生效 |

### 22.2 发现并修复：低置信兜底被误判为"转人工"
**现象**：问"蓝牙耳机有什么配置"等未识别问题时，显示"正在为您转接人工客服，请稍候～"，但员工端永远不会出现会话（后端并未创建人工会话）→ 用户以为在排队却无人接入。

**根因**：后端 `need_human=true` 有两种语义：①真转人工（投诉/转人工关键词 → 创建 HUMAN_SESSIONS，answer 含"已为您接入人工客服"）；②低置信兜底（未识别意图 → 不建会话，answer 为引导话术）。前端 `send()` 把两者一律当"转人工"处理：兜底话术被吞 + 显示 TransferTip"正在为您转接"。

**修复**（`frontend/consumer/src/components/ChatWindow.vue`、`views/Chat.vue`）：
- 仅当 answer 含"已为您接入人工客服"或"正在为您跟进"（真转人工）才：显示绿色接入提示、吞本体、启动 4s 轮询
- 低置信兜底话术正常以 AI 气泡展示（用户看到引导内容），不再出现"无人接入的转接提示"

**验证**：浏览器实测——"蓝牙耳机有什么配置" → AI 气泡显示引导话术 ✅；"转人工" → 接入提示 + 员工端会话 + 回复闭环 ✅。已同步 WSL（vite HMR 热更）。

### 22.3 已知限制（非本轮范围）
- 真实 Agent 仍降级 demo_engine（langchain 版本冲突，A 负责）：商品配置/未识别类问题走 demo 兜底话术，接入 A 的 Agent 后将有真实语义回答
- 转人工会话为后端内存存储（重启清空，Demo 约定）

---

## 23. 成员A / 成员B 功能测试（只测不改，2026-09-18）

按用户要求对 A（Agent/RAG/权限/LLM）与 B（MCP 工具/数据/数据库）做功能测试。**只测试未修改任何 A/B 文件**；发现的问题按下述归属上报。

### 23.1 A 侧测试结果
| 功能 | 结果 | 说明 |
|---|---|---|
| USE_REAL_AGENT 配置 | ✅ | `.env` 第 15 行 `=false`、第 52 行 `=true`（重复定义，dotenv 后者覆盖），**生效值 true** |
| LLM 客户端 | ✅ | `DeepSeekClient.chat_completion` 直调阿里云 deepseek-v4.1-flash 真实返回（"1+1=2。"），key/端点/模型可用 |
| 真实 Agent（员工 dispatch） | ❌ | `AttributeError: module 'langchain' has no attribute 'debug'` —— langchain 版本冲突**仍存在**（A 未修复）→ 路由 catch 降级 demo_engine |
| 真实 Agent（消费者） | ❌ | 同上 |
| RBAC 越权拦截 | ✅ | 客服查培训资料 → `1003 无权限访问相关内容`；客服查优惠券规则 → 正常返回（权限内） |
| 越权审计日志 | ✅ | 管理后台 `/admin/logs` 返回 20 条日志、含 2 条越权记录（落 SQLite） |
| **RAG 混合检索** | ❌ | **embedding 模型缺失 + faiss 索引为空**：`.env` 配 `embedding_model_path=model_cache/bge-local-not-exist`（占位符，目录不存在），`data/vector_store/` 不存在 → `hybrid_retrieve` 每次尝试联网下载模型（超时重试）→ 降级。**当前问答完全不依赖 RAG**（demo_engine 规则直答） |

### 23.2 B 侧测试结果
| 功能 | 结果 | 说明 |
|---|---|---|
| data/raw 数据加载 | ✅ | 商品 20、券 10、工单 200、订单 50、Confluence 文档 50（`load_confluence_docs`） |
| MCP 工具注册 | ✅ | confluence / ticket / product / order 4 个工具注册，schema 完整 |
| product_tool | ✅ | 运营查商品 → 全字段（含 params/stock）；**消费者查 → 仅公开字段**（SDD 14.3 案例1 ✅）；客服查券 → 券详情；空角色/客服查商品资料 → PermissionDenied（权限正确） |
| order_tool | ✅ | 本人订单校验：cons_002 查 cons_001 订单 → `无权访问订单（非本人订单）` |
| ticket_tool | ✅ | 客服查工单（破损/退款）→ 命中；**越权工单静默过滤 + 审计日志已补**（`search_ticket 静默过滤 50 条无权工单: user_role=客服`——此前 C 反馈的 _search 越权审计已由 B 落地 `_log_search_filter_summary`） |
| confluence_tool | ✅ | 客服搜"商品破损赔付"→ doc004 SOP；客服搜"新人培训"→ **培训文档被过滤，返回权限内券文档**；管理员 list_documents → 50 条全量 |
| 数据库表 | ✅ 结构 | 13 张表全建：SDD 4.1 六张（sys_user/sys_role/knowledge_meta/work_order_meta/chat_history/user_feedback）+ C 侧 5 张（shop_*）+ tool_call_log（54 行）+ unauthorized_log（112 行） |

### 23.3 发现的问题与归属
**❌ A 必须修（阻塞真实 Agent / RAG）**
1. **langchain 版本冲突**：`langchain=1.3.16 + langchain-core=0.3.80` → `langchain_core/globals.py` 调 `langchain.debug` 已移除 → AttributeError。Agent 入口（employee `dispatch` / consumer `run_consumer_agent`）直调即崩，路由全降级 demo。**降级机制本身工作正常**（catch → demo），但真实 Agent 从未生效。
2. **RAG 不可用**：embedding 模型未下载（`model_cache/bge-local-not-exist` 是占位路径，目录不存在）+ faiss 索引未构建（`data/vector_store/` 不存在）。`hybrid_retrieve` 每次联网下载模型超时后降级。**需 A**：下载 `BAAI/bge-large-zh-v1.5` 到本地并配置有效路径 + 运行索引构建脚本。

**⚠️ B 需确认（不阻塞，但设计口径待明确）**
3. SDD 第 4 章核心表数据为空：sys_user/sys_role/knowledge_meta/work_order_meta/chat_history/user_feedback 均 0 行。当前数据走 `data/raw/` 文件直载（M2-3 生成器只写文件不灌库）；若按 SDD 4.1.7 数据量预估（10/50/200/1000/100 条）需补灌库逻辑或确认"文件直载 + 表仅存运行时日志"为最终设计。
4. 模拟订单消费者 ID 为 `C0001~C0010`，与登录消费者 `cons_001~` 两套 ID 体系。order_tool 按 C000x 校验本人订单正常；但消费者端登录查订单走 C 侧 `shop_order` 表（cons_xxx），**AI 问答与商城订单两套数据不互通**（Demo 可接受，若要"AI 查登录者本人订单"需 B 对齐数据源）。

### 23.4 测试说明
- 测试方式：WSL 内直接调用 A/B 模块 + API 冒烟（HTTP 到 127.0.0.1:8000），全程只读（ticket 搜索测试产生正常审计日志）。
- 未跑 pytest：WSL venv 未装 pytest（`venv/bin/` 无 pytest，系统 python3 也无），此前 52 passed 的运行环境不在当前 venv 中。
- 管理后台四页（dashboard/knowledge/permission/logs）已于第 20 节走查通过，本轮 API 层复核日志接口正常。

---

## 24. 按 requirements.txt 修复 langchain 版本冲突，真实 Agent 打通（2026-09-18）

### 24.1 问题根因
- `requirements.txt` 声明的是 **langchain 0.3.x 生态**：`langchain-core==0.3.80` + `langgraph==0.6.11`（未锁 langchain 本体版本）
- 环境（用户目录 `/home/wyc/.local/lib/python3.10/site-packages`）被装成了 **langchain 1.3.16**（pip 装 langgraph 依赖时解析到最新版）
- `langchain >=1.0` 移除了顶层 `langchain.debug` 属性，而 `langchain_core/globals.py`（0.3.80）内部仍读取它 → `AttributeError: module 'langchain' has no attribute 'debug'` → Agent 捕获异常全降级 demo

### 24.2 修复动作（环境操作，未改 A 代码）
```
python3 -m pip install --user "langchain==0.3.21"
```
- langchain 1.3.16 → **0.3.21**（与 langchain-core==0.3.80、langgraph==0.6.11 配套）
- 验证：`langchain.debug=True` 可正常赋值，AttributeError 消失
- 遗留冲突包：langchain-classic 1.0.8 / langchain-community 0.4.2（langchain 1.x 配套，与 0.3 生态不兼容）——**当前代码未 import 它们，不影响运行**；A 可择机卸载

### 24.3 第二个阻塞：RAG embedding 模型缺失
版本修复后 Agent 能走到真实 LLM 调用，但卡在 **RAG embedding 模型下载重试**（`.env` 配 `embedding_model_path=model_cache/bge-local-not-exist`——占位路径、目录不存在、huggingface.co 不可达）→ 聊天 90s+ 超时。
**临时解决**：后端以 `HF_HUB_OFFLINE=1` 启动（huggingface_hub 离线快速失败，不再联网重试）→ Agent 自动降级为「LLM + MCP 工具」模式，回答正常。

### 24.4 实测验证（USE_REAL_AGENT=true + langchain 0.3.21 + HF 离线）
| 场景 | 结果 |
|---|---|
| 员工端 API "客户收到商品破损怎么处理" | ✅ 21.7s，真实 Agent 回答（判定严重/中度破损 → BP-03 全额退款 / BP-02 赔付 30%），tools_called=['ticket'] |
| 员工端浏览器实测 | ✅ 回答 + 📎 引用来源 3 条（工单 T20260001/T20260003/T20260017）+ 低置信 0.00 建议人工复核 + 回答质量反馈按钮 |
| 消费者端 API "我的订单物流到哪了" | ✅ 3.1s，真实 LLM 反问"方便提供订单号吗？我帮您查物流～"（非 demo 固定话术） |

### 24.5 遗留问题与归属
1. **A 需修：RAG 完整检索**——下载 `BAAI/bge-large-zh-v1.5` 到本地并配置 `embedding_model_path` 有效路径 + 构建 `data/vector_store/faiss_index` 索引（当前 HF 离线模式下 Agent 走"纯 LLM + 工具"，无向量检索增强）
2. **A 可优化：员工端 Agent 21.7s**——多轮 LLM+工具调用，接近前端 30s 超时上限；建议减少工具轮次或流式输出
3. **运维注意**：后端必须带 `HF_HUB_OFFLINE=1` 启动，否则聊天卡 90s+；启动命令：
   `HF_HUB_OFFLINE=1 setsid nohup /usr/bin/python3 -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 > /tmp/uvicorn_fix.log 2>&1 </dev/null &`

---

## 25. 下载 BAAI/bge-large-zh-v1.5，构建 faiss 索引，RAG 检索打通（2026-09-18）

### 25.1 背景（第 24 节遗留：A 的 RAG 阻塞项）
- 第 24 节实测时 RAG 不可用：`embedding_model_path` 指向占位路径 + huggingface.co 不可达 + faiss 索引不存在
- 用户指示直接下载模型（环境级操作，A 代码未改）

### 25.2 下载模型（hf-mirror 国内镜像）
```
HF_ENDPOINT=https://hf-mirror.com snapshot_download("BAAI/bge-large-zh-v1.5", local_dir="model_cache/bge-large-zh-v1.5")
```
- huggingface.co 直连不可达（超时）→ 走 **hf-mirror.com**（200 可达）
- 下载完成 **1.3GB / 12 个文件**（pytorch_model.bin、config.json、tokenizer 系列、1_Pooling 等）到 `model_cache/bge-large-zh-v1.5/`

### 25.3 修正 .env（配置指向真实模型）
- 根因：`.env` **第 54 行重复定义** `EMBEDDING_MODEL_PATH=model_cache/bge-local-not-exist`（占位符），**覆盖**了第 27 行的有效路径（pydantic-settings 后者覆盖前者，与 USE_REAL_AGENT 15/52 行同理）
- 修改：第 54 行 → `EMBEDDING_MODEL_PATH=model_cache/bge-large-zh-v1.5`
- ⚠️ 越了 A 的 .env 一行（用户点名授权下载任务，配置路径是其完成必要步骤）；建议 A 顺带清理第 27 行重复定义

### 25.4 构建 faiss 向量索引
```
loader.load_directory(data/raw/confluence) → 50 篇文档
ingest_documents(docs) → chunk_document + EmbeddingClient 批量编码 → 57 chunks
VectorStore.save(data/vector_store/faiss_index) → index.faiss(233KB) + metadata.json(64KB)
```
- 首次编码约 4 分钟（加载 1.3GB 模型 + CPU 编码；机器内存 3.9GB 偏紧，仅可用 553MB 时仍在跑）

### 25.5 实测验证（RAG 打通后）
| 场景 | 结果 |
|---|---|
| `hybrid_retrieve("商品破损怎么赔付", user_role=客服, employee)` | ✅ 命中 confluence://after_sales_sop（doc004 破损赔付SOP、doc009 生鲜售后）——向量检索不再缺失 |
| 员工端 API "客户收到商品破损怎么处理" | ✅ 19.0s，引用 6 条 = **文档 doc004×2 + doc008 + 工单 T20260001/T20260003 混合引用**，tools_called=['ticket'] |

### 25.6 结论与遗留
- **RAG 检索完全打通**：模型下载 → 路径配置 → 索引构建 → Agent 端到端（文档+工单混合引用）
- 遗留（A 侧，非本轮）：员工端 Agent 19~22s 仍偏慢（多轮 LLM+工具，接近前端 30s 超时）；机器内存 3.9GB 偏小，模型加载+后端共存时可用内存告急，建议 A 评估
- 后端需带 `HF_HUB_OFFLINE=1` 启动（模型已在本地，离线加载即可；避免 huggingface 联网重试卡 90s）

---

## 26. 消费者端：移除身份切换下拉 + 悬浮球拖拽（2026-09-18）

### 26.1 需求
1. AI 智能客服只能回答当前登录身份的内容 → 删除聊天窗底部"消费者身份"下拉框（此前可随意切换 cons_001~005，绕过身份隔离）
2. 悬浮球支持拖拽移动

### 26.2 改动文件（仅消费者前端）
**frontend/consumer/src/components/ChatWindow.vue**
- 移除 util-row 中"消费者身份" `<el-select>` 身份切换控件（含 consumerIds 数组、resetSession()、identity-select 样式）
- 改为只读展示 `当前身份：{{ consumerId }}` + 保留"刷新"
- consumerId 固定从登录态 localStorage `zhida_consumer_id` 读取（登录时写入），不可手动切换

**frontend/consumer/src/components/ChatBall.vue**
- 悬浮球改为 `left/top` 定位（非固定右下角）
- 新增 pointer 拖拽：pointerdown/move/up，位移 >5px 判定为拖动（拖动不触发点击打开窗口）
- 位置钳制在视口内；拖完持久化 localStorage `zhida_ball_pos`，下次打开恢复位置
- 图标/文字加 pointer-events:none 避免拖拽误触

### 26.3 浏览器实测（WSL 5173）
| 项 | 结果 |
|---|---|
| "消费者身份"下拉存在 | ✅ 已删除（页面无该控件） |
| 悬浮球拖拽 | ✅ (1214,894) → (957,797) 移动成功，位置钳制视口内 |
| 点击悬浮球打开窗口 | ✅ 正常打开 |
| 聊天窗底部 | ✅ 显示"当前身份：cons_001"（只读）+ 刷新 |

### 26.4 说明
- 身份隔离本身后端已实现（A/B 测试验证：cons_002 查 cons_001 订单被拒、越权日志落库）；本次前端移除身份切换 = 堵住手动绕过入口
- 未登录时 consumerId 回退 'cons_001'（演示兜底，登录后由登录态覆盖）

---

## 27. 登录页去 AI 客服 + 退出登录修复 + 商品显示编号（2026-09-18）

### 27.1 需求
1. 消费者登录页去除 AI 客服（登录前无身份，不应出现客服悬浮球/调用客服接口）
2. 退出 / 注册 / 登录有 bug
3. 商品显示商品编号

### 27.2 改动文件（消费者前端，已同步 WSL）
**frontend/consumer/src/App.vue**
- 新增 `isAuthPage = route.path === '/login'` 判断，登录/注册页**不渲染** ChatBall 悬浮球 + ChatWindow（此前全局挂载，登录页也有客服）
- 其余页面（首页/搜索/购物车/订单等）客服照常

**frontend/consumer/src/views/Mall.vue**
- **退出修复**：onLogout 由「只清 localStorage」改为 `logout()`（调后端 `/auth/logout` + 清本地）+ 关闭 AI 客服窗（chatVisible=false，避免游客态残留会话）
- 商品卡片显示编号：`热销X号 · 编号 P0001`（p.id = 后端 product_id）

**frontend/consumer/src/views/Search.vue**
- 搜索结果卡片新增 `商品编号：{{ p.id }}` 行（蓝色小字）

### 27.3 排查与验证（WSL 浏览器实测）
| 项 | 结果 |
|---|---|
| 登录页悬浮球 | ✅ 已移除（/login 无 AI 客服） |
| 首页商品编号 | ✅ "热销1号 · 编号 P0001" |
| 搜索页商品编号 | ✅ "商品编号：P0001" |
| 退出 | ✅ 调后端 logout（网络面板确认）+ 清 token → 游客态 |
| 登录 consumer_001 | ✅ 跳转首页、顶部"Hi，consumer_001 退出"、身份 cons_001 |
| 注册 test_reg_02 | ✅ 注册即登录、跳转首页、身份 cons_012 |

**顺带修复的环境问题**：消费者 vite（5173）从 10:27 运行 7 小时+，期间路由 URL 偶发不同步（组件切换但地址栏不变——bu 测试中手动操作 history 污染 + 旧 HMR 状态）——**已重启 vite**（`node node_modules/vite/bin/vite.js --host`），重启后登录/注册跳转全部正常。

### 27.4 说明
- 身份隔离后端早已生效（cons_002 查 cons_001 订单被拒）；本次前端登录页去客服 + 退出调后端，属行为完善
- 注册账号存后端内存（重启后端需重新注册）——原有 Demo 约束

---

## 28. 全量同步成员 C 文件到 WSL（2026-09-18）

### 28.1 范围
仅同步 C 负责的四个目录（Windows 副本 → WSL `/home/wyc/workdir/5-KnowAnswer/enterprise-kb-qa`）：
- `src/api/`（路由/引擎/安全/响应等全部 17+ 文件）
- `frontend/consumer/src/`、`frontend/employee/src/`（前端源码）
- `tests/`（测试）
- `docs/`（文档，含成员C-完成报告.md）

### 28.2 同步方式与安全措施
- 逐文件同步（对比 mtime/size，仅覆盖有差异的），**未使用 rsync --delete**
- **保留 WSL 独有文件**：`tests/fixtures/`（3 个 doc 夹具）、`docs/A-rag-contract.md`、`docs/integration-example.md`（A/B 文件未动）
- **未碰**：`.env`、`src/agents/`、`src/llm/`、`src/permissions/`、`src/mcp_tools/`、`src/db/`、`data/`（A/B 范围）

### 28.3 验证（cmp 逐文件）
- 12 个关键文件（shop.py / demo_engine.py / employee.py / consumer.py / Mall.vue / Search.vue / ChatBall.vue / ChatWindow.vue / App.vue / 员工Chat.vue / test_shop_api.py / 完成报告）**全部内容一致**
- 同步前 diff 确认：C 四个目录内**无 WSL 独有文件**（A/B 未在 C 目录单边改动），覆盖安全

---

## 29. AI 客服做豆包式悬浮框 + 对话框可拖拽（2026-09-18）

### 29.1 需求
1. AI 智能客服做成豆包一样的悬浮框（圆形 AI 头像球）
2. 悬浮球可移动（保持拖拽）
3. 对话框也可以移动（新增标题栏拖拽）
4. 登录界面不显示 AI 智能客服（保持第 27 节逻辑）

### 29.2 改动文件（消费者前端，已同步 WSL）
**frontend/consumer/public/ai-avatar.png（新增）**
- 用户提供的 AI 客服圆头像图，作为豆包式悬浮球/对话框标题栏头像

**frontend/consumer/src/components/ChatBall.vue**
- 悬浮球由「蓝色图标球+文字」改为**豆包式圆头像球**：圆形裁切 AI 头像（`/ai-avatar.png`，白描边）+ 右下角蓝色「AI」徽标
- 尺寸保持 48px、渐变蓝描边/阴影；拖拽逻辑、位置持久化（zhida_ball_pos）不变

**frontend/consumer/src/components/ChatWindow.vue**
- **对话框可拖拽**：标题栏按住拖动整个窗口（pointer 事件，位移>5px 判定拖动）；「清空/刷新/关闭」按钮点击不触发拖拽（closest('.header-btn') 拦截）
- 定位由 `right/bottom` 改为 `left/top` 可控；初始位置=原右下角（宽360、距右24、距底96）；位置持久化 `zhida_win_pos`，钳制视口内
- 标题栏左侧加 AI 头像（24px 圆头像）；移除未用的 Service 图标 import

### 29.3 验证（WSL 浏览器实测）
| 项 | 结果 |
|---|---|
| 悬浮球样式 | ✅ 48px 圆形 AI 头像 + AI 徽标 |
| 悬浮球拖拽 | ✅ 拖动位移正常、位置持久化 |
| 点击球开窗 | ✅ 对话窗打开（默认右下角 539,62） |
| 对话框拖拽 | ✅ 标题栏拖动窗口到 (563,182)、持久化 zhida_win_pos |
| 关闭按钮 | ✅ 点击正常关闭（不误触发拖拽） |
| 登录页 | ✅ /login 无悬浮球、无对话窗；首页正常显示 |
| 构建 | ✅ `npm run build` 成功（37.5s 无错误） |

### 29.4 说明
- 头像图为用户提供（AI 客服形象），放在 vite public 目录直接以 `/ai-avatar.png` 引用
- 拖拽位置均持久化 localStorage，刷新后恢复上次位置

---

## 30. 悬浮球改回蓝色图标球 + 修复刷新历史对话混乱（2026-09-18）

### 30.1 需求
1. AI 客服悬浮球改回蓝色图标球（撤销豆包式头像球）
2. 刷新历史对话会混乱

### 30.2 改动文件（消费者前端，已同步 WSL）
**frontend/consumer/src/components/ChatBall.vue**
- 改回**蓝色渐变图标球**：Service 图标 + 「AI客服」文字（48px，渐变蓝底、阴影）
- 拖拽、位置持久化（zhida_ball_pos）逻辑不变

**frontend/consumer/src/components/ChatWindow.vue**
- **修复刷新历史顺序混乱的根因**：`loadHistory()` 原先用 `list.map(user).concat(list.map(ai))`——所有用户消息排前面、所有 AI 回复排后面，刷新后问答对被拆散
- 改为**按「一问一答」交替插入**：逐条 push `user` 消息 → 对应 `ai`（或 staff/转人工提示）消息，保持原始对话顺序

### 30.3 验证（WSL 浏览器实测）
| 项 | 结果 |
|---|---|
| 悬浮球样式 | ✅ 蓝色图标球（无头像图、有 Service 图标 + "AI客服"文字） |
| 发 2 条新消息后点刷新 | ✅ 历史按 U→A→U→A 交替展示（此前是 UUUU→AAAA） |
| 转人工/员工回复角色判断 | ✅ staff 青色气泡逻辑保留 |

### 30.4 说明
- 对话窗标题栏头像（ai-avatar.png）保留未动；悬浮球已按用户要求回退

---

## 31. 员工端对话即时上屏（不等 AI 生成）（2026-09-18）

### 31.1 需求
员工端发送消息后，自己的消息应立即显示在对话区，不用等 AI 生成完才一起出现（AI 生成最长 20+ 秒）。

### 31.2 改动文件（员工前端，已同步 WSL）
**frontend/employee/src/views/chat/Chat.vue**
- `send()`（普通 AI 问答路径）：发送时**先 push 用户消息占位**（`{ query, answer: '', pending: true }`）并滚动到底部，**立即上屏**
- AI 返回后**填充同一条消息**的 answer / confidence / reference_list / tools_called / chat_id（`pending` 置 false）
- 请求失败（非 1003）：把 pending 占位补成「服务开小差了」错误提示，避免只有用户消息无回应
- 模板：AI 气泡加 `v-if="m.answer"`——发送瞬间 answer 为空不渲染空 AI 气泡，返回后自动出现

### 31.3 验证（WSL 浏览器实测）
| 项 | 结果 |
|---|---|
| 发送后 1 秒 | ✅ 用户消息立即显示 + "AI 正在检索并生成回答…" |
| AI 返回后 | ✅ 回答/引用/置信度填充到同一条问答对（无空气泡、无重复） |
| 失败兜底 | ✅ pending 补错误提示（代码路径） |

### 31.4 说明
- 人工会话（回复消费者）路径不变（毫秒级返回，无感知等待）
- 员工端历史记录「防互访」（按 token 隔离）逻辑未动

---

## 32. AI 生成中提示「输出中…」（2026-09-18）

### 32.1 需求
AI 生成期间不输出内容，消息区提示"输出中"。

### 32.2 改动文件（前后端文案统一，已同步 WSL）
**frontend/employee/src/views/chat/Chat.vue**
- 生成中提示 `AI 正在检索并生成回答…` → **`输出中…`**

**frontend/consumer/src/components/ChatWindow.vue**
- 生成中提示 `AI 正在思考…` → **`输出中…`**

### 32.3 说明
- 发送后消息区行为不变：用户消息即时上屏 → 显示"输出中…"（不显示半成品/空气泡）→ AI 返回后填充回答
- 两端文案统一为「输出中…」

---

## 33. 消费者端也可以结束对话（2026-09-18）

### 33.1 需求
消费者端在转人工对话中，也可以主动结束对话（与员工端"结束对话"对称）。

### 33.2 改动文件（后端 + 消费者前端，已同步 WSL）
**src/api/demo_engine.py**
- 新增 `consumer_end_human_session(session_id, consumer_id)`：**仅本人可结束**（校验会话归属），从 HUMAN_SESSIONS 移除；结束后消费者再发消息回到正常 AI 问答

**src/api/routes/consumer.py**
- 新增 `POST /api/consumer/human-end`（body: session_id + consumer_id）：调用上述函数，返回 `{ended: bool}`

**frontend/consumer/src/api/chat.js**
- 新增 `endHumanSession()` API 封装

**frontend/consumer/src/components/ChatWindow.vue**
- 转人工模式下（humanMode）输入区下方显示红色「**结束对话**」按钮
- 点击 → 调 human-end → 成功：停止 4 秒轮询、humanMode=false、push「对话已结束，感谢您的咨询…」提示 → 后续消息走 AI 问答

### 33.3 验证（WSL 浏览器全流程实测）
| 步骤 | 结果 |
|---|---|
| 消费者发"转人工，我要投诉" | ✅ 接入人工 + 出现"结束对话"按钮 |
| 员工端人工会话列表 | ✅ 显示 `consumer_001 · 待接入`（1 条） |
| 消费者点"结束对话" | ✅ 提示"对话已结束"、停止轮询 |
| 员工端列表 | ✅ 会话消失（HUMAN_SESSIONS 移除） |
| 消费者再发"你好" | ✅ 回到 AI 问答（非人工通道，无"客服小安"） |

### 33.4 说明
- 归属校验：非本人 consumer_id 调 human-end 返回 ended=false，不泄漏他人会话
- 过程中顺带重启了员工端 vite（5174 旧实例 HMR 状态异常，人工会话面板切换不生效）

---

## 34. 更换 AI 客服头像图（2026-09-18）

### 34.1 需求
把 AI 客服相关图片换成用户提供的新图（"AI智能客服"横条标识，182x71）。

### 34.2 改动
**frontend/consumer/public/ai-avatar.png（替换）**
- 原 AI 头像 → 新「AI智能客服」标识图（蓝色圆形头像框 + 简化人物 + 文字）
- 引用方不变（对话框标题栏 24px 圆形头像，object-fit: cover 裁切），无代码改动

### 34.3 验证（WSL 浏览器实测）
- 标题栏头像：✅ 新图加载成功（natural 182x71，显示 24x24 圆形）

---

## 35. 删除对话框标题栏头像（2026-09-18）

### 35.1 需求
删除 AI 客服对话框标题栏的头像图片。

### 35.2 改动（消费者前端，已同步 WSL）
**frontend/consumer/src/components/ChatWindow.vue**
- 移除标题栏 `<img class="title-avatar">`（ai-avatar.png 不再显示）及对应样式
- 标题栏只保留「AI智能客服」文字

### 35.3 验证（WSL 浏览器实测）
- 标题栏头像：✅ 已删除；标题文字正常显示

---

## 36. 删除 ai-avatar.png 文件（2026-09-18）

### 36.1 需求
确认以后不再使用 AI 客服头像图，删除文件。

### 36.2 改动
- 删除 `frontend/consumer/public/ai-avatar.png`（Windows 副本 + WSL）
- 全项目检索确认无任何引用（ChatWindow.vue 已于第 35 节移除引用）

### 36.3 验证
- WSL/Windows 副本文件均已删除；src 下 0 处引用

---

## 37. AI 客服流式输出（SSE 逐字渲染）（2026-09-20）

### 37.1 背景
A 交付两个流式入口：`run_consumer_agent_stream`（consumer_agent/handler.py:115）、
`run_employee_agent_stream`（employee_agent/dispatcher.py:160），事件契约见 docs/stream-contract.md
（status/token/done/error；只流式「最终生成」，意图/RAG/工具/置信度同步）。
C 负责：两个 stream 路由（SSE 包装）+ 双端前端逐字渲染 + 保留原同步 /chat。

### 37.2 改动文件（已同步 WSL）
**后端**
- `src/api/routes/consumer.py`：
  - 新增 `POST /api/consumer/chat/stream`（SSE）：use_real_agent → run_consumer_agent_stream
    事件流转；done 且 need_human → `_enter_human` 接入转人工 + done.state 补 `transferred=true`
    （C 扩展字段，前端据此启动轮询——Agent 话术不固定，不能只靠话术匹配）
  - 转人工短路 / use_real_agent=false / 异常 → 降级同步结果（单 token 全量 + done，前端无需分支）
  - 重加 `POST /api/consumer/human-end`（第 33 节改动被 A 合入覆盖，本次恢复）
- `src/api/routes/employee.py`：新增 `POST /api/employee/chat/stream`（SSE）：
  use_real_agent → run_employee_agent_stream；done 时补 chat_id（agent 不落库，路由层 _log_chat）、
  tools_called 转 List[str]（与同步版契约一致）；降级同步结果
- `src/api/demo_engine.py`：重加 `consumer_end_human_session`（第 33 节被覆盖，恢复）

**消费者前端**
- `src/api/chat.js`：新增 `chatStream()`（fetch + ReadableStream 逐条解析 `data:` 帧）
- `components/ChatWindow.vue`：send() 改走 chatStream——token 逐字拼接到 AI 气泡、
  首 token 后隐藏"输出中…"、done 处理转人工（transferred）/低置信兜底、error 提示

**员工前端**
- `src/api/chat.js`：新增 `chatStream()`（同消费者端，URL /employee/chat/stream）
- `views/chat/Chat.vue`：send() 改走 chatStream——token 逐字填充 pending 气泡 answer，
  done 补 confidence/reference_list/tools_called/chat_id 并刷新历史，error 兜底

### 37.3 验证（WSL 实测）
| 项目 | 结果 |
|---|---|
| consumer /chat/stream SSE 事件序列 | ✅ status→token→done（conf/need_human/tools_called 完整） |
| employee /chat/stream SSE 事件序列 | ✅ status×3→token×60+（真逐字）→done（chat_id=101 落库） |
| 消费者端浏览器发"蓝牙耳机多少钱" | ✅ 流式 token 拼接显示完整回答 |
| 员工端浏览器发"售后纠纷怎么处理" | ✅ Agent 逐字渲染 + 引用来源（6 条：文档/工单）+ 低置信 0.59 |
| 消费者发"我要投诉"（流式转人工） | ✅ TransferTip 绿色提示 + "结束对话"按钮（轮询启动） |
| 后端 human-sessions | ✅ 新会话出现在员工端列表（cons_001 · 待接入） |
| 同步 /chat 端点 | ✅ 保留未动（同步/流式最终 state 一致） |

### 37.4 说明
- 前端 chatStream 用原生 fetch（POST 需 body，EventSource 只支持 GET）
- demo 降级路径的 transferred 判断按话术（"已为您接入人工客服"/"正在为您跟进"）——
  避免 demo「投诉」分支（不创建会话）误标转人工
- 联调中发现员工端浏览器 token 过期（1002），重新登录即可，非本轮代码问题

---

## 38. AI 客服查商城真实订单（ShopOrder 短路）（2026-09-20）

### 38.1 问题
用户在商城下单（订单号 O2026...），右侧订单详情真实存在，但 AI 客服回答
「亲，没有查到这笔订单，请核对订单号后再试～」。

### 38.2 根因（实测）
消费者问订单号 → 走 Agent → Agent 调 B 的 MCP `order.get_logistics` →
B 工具查 B 的模拟订单数据（data/raw/orders/*.json）→ 商城真实订单在 C 侧
`ShopOrder` 表（src/db/models.py SQLite），**两个数据源不通** → 5002 订单不存在 →
Agent 回「没查到」。

### 38.3 改动（C 范围，已同步 WSL）
- `src/api/demo_engine.py`：
  - 新增 `shop_order_answer(consumer_id, order_no)`：consumer_id→user_id（dd.USERS
    映射）→ 查本人 ShopOrder/ShopOrderItem（B 建表 C 只读）→ 返回订单状态/金额/收货人话术
  - import 补 ShopOrder/ShopOrderItem/get_db
- `src/api/routes/consumer.py`：
  - 新增 `_ORDER_NO_RE`（O+数字）与 `_shop_order_short()` 订单号短路
  - 同步 /chat 与 /chat/stream：**提问含订单号且 ShopOrder 命中本人订单时直接返回**
    （confidence 0.9，tools=["shop_order"]），不再走 Agent/B 模拟数据
  - 未命中仍走原 Agent/demo 流程，不影响其他场景

### 38.4 边界说明
- 只读 B 的 ShopOrder 表，未改 B 的 models/mcp_tools
- **根治需 B 配合**：把 MCP order.get_logistics 接 C 侧 ShopOrder 表（或统一订单数据源），
  这样 Agent 自身也能查到——C 这次是路由层短路兜底

---

## 39. order 工具直连 ShopOrder（根治）（2026-09-20）

### 39.1 改动（应"直接接"要求，改 B 的 order_tool）
`src/mcp_tools/order_tool.py`：
- `_run`：B 模拟订单数据（load_orders）未命中时，新增 `_load_shop_order` 查 C 侧
  ShopOrder/ShopOrderItem 表——B 模拟订单与商城真实订单统一从该工具返回
- `_load_shop_order` 归属规则与 B 一致：管理员全量；消费者按 consumer_id→user_id
  （dd.USERS）过滤本人；员工角色 PermissionDenied
- ShopOrder 分支跳过 _check_ownership（查询时已按 user_id 过滤，已归属）

### 39.2 验证（实测）
- 消费者 cons_001 问订单 O202609201208310342 → AI 答「已支付·待发货，¥259，女士法式碎花连衣裙」✅
- order_tool 直连：本人查到 / cons_002 跨查被 NotFoundError 拦截 / 员工被 PermissionDenied ✅
- 与第 38 节路由短路形成双保险：短路先命中，Agent 调 order.get_logistics 也能兜底

### 39.3 说明
- 这是 B 的 mcp_tools 文件（用户授权直接接）；只读 ShopOrder，未改表结构

---

## 40. 撤路由短路，纯 order_tool 直连（2026-09-20）

### 40.1 改动
- `src/api/routes/consumer.py`：**撤掉**第 38 节的订单号路由短路（_shop_order_short 及其两处调用）
- 保留第 39 节 `src/mcp_tools/order_tool.py` 的 ShopOrder 直连

### 40.2 验证（正规路径）
消费者问订单号 → Agent → 调 order.get_logistics（success=True，直连 ShopOrder）
→ Agent 自己组织话术逐字回答「已支付·待发货，平台配送，还没有物流单号…」✅
不再走路由短路，Agent 与工具调用链路完整。
