"""区分「冷启动降级」与「真实漏召」：先预热向量链路，再复查目标用例。"""
from src.rag.retriever import hybrid_retrieve

print("warmup:", len(hybrid_retrieve("退货", "消费者", "consumer", top_k=3)[0]))

for query, role, endpoint, target in [
    ("客户情绪激动的时候应该怎么开口", "新人", "employee", "doc041"),
    ("客户情绪激动的时候应该怎么开口", "客服", "employee", "doc041"),
    ("客户收到的商品破损了，应该怎么处理？", "客服", "employee", "doc004"),
]:
    results, filtered = hybrid_retrieve(query, role, endpoint, top_k=10)
    rank = next((i + 1 for i, r in enumerate(results) if r.get("doc_id") == target), None)
    print("\n%s | %s | rank=%s | n=%d" % (role, query, rank, len(results)))
    for i, r in enumerate(results[:6]):
        print("  %d. %-16s score=%.4f vec=%s" % (i + 1, r.get("doc_id"), float(r.get("score") or 0), r.get("vec_score")))
