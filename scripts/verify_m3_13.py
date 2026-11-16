"""M3-13 联调验证脚本（A+C 协作，2026-09-16）

验证 A 的 Agent 层与 call_tool 统一入口（B 实现）的接口对齐，5 个场景：
1. 正常调用：消费者查商品 P0001 → code=0，data 含商品信息
2. 越权：新人 get_ticket 敏感工单 T20260151 → code=1003 + unauthorized_log 新增一条
3. 参数错：get_product 缺 product_id → code=1001
4. 未知工具 → code=3001
5. 超时降级：注册 timeout=0.001 的慢工具 → code=3002，调用侧不抛异常

用法（项目根目录）：
    venv/bin/python scripts/verify_m3_13.py
依赖：data/zhida.db（SQLite，含 200 条工单）、data/raw/products/products.json
"""
import asyncio
import sqlite3
import sys
from pathlib import Path

# 项目根加入 sys.path：脚本放在 scripts/ 下，直接运行时 sys.path[0] 是 scripts/ 而非项目根
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.mcp_tools.base_tool import BaseTool
from src.mcp_tools.registry import call_tool, register_tool


def _unauthorized_count(user_role: str, tool_name: str) -> int:
    """SQLite unauthorized_log 计数（场景 2 的写入断言用）。"""
    conn = sqlite3.connect("data/zhida.db")
    n = conn.execute(
        "SELECT COUNT(*) FROM unauthorized_log WHERE user_role=? AND tool_name=?",
        (user_role, tool_name),
    ).fetchone()[0]
    conn.close()
    return n


async def scenario_1() -> bool:
    """正常调用：消费者查商品（B 侧返回公开字段）。"""
    result = await call_tool(
        "product", user_role="消费者", endpoint="consumer",
        action="get_product", product_id="P0001",
    )
    data = result.get("data") or {}
    print(f"[1] 正常调用 code={result['code']} data字段={list(data.keys())[:6]}")
    return result["code"] == 0 and isinstance(result["data"], dict) and bool(result["data"])


async def scenario_2() -> bool:
    """越权：新人查敏感工单 → 1003，且 unauthorized_log 新增一条。"""
    before = _unauthorized_count("新人", "ticket")
    result = await call_tool(
        "ticket", user_role="新人", endpoint="employee",
        action="get_ticket", ticket_id="T20260151",
    )
    after = _unauthorized_count("新人", "ticket")
    print(
        f"[2] 越权 code={result['code']} message={result['message'][:30]} "
        f"unauthorized_log {before} → {after}"
    )
    return result["code"] == 1003 and after == before + 1


async def scenario_3() -> bool:
    """参数错：get_product 缺 product_id → 1001。"""
    result = await call_tool(
        "product", user_role="消费者", endpoint="consumer", action="get_product",
    )
    print(f"[3] 参数错 code={result['code']} message={result['message'][:30]}")
    return result["code"] == 1001


async def scenario_4() -> bool:
    """未知工具 → 3001（不抛异常）。"""
    result = await call_tool("nonexistent_tool", user_role="消费者", endpoint="consumer")
    print(f"[4] 未知工具 code={result['code']} message={result['message'][:30]}")
    return result["code"] == 3001


class SlowTool(BaseTool):
    """验证脚本专用：极短超时的慢工具，用于触发 3002 超时降级。"""

    tool_name = "slow_tool"
    description = "验证脚本专用慢工具（触发超时）"
    input_schema = {"type": "object", "properties": {}, "required": []}
    timeout = 0.001  # 极端超时：1ms

    async def _run(self, **kwargs) -> dict:
        await asyncio.sleep(0.1)  # 远超 timeout=0.001
        return {"ok": True}


async def scenario_5() -> bool:
    """超时降级：慢工具 → 3002，调用侧不崩（call_tool 吞掉超时异常返回错误码）。"""
    register_tool(SlowTool())
    try:
        result = await call_tool("slow_tool", user_role="消费者", endpoint="consumer")
    except Exception as e:  # Agent 侧不崩是断言点：任何异常都是失败
        print(f"[5] 超时降级 调用侧异常（不期望）: {type(e).__name__}: {e}")
        return False
    print(f"[5] 超时降级 code={result['code']} message={result['message'][:30]}")
    return result["code"] == 3002


async def main() -> None:
    print("=== M3-13 联调验证（A 的 Agent 层 ↔ call_tool 统一入口）===")
    results = {
        "1 正常调用（消费者查商品 code=0）": await scenario_1(),
        "2 越权（1003 + unauthorized_log 落库）": await scenario_2(),
        "3 参数错（缺 product_id → 1001）": await scenario_3(),
        "4 未知工具（→ 3001）": await scenario_4(),
        "5 超时降级（→ 3002，调用侧不崩）": await scenario_5(),
    }
    print("=== 总结 ===")
    for name, ok in results.items():
        print(f"  {'✅ 通过' if ok else '❌ 失败'}  {name}")
    failed = [n for n, ok in results.items() if not ok]
    print("\n总结果: " + ("全部通过 ✅" if not failed else "存在失败 ❌"))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
