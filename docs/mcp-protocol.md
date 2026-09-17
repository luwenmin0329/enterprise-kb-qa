# 知答 MCP 工具协议文档

> 维护人：成员 C（整理自 SDD 第 6 章 + SDD-SUPPLEMENT 4，供联调参考）
> 状态：草稿 —— 以 
>
> **B 的&#x20;**
>
> `src/mcp_tools/`
>
> **&#x20;交付为准**
>
> ，本文件在其后同步更新。

## 1. Demo 落地方式（SDD-SUPPLEMENT 4.1）

Demo 不启动 4 个独立 MCP Server 进程，而是：



* `src/mcp_tools/` 下用 Python 类实现工具；

* 标准接口：`tool_name` / `input_schema` / `invoke(**kwargs)`；

* 内部做**权限二次校验**（`user_role`）；

* Agent 通过统一入口调用。

> 后续拆真 MCP Server 时接口不变，只改传输层。

## 2. 工具清单与契约（SDD 6.1\~6.4）

### Confluence 文档工具（6.1）



| 工具                | 入参                          | 出参                                      |
| ----------------- | --------------------------- | --------------------------------------- |
| `search_document` | query, user\_role, endpoint | 片段列表（doc\_id, source, version, content） |
| `get_document`    | doc\_id, user\_role         | 文档全文                                    |
| `list_documents`  | user\_role, endpoint        | 文档列表                                    |

### 售后工单工具（6.2）



| 工具              | 入参                               | 出参                                 |
| --------------- | -------------------------------- | ---------------------------------- |
| `search_ticket` | query, dispute\_type, user\_role | 工单列表（ticket\_id, solution, result） |
| `get_ticket`    | ticket\_id, user\_role           | 工单详情                               |

### 商品 & 优惠券工具（6.3）



| 工具                 | 入参                      | 出参                  |
| ------------------ | ----------------------- | ------------------- |
| `get_product`      | product\_id, user\_role | 商品信息（类目 / 规格 / 库存）  |
| `get_coupon`       | coupon\_id, user\_role  | 券批次信息（类型 / 库存 / 状态） |
| `get_coupon_stats` | coupon\_id, user\_role  | 核销统计（领取量 / 核销率）     |

### 订单工具（6.4，消费者端）



| 工具                  | 入参                      | 出参   |
| ------------------- | ----------------------- | ---- |
| `get_order`         | order\_id, consumer\_id | 订单信息 |
| `get_logistics`     | order\_id, consumer\_id | 物流状态 |
| `get_refund_status` | order\_id, consumer\_id | 退款状态 |

## 3. 强制约束（SDD 2.3 / 8.3）



1. **只读**：全部工具无写业务数据能力；

2. **二次校验**：每个工具方法第一件事校验 `user_role`（资源映射见 SDD 3.5.2）；越权抛 1003 并记日志；

3. **超时 3 秒**：用 `asyncio.wait_for` 真正实现；

4. **单工具失败不影响其他**：并行调用用 `asyncio.gather(return_exceptions=True)`，失败仅记日志；

5. **消费者身份**：订单工具校验 `consumer_id`，只能查自己的订单。

## 4. 错误码（SDD 5.3）



| code | 含义         |
| ---- | ---------- |
| 3001 | MCP 工具调用失败 |
| 3002 | MCP 工具超时   |
| 1003 | 权限校验失败     |

## 5. 调用示例（契约示例，SDD-SUPPLEMENT 13.2）



```
\# B 交付的 search\_ticket 契约

result = ticket\_tool.invoke(

&#x20;   query="商品破损",

&#x20;   dispute\_type="破损",

&#x20;   user\_role="客服",

)  # → \[{"ticket\_id": "ticket\_1001", "solution": "全额赔付", "result": "已解决"}, ...]

\# C 侧（联调后）在 demo\_engine.employee\_chat 中调用
```

## 6. 当前实现状态（成员 C 视角）



* ✅ `src/api/demo_engine.py` 中按上述出参结构返回内存数据（工具名一致），保证前端 / 接口形态可先行联调；

* 🔜 B 交付 `src/mcp_tools/` 后：替换 demo\_engine 内的数据来源，权限二次校验改由 B 的工具负责。