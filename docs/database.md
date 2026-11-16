# 知答 数据库设计文档

> 维护人：成员 C（整理自 SDD 第 4 章，供联调参考）
> 状态：草稿 —— 表结构以 **B 的 `src/db/models.py` + `scripts/init_db.py` 交付为准**，本文件在其后同步更新。

## 1. 技术选型（SDD-SUPPLEMENT 1.4）

- Demo：**SQLite**，文件 `data/zhida.db`，SQLAlchemy ORM；
- 生产：PostgreSQL（`DB_TYPE` 环境变量切换，代码不写死 SQL）。

## 2. 核心表结构（SDD 4.1）

### sys_user 用户表
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| user_id | BIGINT PK | 自增 |
| username | VARCHAR(50) | 账号 |
| password_hash | VARCHAR(255) | 密码哈希（bcrypt） |
| role_id | INT | 角色外键 |
| endpoint | VARCHAR(20) | consumer/employee |
| created_at | TIMESTAMP | 创建时间 |

### sys_role 角色表
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| role_id | INT PK | 角色ID（1消费者/2客服/3运营/4新人/5管理员） |
| role_name | VARCHAR(50) | 角色名 |
| allowed_resources | JSON | 可访问资源标识列表 |
| description | VARCHAR(255) | 说明 |

### knowledge_meta 知识库元数据表
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| doc_id | VARCHAR(50) PK | 文档ID |
| title / source / version | VARCHAR | 标题/来源/版本号 |
| allowed_roles | JSON | 权限标签 |
| endpoint | VARCHAR(20) | 所属端 |
| is_active | BOOLEAN | 是否有效 |
| created_at / updated_at | TIMESTAMP | 时间 |

### work_order_meta 工单元数据表
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| ticket_id | VARCHAR(50) PK | 工单ID |
| dispute_type / description / solution / result | VARCHAR/TEXT | 纠纷类型/描述/方案/结果 |
| allowed_roles | JSON | 权限标签 |
| created_at | TIMESTAMP | 时间 |

### chat_history 对话历史表
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| chat_id | BIGINT PK | 自增 |
| user_id / user_role / endpoint / session_id | - | 用户/角色/端/会话 |
| query / answer | TEXT | 问答内容 |
| confidence | FLOAT | 置信度 |
| reference_list / tools_called | JSON | 引用/工具 |
| created_at | TIMESTAMP | 时间 |

### user_feedback 用户反馈表
| 字段 | 类型 | 说明 |
| --- | --- | --- |
| feedback_id | BIGINT PK | 自增 |
| chat_id | BIGINT | 关联问答 |
| user_id / feedback_type / reason | - | 用户/类型(正确/错误/部分有误)/理由 |
| created_at | TIMESTAMP | 时间 |

## 3. 模拟业务数据表（SDD 4.3）

- `sim_product`：product_id / category / spec / stock / params(JSON)
- `sim_coupon_batch`：coupon_id / template_id / type / stock / claimed / used / status
- `sim_order`：order_id / consumer_id / product_id / amount / logistics_status / refund_status

## 4. 数据量预估（Demo / 生产）

| 表 | Demo | 生产 |
| --- | --- | --- |
| sys_user | 10 | 1000 |
| knowledge_meta | 50 | 1万 |
| work_order_meta | 200 | 100万 |
| chat_history | 1000 | 1000万 |
| user_feedback | 100 | 100万 |

## 5. 数据生命周期（SDD 4.4）

| 类型 | Demo 保留 | 生产保留 | 策略 |
| --- | --- | --- | --- |
| 问答日志 | 7天 | 180天 | 归档冷存储 |
| 反馈日志 | 30天 | 365天 | 归档 |
| 工具调用日志 | 7天 | 90天 | 清理 |
| 越权日志 | 30天 | 365天 | 不可删除只归档 |
| 对话历史 | 30天 | 180天 | 用户可删自己的 |
| 知识库文档 | 永久 | 永久 | 失效保留不可检索 |

## 6. 当前实现状态（成员 C 视角）

- ✅ `src/api/demo_data.py` 提供内存版数据（用户/RBAC矩阵/文档/工单/商品券/订单/日志），支撑 API 独立运行；
- 🔜 B 交付后：API 的 `demo_engine`/`demo_data` 切换为 `src/db` 读取，删除内存实现。
