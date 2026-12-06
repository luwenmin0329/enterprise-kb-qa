"""用更完整的证据（引用片段）重跑 LLM 裁判，不重复调用被测 Agent。

用法：
    PYTHONPATH=. venv/bin/python scripts/eval/rejudge.py data/eval/results/details_<run_id>.jsonl
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_eval  # noqa: E402

META = Path("data/vector_store/faiss_index/metadata.json")


def build_snippet_map() -> dict[str, str]:
    ms = json.load(open(META, encoding="utf-8"))["metadatas"]
    parts: dict[str, list[str]] = {}
    for m in ms:
        content = str(m.get("content") or "").replace("\n", " ").strip()
        parts.setdefault(m["doc_id"], []).append(content)
    return {doc: " ".join(chunks)[:1500] for doc, chunks in parts.items()}


async def main(detail_path: str) -> None:
    records = [json.loads(x) for x in Path(detail_path).read_text(encoding="utf-8").splitlines() if x.strip()]
    cases = {json.loads(x)["id"]: json.loads(x)
             for x in run_eval.GOLDEN.read_text(encoding="utf-8").splitlines() if x.strip()}
    snips = build_snippet_map()
    sem = asyncio.Semaphore(3)

    async def judge(rec: dict) -> None:
        async with sem:
            docs = (rec.get("cited_docs") or rec.get("retrieved_docs") or [])[:3]
            rec["ref_snippets"] = [{"doc": d, "snip": snips.get(d, "")} for d in docs]
            rec["judge"] = await run_eval.judge_one(cases[rec["id"]], rec)

    await asyncio.gather(*[judge(r) for r in records])
    records.sort(key=lambda r: r["id"])
    out = Path(detail_path).with_name(Path(detail_path).stem + "_rejudged.jsonl")
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")

    run_id = Path(detail_path).stem.replace("details_", "") + "_rejudge"
    summary = run_eval.summarize(records, run_id, judge=True)
    base = Path(detail_path).parent
    (base / ("summary_%s.json" % run_id)).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    run_eval.write_report(summary, records, base / ("report_%s.md" % run_id))
    print(json.dumps({k: summary[k] for k in (
        "run_id", "total", "passed", "pass_rate", "judge_correctness_avg", "judge_grounded_avg", "judge_pass_rate")},
        ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
