"""M5-7 演示脚本：A 侧 7 个 Agent 问答案例（SDD 14.3 前 7 项，2026-09-17）

用法（项目根目录）：
    EMBEDDING_MODEL_PATH=/root/bge-model venv/bin/python scripts/demo_agent_cases.py

每个案例：构造输入 → 调真实 Agent（真实 LLM + 真实向量库 + 真实 MCP 数据）→
打印 answer / confidence / need_human / tools_called 摘要 / reference_list 摘要。

案例与 SDD 14.3 对应：
    1 消费者尺码咨询            商品工具调用
    2 消费者物流查询            订单工具 + 身份校验（含 C0002 越权拦截演示）
    3 消费者优惠券使用异常      RAG 检索 + 低置信度转人工（券码 query 稳定触发）
    4 员工商品破损赔付          文档 + 工单双源检索（引用版本号 + 工单编号）
    5 员工优惠券叠加不生效      文档 + 券工具（CP2026006 不可叠加券）
    6 员工平台活动报名规则      运营规则检索 + 版本号
    7 员工新人售后SOP学习       培训资料 + 权限隔离（含核销统计越权拦截演示）
"""
import asyncio
import sys
from pathlib import Path

# 项目根加入 sys.path：脚本放在 scripts/ 下，直接运行时 sys.path[0] 是 scripts/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agents.consumer_agent import run_consumer_agent
from src.agents.employee_agent import dispatch

_BAR = "=" * 72
_SUB = "-" * 72


def _ref_summary(refs: list[dict]) -> str:
    """reference_list 一行摘要（文档/工单两种卡片）。version 已带 v 前缀，不重复加。"""
    parts = []
    for r in refs:
        if "doc_id" in r:
            parts.append(f"文档[{r['source']} {r['version']}]")
        else:
            parts.append(f"工单[{r.get('ticket_id', '')}]")
    return "、".join(parts) if parts else "（空）"


def _tools_summary(tools_called: list[dict]) -> str:
    """tools_called 一行摘要。"""
    parts = []
    for t in tools_called:
        status = "成功" if t.get("success") else f"失败({t.get('error_code')})"
        parts.append(f"{t.get('tool')}:{status}")
    return "、".join(parts) if parts else "（未调用工具）"


def show(title: str, subtitle: str, result: dict) -> None:
    print(_BAR)
    print(f"| {title}")
    print(f"| {subtitle}")
    print(_SUB)
    print(f"| 意图        : {result.get('intent', '')}")
    print(f"| 回答        : {result['answer'][:220]}")
    print(f"| 置信度      : {result.get('confidence')}")
    print(f"| 转人工      : {result.get('need_human')}")
    print(f"| 工具调用    : {_tools_summary(result.get('tools_called', []))}")
    print(f"| 引用来源    : {_ref_summary(result.get('reference_list', []))}")
    print(_BAR)
    print()


async def case_1() -> None:
    """案例 1：消费者尺码咨询（商品工具）。"""
    r = await run_consumer_agent(
        "P0001 这条裙子 M 码适合什么身高体重？",
        session_id="demo-c1", consumer_id="C0001",
    )
    show("案例 1 | 消费者端·尺码咨询", "展示重点：商品工具调用（MCP 统一入口）", r)


async def case_2() -> None:
    """案例 2：消费者物流查询 + 身份校验（本人单成功、他人单越权拦截）。"""
    r_own = await run_consumer_agent(
        "我的订单 O20260001 什么时候送到？",
        session_id="demo-c2", consumer_id="C0001",
    )
    show("案例 2a | 消费者端·物流查询（本人订单）",
         "展示重点：订单工具 + consumer_id 归属校验", r_own)

    r_other = await run_consumer_agent(
        "我的订单 O20260001 什么时候送到？",
        session_id="demo-c2", consumer_id="C0002",  # C0002 查 C0001 的单 → 越权
    )
    show("案例 2b | 消费者端·物流查询（他人订单 → 越权拦截）",
         "展示重点：verify_order_ownership 归属校验，1003 拦截", r_other)


async def case_3() -> None:
    """案例 3：消费者优惠券使用异常（RAG + 低置信度转人工）。

    带具体券码（CP2026888，消费者语料无此内容）→ 检索弱 → 低置信度转人工。
    """
    r = await run_consumer_agent(
        "领的券 CP2026888 下单时用不上是什么原因",
        session_id="demo-c3", consumer_id="C0001",
    )
    show("案例 3 | 消费者端·优惠券使用异常",
         "展示重点：RAG 检索 + 低置信度转人工（消费者端不开放券工具）", r)


async def case_4() -> None:
    """案例 4：员工商品破损赔付（文档 + 工单双源）。"""
    r = await dispatch(
        "客户收到陶瓷杯破损，怎么赔付？",
        user_role="客服", session_id="demo-e4",
    )
    show("案例 4 | 员工端·商品破损赔付",
         "展示重点：文档 + 工单双源检索，引用版本号 + 工单编号", r)


async def case_5() -> None:
    """案例 5：员工优惠券叠加不生效（文档 + 券工具）。"""
    r = await dispatch(
        "CP2026006 这张券为什么不能和其他券叠加使用？",
        user_role="运营", session_id="demo-e5",
    )
    show("案例 5 | 员工端·优惠券叠加不生效",
         "展示重点：文档 + 券工具（get_coupon + get_coupon_stats）", r)


async def case_6() -> None:
    """案例 6：员工平台活动报名规则（运营规则 + 版本号）。"""
    r = await dispatch(
        "商家报名平台大促活动需要满足什么条件？",
        user_role="运营", session_id="demo-e6",
    )
    show("案例 6 | 员工端·平台活动报名规则",
         "展示重点：运营规则检索 + 文档版本号引用", r)


async def case_7() -> None:
    """案例 7：新人售后SOP学习 + 权限隔离（核销统计越权拦截）。"""
    r_learn = await dispatch(
        "我是新人，想学习售后SOP的商品破损赔付流程",
        user_role="新人", session_id="demo-e7",
    )
    show("案例 7a | 员工端·新人售后SOP学习",
         "展示重点：新人学习培训资料（新人可读售后SOP/培训手册）", r_learn)

    r_denied = await dispatch(
        "8 月的核销统计数据怎么看？",
        user_role="新人", session_id="demo-e7",
    )
    show("案例 7b | 员工端·新人查核销统计（权限隔离）",
         "展示重点：RAG 前置过滤拦截越权内容（核销统计仅运营/管理员）", r_denied)


async def main() -> None:
    print(_BAR)
    print("| 知答 Demo：A 侧 7 个 Agent 问答案例（SDD 14.3）")
    print(_BAR)
    print()
    await case_1()
    await case_2()
    await case_3()
    await case_4()
    await case_5()
    await case_6()
    await case_7()
    print("演示脚本执行完毕 ✅")


if __name__ == "__main__":
    asyncio.run(main())
