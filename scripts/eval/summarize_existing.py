"""基于已有明细重新聚合指标与报告，不重新调用 Agent/裁判。

用法：PYTHONPATH=. venv/bin/python scripts/eval/summarize_existing.py data/eval/results/details_xxx_rejudged.jsonl
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_eval  # noqa: E402


def main(path: str) -> None:
    src = Path(path)
    records = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()]
    records.sort(key=lambda r: r["id"])
    run_id = src.stem.replace("details_", "")
    summary = run_eval.summarize(records, run_id, judge=any(r.get("judge") for r in records))
    base = src.parent
    (base / ("summary_%s.json" % run_id)).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    run_eval.write_report(summary, records, base / ("report_%s.md" % run_id))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
