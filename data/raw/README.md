# data/raw — 模拟数据格式契约（B 负责，M2-3~M2-6）

> 本目录所有文件由 `scripts/generate_mock_data.py` 生成（seed=42，锚点 2026-09-15，可复现）。
> **请勿手工编辑生成产物**；confluence 四个子目录每次生成前会被清空重建。
> 下游使用方：A 的 RAG 预处理（M2-13）、B 的 MCP 工具（M2-8~M2-11）、C 的演示数据核对（M5-7）。

## 目录结构

```
data/raw/
├── confluence/                 # 模拟 Confluence 文档 50 篇（M2-4）
│   ├── platform_rules/         # 13 篇：平台规则/商品资料库/运营复盘/消费者公开规则
│   ├── after_sales_sop/        # 13 篇：售后SOP/消费者版政策
│   ├── coupon_rules/           # 12 篇：券使用规则 7 + 券模板配置 5
│   └── training_manual/        # 12 篇：培训手册 10 + 核销统计 2
├── tickets/tickets.json        # 模拟工单 200 条（M2-5）：公开 150 + 敏感 50
├── products/products.json      # 商品 20 个（M2-6）
├── products/coupons.json       # 券批次 10 个（M2-6）
└── orders/orders.json          # 订单 50 个（M2-6）
```

## 1. confluence 文档（.md，YAML front matter + 正文）

```yaml
---
doc_id: doc001                  # 主键，与 knowledge_meta.doc_id 一致
title: 退换货SOP-退货流程
source: confluence://after_sales_sop   # 目录即 source
resource: after_sales_sop       # 资源标识（constants.RESOURCE_*），决定权限
version: v3.2
allowed_roles: [客服, 新人, 管理员]    # 严格取自 rbac.RESOURCE_ROLE_MAP，勿改
endpoint: employee              # consumer / employee
is_active: true
created_at: "2026-02-10"
updated_at: "2026-08-05"
---
（正文 markdown）
```

- **权限单一事实来源**：`allowed_roles = rbac.RESOURCE_ROLE_MAP[resource]`，
  50 篇覆盖全部 11 个资源标识；A 的分块（M2-13）须把 `allowed_roles/doc_id/source/version`
  写进每个 chunk 元数据，供召回阶段前置过滤（SDD 3.4.4）。
- 50 篇元数据同步双写 `knowledge_meta` 表（doc_id 主键，脚本保证一致）。
- 越权演示场景：doc023/024（运营复盘，仅管理员）、doc033~doc036/doc038（券配置，运营+管理员）、
  doc039~doc048（培训手册，新人+管理员）、doc049/050（核销统计，运营+管理员）、
  doc010~doc013/doc025/doc026（消费者公开，消费者+管理员）。

## 2. tickets.json（数组，200 条）

```json
{
  "ticket_id": "T20260001",
  "dispute_type": "商品破损",          // 8 类公开 + 5 类敏感，见下
  "description": "订单O20260002（北欧陶瓷马克杯）签收时发现外包装破损…",
  "solution": "举证有效，判定中度破损，按《商品破损赔付SOP》条款BP-02赔付…",
  "result": "已补偿",                  // 已解决/已退款/已补偿/转专员/已驳回/处理中
  "allowed_roles": ["客服", "管理员"],
  "is_sensitive": false,
  "created_at": "2026-05-19 08:00"
}
```

- 公开 150 条（T20260001~T20260150）：`ticket_public`，allowed_roles=[客服, 管理员]；
  敏感 50 条（T20260151~T20260200）：`ticket_sensitive`，仅 [管理员]。
- dispute_type 公开 8 类：商品破损/物流延误/退换货纠纷/价保纠纷/发错货/优惠券使用/质量问题/服务投诉；
  敏感 5 类：大额赔付纠纷/疑似恶意报损/食品安全问题/商家责任认定/舆情风险投诉。
- solution 一律引用文档条款编号（BP-xx/WG-xx/PJ-xx/SOP 章节），与 confluence 文档互相印证。
- 双写 `work_order_meta` 表（同一份列表写入，天然一致）；MCP 工单工具（M2-9）读本 JSON，
  按 `user_role` × allowed_roles 二次校验（客服查敏感工单 → 1003 + 越权日志）。

## 3. products.json（数组，20 个，SDD 4.3.1 + name/price 扩展）

```json
{
  "product_id": "P0001",
  "name": "女士法式碎花连衣裙",
  "category": "服饰鞋包",             // 5 类：服饰鞋包/3C数码/家居生活/食品生鲜/美妆个护
  "spec": "S/M/L/XL 四码",
  "price": 259.0,
  "stock": 320,
  "image_url": "images/P0001.jpg",    // 商品主图（AI 生成），相对 products/ 目录
  "params": { "size_chart": {"M": {"身高cm": "160-165", "体重kg": "48-54"}}, "…": "…" }
}
```

- `params` 内嵌：**size_chart**（服装类，尺码咨询演示）、**fragile: true**（陶瓷/玻璃，破损演示）、
  **cold_chain/shelf_life_days**（生鲜）、**warranty**（3C）。
- 商品查询对全部角色开放（含消费者——演示案例 1「尺码咨询」在消费者端），
  MCP 商品工具（M2-10）不做角色过滤，只做参数校验；商品**资料库文档**（doc021/022）才受
  product_data 权限限制。

## 4. coupons.json（数组，10 个，SDD 4.3.2 + 规则扩展）

```json
{
  "coupon_id": "CP2026001",
  "coupon_name": "618满199减30",
  "template_id": "TPL-FULL-001",
  "type": "满减",                     // 满减/折扣/免运费
  "threshold": 199.0,                 // 门槛，0=无门槛
  "discount": 30.0,                   // 满减/免运费=抵扣金额；折扣=折扣率(0.9)
  "max_discount": null,               // 折扣券最高优惠上限
  "stock": 50000, "claimed": 48210, "used": 31336,
  "status": "已过期",                 // 生效中/已过期
  "valid_from": "2026-06-01", "valid_to": "2026-06-20",
  "stackable": true,                  // false = 券面标注「不可叠加」（CP2026006）
  "scope": "全场通用（秒杀/拼团除外）",
  "redemption_rate": 0.6499           // used/claimed，get_coupon_stats 用
}
```

- 数据与文档口径一致：doc034（618 配置记录）、doc049（8月核销月报）、doc050（618 专项分析）。
- **CP2026006「不可叠加大家电专属券」** 支撑演示案例 5「优惠券叠加不生效」。
- 权限口径（M2-10 实现）：`get_coupon` 按 `coupon_rules` 校验（客服/运营/新人/管理员）；
  `get_coupon_stats` 按 `redemption_stats` 校验（仅运营/管理员）。消费者端不开放券工具
  （演示案例 3 走 RAG + 低置信度转人工）。

## 5. orders.json（数组，50 个，SDD 4.3.3 + 轨迹/价保扩展）

```json
{
  "order_id": "O20260001",
  "consumer_id": "C0001",             // C+4位数字；登录账号 consumer01 → C0001
  "product_id": "P0005", "product_name": "蓝牙降噪耳机", "quantity": 1,
  "amount": 369.0,                    // 实付（已扣 coupon_used）
  "coupon_used": {"coupon_id": "CP2026001", "coupon_name": "618满199减30", "discount": 30.0},
  "logistics_status": "运输中",       // 待发货/运输中/已签收/物流异常
  "logistics_company": "中通快递", "tracking_no": "ZT202600019527",
  "logistics_trace": [{"time": "…", "status": "已揽收", "desc": "…"}],
  "refund_status": "无退款",          // 无退款/退款申请中/退款审核中/已退款/已驳回
  "created_at": "2026-09-12 09:00",
  "price_protection": {"eligible": true, "paid_price": 399.0, "current_price": 349.0}
}
```

- **C0001~C0010 每人 5 单**；C0001（consumer01）的 5 单为演示锚点单：
  O20260001 耳机运输中+已降价（物流查询/价保演示）、O20260002 陶瓷杯已签收（破损赔付演示）、
  O20260003 连衣裙退货申请中（退换货/尺码演示）、O20260004 车厘子冷链运输中（生鲜演示）、
  O20260005 保温杯待发货（未发货退款演示）。
- 订单工具（M2-11）权限：`consumer_id` 归属校验（`permissions.consumer_auth.verify_order_ownership`），
  只能查自己的订单；物流异常单的轨迹末节点为「物流停滞超48小时」（对齐 doc008 异常定义）。

## 复现与验证

```bash
python scripts/generate_mock_data.py          # 全量生成 + 写库（幂等，可重复执行）
python scripts/generate_mock_data.py --no-db  # 只生成文件
sqlite3 data/zhida.db "select count(*) from knowledge_meta; select count(*) from work_order_meta;"
# 预期：50 / 200
```
