"""评测冒烟脚本：确认检索、消费者 Agent、员工 Agent 三条链路可用。"""
import asyncio
import json
import time

from src.rag.retriever import hybrid_retrieve


def show_retrieval():
    t0 = time.time()
    r, f = hybrid_retrieve("我要退货怎么办", "消费者", "consumer", top_k=5)
    print("[retrieval] n=%d filtered=%s %.2fs" % (len(r), f, time.time() - t0))
    for x in r[:3]:
        print("  ", x.get("doc_id"), x.get("source"), str(x.get("content", ""))[:40].replace("\n", " "))


async def show_consumer():
    from src.agents.consumer_agent.handler import run_consumer_agent

    t0 = time.time()
    res = await run_consumer_agent("我买的耳机什么时候发货", session_id="eval_smoke", consumer_id="C1001")
    print("[consumer] %.1fs intent=%s conf=%s need_human=%s" % (
        time.time() - t0, res.get("intent"), res.get("confidence"), res.get("need_human")))
    print("  answer:", str(res.get("answer"))[:120])
    print("  refs:", json.dumps(res.get("reference_list"), ensure_ascii=False)[:200])


async def show_employee():
    from src.agents.employee_agent import dispatch

    t0 = time.time()
    res = await dispatch("客户收到的商品破损了，应该怎么处理？", user_role="客服", session_id="eval_smoke")
    print("[employee] %.1fs target=%s conf=%s" % (
        time.time() - t0, res.get("target_agent") or res.get("intent"), res.get("confidence")))
    print("  answer:", str(res.get("answer"))[:120])
    print("  refs:", json.dumps(res.get("reference_list"), ensure_ascii=False)[:200])


if __name__ == "__main__":
    show_retrieval()
    asyncio.run(show_consumer())
    asyncio.run(show_employee())
