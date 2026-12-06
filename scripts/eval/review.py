"""评测明细速览：一条用例一行，便于人工复核失败原因。"""
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
for r in sorted(rows, key=lambda x: x["id"]):
    m = r["metrics"]
    judge = r.get("judge") or {}
    print("%-6s %-5s %-10s conf=%.2f human=%-5s refs=%-2d cite=%s recall=%s fact=%s judge=%s/%s/%s" % (
        r["id"], r["passed"], r["intent"] or "-", r["confidence"], r["need_human"], r["n_refs"],
        m["cite_hit"], None if m["recall"] is None else round(m["recall"], 2),
        None if m["fact_coverage"] is None else round(m["fact_coverage"], 2),
        judge.get("correctness"), judge.get("grounded"), judge.get("verdict")))
    print("       cited=%s" % (",".join(r["cited_docs"]) or "-"))
    if judge.get("comment"):
        print("       judge: %s" % judge["comment"])
