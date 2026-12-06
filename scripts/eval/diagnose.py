"""评测后的定点诊断：检索排名与置信度分量拆解。"""
import json

from src.llm.confidence import evaluate
from src.rag.retriever import hybrid_retrieve

CASES = [
    ("客户情绪激动的时候应该怎么开口", "新人", "employee", "doc041"),
    ("客户情绪激动时怎么沟通", "新人", "employee", "doc041"),
    ("衣服买了三天，不喜欢了还能退吗", "消费者", "consumer", "doc010"),
    ("我上周买的手机降价了，能补差价吗", "消费者", "consumer", "doc012"),
]


def main():
    for query, role, endpoint, target in CASES:
        results, filtered = hybrid_retrieve(query, role, endpoint, top_k=10)
        rank = next((i + 1 for i, r in enumerate(results) if r.get("doc_id") == target), None)
        print("\n[%s] %s → 目标 %s 命中排名=%s（召回 %d 条，filtered=%s）" % (
            endpoint, query, target, rank, len(results), filtered))
        for i, r in enumerate(results[:6]):
            print("   %d. %-18s score=%.3f vec=%s" % (
                i + 1, r.get("doc_id"), float(r.get("score") or 0), r.get("vec_score")))
        if endpoint == "consumer":
            print("   置信度拆解:", json.dumps(evaluate(results[:5], top_k=5), ensure_ascii=False))


if __name__ == "__main__":
    main()
