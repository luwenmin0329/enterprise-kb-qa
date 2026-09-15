# src/permissions/ — 权限模块接口契约（给 B）

> 交付：M2-12（A）｜日期：2026-09-14
> 用途：B 的 MCP 工具基类（M2-7）与订单工具（M2-11）做**二次校验**时 import 本模块。
> 本契约一旦定稿即视为冻结，改动需先通知全组（公共接口冻结原则）。

---

## 1. 公共接口一览

| 符号 | 类型 | 说明 |
|---|---|---|
| `RoleEnum` | `str, Enum` | 5 类角色枚举，值与 `constants.py` 角色简称一致 |
| `RESOURCE_ROLE_MAP` | `dict[str, frozenset[str]]` | 资源标识 → 允许角色集合（只读语义，勿修改） |
| `check_access(user_role, resource_id)` | `-> bool` | 角色-资源访问校验（fail-closed） |
| `verify_consumer_id(consumer_id)` | `-> bool` | 消费者 ID 格式校验（fail-closed） |
| `verify_order_ownership(consumer_id, order_consumer_id)` | `-> bool` | 订单归属校验（fail-closed） |

导入方式（角色/资源常量不要重定义字面量，统一从 constants 取）：

```python
from src.permissions import check_access, verify_order_ownership
from src.config.constants import ROLE_ADMIN, RESOURCE_TICKET_SENSITIVE
```

---

## 2. check_access 语义（M2-7 工具基类用）

- 返回 `True` = 放行；`False` = 拒绝。
- **fail-closed**：非法角色、非法资源一律 `False`，宁可拒绝不可误放。
- `RoleEnum` 成员与字符串完全等价（`RoleEnum.ADMIN == "管理员"`），两种传法均可。

M2-7 基类接入示例（伪代码）：

```python
def run(self, user_role: str, resource_id: str, *args, **kwargs):
    if not check_access(user_role, resource_id):
        # 越权：先记越权日志，再拒绝；API 层统一返回 1003（CODE_PERMISSION_DENIED）
        raise PermissionError(f"user_role={user_role} 无权访问 {resource_id}")
    return self._run(*args, **kwargs)
```

---

## 3. 角色-资源映射表（SDD 3.5.2 + 已确认新增 consumer_public）

| 资源标识 | 说明 | 消费者 | 客服 | 运营 | 新人 | 管理员 |
|---|---|---|---|---|---|---|
| `after_sales_sop` | 售后SOP | ❌ | ✅ | ❌ | ✅ | ✅ |
| `platform_rules` | 平台规则 | ❌ | ❌ | ✅ | ✅ | ✅ |
| `coupon_rules` | 券使用规则 | ❌ | ✅ | ✅ | ✅ | ✅ |
| `coupon_config` | 券模板配置 | ❌ | ❌ | ✅ | ❌ | ✅ |
| `ticket_public` | 公开工单 | ❌ | ✅ | ❌ | ❌ | ✅ |
| `ticket_sensitive` | 敏感工单 | ❌ | ❌ | ❌ | ❌ | ✅ |
| `operation_review` | 运营复盘 | ❌ | ❌ | ❌ | ❌ | ✅ |
| `training_manual` | 培训手册 | ❌ | ❌ | ❌ | ✅ | ✅ |
| `product_data` | 商品资料 | ❌ | ❌ | ✅ | ❌ | ✅ |
| `redemption_stats` | 核销统计 | ❌ | ❌ | ✅ | ❌ | ✅ |
| `consumer_public` | 消费者公开规则 | ✅ | ❌ | ❌ | ❌ | ✅ |

要点：

- 消费者在资源映射里**只对 `consumer_public` 有权限**，其余资源一律 `False`。
- B 造模拟数据（M2-4）时必须给消费者端可读文档打 `consumer_public` 标签，否则消费者端检索会全被过滤（claude-read.md 问题 13）。

---

## 4. 消费者数据隔离（M2-11 订单工具用）

- 查询订单前：`verify_order_ownership(登录态consumer_id, 订单记录consumer_id)`，返回 `False` 即越权（1003）。
- 订单列表查询同样按登录态 `consumer_id` 过滤，禁止不带归属条件的全量查询。

---

## 5. 错误码

- 越权统一映射 `CODE_PERMISSION_DENIED = 1003`（`src/config/constants.py`，SDD 5.3），由 API 层返回。

---

## 6. 待对齐（B 确认后更新本文件）

- `consumer_id` 具体格式（当前仅校验非空字符串）——待 B 的 M2-3 模拟数据格式确定后收紧。
