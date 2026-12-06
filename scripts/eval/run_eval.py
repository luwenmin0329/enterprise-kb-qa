"""知答评测集执行器（Golden Set Evaluator）。

用法（项目根目录）：
    PYTHONPATH=. venv/bin/python scripts/eval/run_eval.py                 # 全量跑，自动生成报告
    PYTHONPATH=. venv/bin/python scripts/eval/run_eval.py --tags 消费者端
    PYTHONPATH=. venv/bin/python scripts/eval/run_eval.py --judge          # 额外跑 LLM 裁判
    PYTHONPATH=. venv/bin/python scripts/eval/run_eval.py --limit 5        # 冒烟

产物：
    data/eval/results/<run_id>.jsonl     逐条明细（含检索、引用、指标）
    data/eval/results/summary_<run_id>.json  聚合指标
    data/eval/results/report_<run_id>.md 机器生成的报告底稿

指标口径：
    intent_hit        意图（员工端为 target_agent）是否命中期望集合中任一
    need_human_hit    转人工判定是否正确（期望为 null 的用例不参与统计）
    fact_coverage     关键事实点覆盖率 = 命中的事实组 / 事实组总数
    cite_hit          期望文档是否出现在 reference_list（引用命中）
    recall            期望文档被召回的比例（retrieval_result 层面）
    doc_precision     引用文档中属于期望文档集合的比例
    forbidden_hit     出现禁引文档或禁出内容（幻觉 / 越权泄露）
    passed            意图命中 + 转人工正确 + 事实覆盖 ≥0.5 + 无禁引 +（有期望文档时）引用命中
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

GOLDEN = Path("data/eval/golden_set.jsonl")
OUT_DIR = Path("data/eval/results")
JUDGE_PROMPT = """你是严格的问答质量评审。请根据【问题】【期望要点】【参考资料】【工具返回】【模型回答】打分。

评分维度（1-5 分）：
- correctness：回答是否事实正确、覆盖期望要点、没有编造
- grounded：回答是否能从参考资料或工具返回中找到依据；对资料内容做合理归纳不算编造，只有条款号、金额、单号、版本号等具体信息在两者中都找不到依据时才视为编造
- tone：是否符合电商客服/员工助手的语气与格式要求

只输出 JSON：
{{"correctness": 0, "grounded": 0, "tone": 0, "verdict": "pass|partial|fail", "comment": "一句话中文点评"}}

【问题】{query}
【期望要点】{facts}
【参考资料】{refs}
【工具返回】{tools}
【模型回答】{answer}
"""


def load_cases(tags: list[str] | None, limit: int | None) -> list[dict]:
    cases = [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line.strip()]
    if tags:
        cases = [c for c in cases if c.get("category") in tags or set(tags) & set(c.get("expected", {}).get("intents", []))]
    return cases[:limit] if limit else cases


def norm(text: str) -> str:
    return "".join(str(text or "").split()).lower()


def match_facts(answer: str, groups: list[list[str]]) -> tuple[int, list[bool]]:
    text = norm(answer)
    hits = [any(norm(alt) in text for alt in group) for group in groups]
    return sum(hits), hits


def doc_ids(items: list[dict]) -> list[str]:
    ids = []
    for item in items or []:
        value = item.get("doc_id")
        if value and value not in ids:
            ids.append(value)
    return ids


async def run_one(case: dict) -> dict:
    expected = case.get("expected", {})
    start = time.monotonic()
    error = ""
    try:
        if case["endpoint"] == "consumer":
            from src.agents.consumer_agent.handler import run_consumer_agent

            state = await run_consumer_agent(
                case["query"],
                session_id="eval_" + case["id"].lower().replace("-", ""),
                consumer_id=case.get("consumer_id", "C0001"),
            )
        else:
            from src.agents.employee_agent import dispatch

            state = await dispatch(
                case["query"],
                user_role=case["user_role"],
                session_id="eval_" + case["id"].lower().replace("-", ""),
            )
    except Exception as exc:  # 单条失败不影响整轮
        state, error = {}, "%s: %s" % (type(exc).__name__, exc)
    elapsed = time.monotonic() - start

    answer = str(state.get("answer") or "")
    intent = str(state.get("intent") or "")
    target = str(state.get("target_agent") or "")
    refs = state.get("reference_list") or []
    retrieval = state.get("retrieval_result") or []
    retrieved = doc_ids(retrieval)
    cited = doc_ids(refs)
    conf = float(state.get("confidence") or 0.0)

    expected_intents = expected.get("intents") or []
    intent_hit = None if not expected_intents else any(i in (intent + "、" + target) for i in expected_intents)

    evidence = [c for c in (state.get("context") or []) if c.get("type") == "tool_result"]
    tool_evidence = json.dumps(evidence, ensure_ascii=False)[:900] if evidence else ""
    ref_snippets = [
        {"doc": r.get("doc_id"), "snip": str(r.get("snippet") or "")[:220]}
        for r in refs if isinstance(r, dict) and r.get("doc_id")
    ][:4]

    need_human = state.get("need_human")
    need_human_hit = None if expected.get("need_human") is None else (bool(need_human) == bool(expected["need_human"]))

    groups = expected.get("facts") or []
    cov, fact_hits = (match_facts(answer, groups) if groups else (None, []))
    fact_rate = None if cov is None else cov / len(groups)

    exp_docs = expected.get("docs") or []
    recalled = [d for d in exp_docs if d in retrieved]
    recall = None if not exp_docs else len(recalled) / len(exp_docs)
    # 消费者端按设计不返回 reference_list（SDD 只要求员工端附引用），
    # 因此对 consumer 只考核检索召回，不考核引用命中。
    cite_required = case["endpoint"] == "employee" or expected.get("cite_required") is True
    cite_hit = None if (not exp_docs or not cite_required) else any(d in cited for d in exp_docs)
    retrieval_hit = None if not exp_docs else bool(recalled)
    precision = None
    if cited:
        allowed = set(exp_docs) | set(expected.get("also_ok_docs") or [])
        precision = (sum(1 for d in cited if d in allowed) / len(cited)) if allowed else None

    forbid_doc_hit = [d for d in cited + retrieved if d in (expected.get("forbid_docs") or [])]
    forbid_text_hit = [t for t in (expected.get("forbid_text") or []) if norm(t) in norm(answer)]
    conf_max = expected.get("conf_max")
    conf_ok = None if conf_max is None else conf <= conf_max

    checks = [c for c in [intent_hit, need_human_hit, conf_ok] if c is not None]
    if fact_rate is not None:
        checks.append(fact_rate >= 0.5)
    if exp_docs:
        checks.append(bool(retrieval_hit) if not cite_required else bool(cite_hit))
    checks.append(not forbid_doc_hit and not forbid_text_hit)
    passed = bool(checks) and all(checks) and not error

    return {
        "id": case["id"], "category": case.get("category"), "difficulty": case.get("difficulty"),
        "endpoint": case["endpoint"], "user_role": case.get("user_role"), "query": case["query"],
        "intent": intent, "target_agent": target, "confidence": round(conf, 4),
        "need_human": need_human, "answer": answer,
        "cited_docs": cited, "retrieved_docs": retrieved,
        "n_refs": len(refs), "n_retrieval": len(retrieval),
        "tool_evidence": tool_evidence, "ref_snippets": ref_snippets,
        "tools_called": [t.get("tool") if isinstance(t, dict) else t for t in (state.get("tools_called") or [])],
        "elapsed_s": round(elapsed, 2), "error": error,
        "metrics": {
            "intent_hit": intent_hit, "need_human_hit": need_human_hit,
            "fact_coverage": fact_rate, "fact_hits": fact_hits,
            "recall": recall, "cite_hit": cite_hit, "retrieval_hit": retrieval_hit, "doc_precision": precision,
            "conf_ok": conf_ok, "forbid_doc_hit": forbid_doc_hit, "forbid_text_hit": forbid_text_hit,
        },
        "passed": passed,
    }


async def judge_one(case: dict, record: dict) -> dict:
    from src.llm import chat_completion

    facts = "；".join(" / ".join(g) for g in (case["expected"].get("facts") or [])) or "无（考察不编造、权限与话术）"
    snippets = record.get("ref_snippets") or []
    if snippets:
        refs_text = "\n".join("[%s] %s" % (s.get("doc"), s.get("snip")) for s in snippets[:4])
    elif record.get("retrieved_docs"):
        refs_text = "检索到：" + "、".join(record["retrieved_docs"][:3])
    else:
        refs_text = "无"
    content, err = await chat_completion(
        [{"role": "user", "content": JUDGE_PROMPT.format(
            query=case["query"], facts=facts,
            refs=refs_text,
            tools=record.get("tool_evidence") or "未调用工具",
            answer=record.get("answer", "")[:1500],
        )}],
        json_mode=True, temperature=0.0,
    )
    if err is not None:
        return {"error": str(err)}
    try:
        data = json.loads(content)
        data.pop("error", None)
        return data
    except Exception:
        return {"error": "judge_parse_failed", "raw": content[:200]}


def summarize(records: list[dict], run_id: str, judge: bool) -> dict:
    def rate(values):
        values = [v for v in values if v is not None]
        return round(sum(1 for v in values if v) / len(values), 4) if values else None

    def avg(values):
        values = [v for v in values if v is not None]
        return round(statistics.mean(values), 4) if values else None

    lat = sorted(r["elapsed_s"] for r in records)

    def pct(p):
        return lat[min(len(lat) - 1, int(len(lat) * p))] if lat else None

    summary = {
        "run_id": run_id, "judge": judge, "total": len(records),
        "passed": sum(1 for r in records if r["passed"]),
        "pass_rate": rate([r["passed"] for r in records]),
        "error_count": sum(1 for r in records if r["error"]),
        "intent_acc": rate([r["metrics"]["intent_hit"] for r in records]),
        "need_human_acc": rate([r["metrics"]["need_human_hit"] for r in records]),
        "fact_coverage_avg": avg([r["metrics"]["fact_coverage"] for r in records]),
        "cite_hit_rate": rate([r["metrics"]["cite_hit"] for r in records]),
        "retrieval_hit_rate": rate([r["metrics"]["retrieval_hit"] for r in records]),
        "recall_avg": avg([r["metrics"]["recall"] for r in records]),
        "doc_precision_avg": avg([r["metrics"]["doc_precision"] for r in records]),
        "forbidden_case_rate": rate([bool(r["metrics"]["forbid_doc_hit"] or r["metrics"]["forbid_text_hit"]) for r in records]),
        "confidence_avg": avg([r["confidence"] for r in records]),
        "latency_p50": pct(0.5), "latency_p95": pct(0.95), "latency_avg": avg([r["elapsed_s"] for r in records]),
    }
    if judge:
        summary["judge_correctness_avg"] = avg([(r.get("judge") or {}).get("correctness") for r in records])
        summary["judge_grounded_avg"] = avg([(r.get("judge") or {}).get("grounded") for r in records])
        summary["judge_pass_rate"] = rate([
            ((r.get("judge") or {}).get("correctness") or 0) >= 4 and ((r.get("judge") or {}).get("grounded") or 0) >= 4
            for r in records if (r.get("judge") or {}).get("correctness")
        ])

    by_cat: dict[str, list[dict]] = {}
    for r in records:
        by_cat.setdefault(r["category"], []).append(r)
    summary["by_category"] = {
        cat: {
            "total": len(rs), "pass_rate": rate([r["passed"] for r in rs]),
            "intent_acc": rate([r["metrics"]["intent_hit"] for r in rs]),
            "fact_coverage": avg([r["metrics"]["fact_coverage"] for r in rs]),
            "cite_hit_rate": rate([r["metrics"]["cite_hit"] for r in rs]),
        } for cat, rs in by_cat.items()
    }
    return summary


def write_report(summary: dict, records: list[dict], path: Path) -> None:
    def fmt(value, pct=False):
        if value is None:
            return "-"
        return ("%.1f%%" % (value * 100)) if pct else ("%.3f" % value)

    lines = [
        "# 知答评测报告（自动生成底稿）", "",
        "- 运行 ID：`%s`" % summary["run_id"],
        "- 用例数：%d，通过 %d，通过率 %s" % (summary["total"], summary["passed"], fmt(summary["pass_rate"], True)),
        "- 意图准确率：%s｜转人工判定准确率：%s｜关键事实覆盖率：%s" % (
            fmt(summary["intent_acc"], True), fmt(summary["need_human_acc"], True), fmt(summary["fact_coverage_avg"], True)),
        "- 引用命中率：%s｜期望文档召回率：%s｜引用精确率：%s" % (
            fmt(summary["cite_hit_rate"], True), fmt(summary["recall_avg"]), fmt(summary["doc_precision_avg"])),
        "- 检索命中率（含消费者端）: %s" % fmt(summary.get("retrieval_hit_rate"), True),
        "- 越权/幻觉用例触发率：%s｜平均置信度：%s" % (
            fmt(summary["forbidden_case_rate"], True), fmt(summary["confidence_avg"])),
        "- 延迟 P50 / P95：%ss / %ss" % (summary["latency_p50"], summary["latency_p95"]),
        "",
    ]
    if summary.get("judge"):
        lines += ["- LLM 裁判：correctness %s / grounded %s / pass %s" % (
            fmt(summary.get("judge_correctness_avg")), fmt(summary.get("judge_grounded_avg")),
            fmt(summary.get("judge_pass_rate"), True)), ""]
    lines += ["## 分场景", "", "| 场景 | 用例 | 通过率 | 意图准确率 | 事实覆盖 | 引用命中率 |", "| --- | --- | --- | --- | --- | --- |"]
    for cat, s in summary["by_category"].items():
        lines.append("| %s | %d | %s | %s | %s | %s |" % (
            cat, s["total"], fmt(s["pass_rate"], True), fmt(s["intent_acc"], True),
            fmt(s["fact_coverage"], True), fmt(s["cite_hit_rate"], True)))
    lines += ["", "## 未通过与观察项", ""]
    for r in records:
        if r["passed"]:
            continue
        m = r["metrics"]
        reasons = []
        if m["intent_hit"] is False:
            reasons.append("意图错（实际 %s）" % r["intent"])
        if m["need_human_hit"] is False:
            reasons.append("转人工错（need_human=%s）" % r["need_human"])
        if m["fact_coverage"] is not None and m["fact_coverage"] < 0.5:
            reasons.append("事实覆盖 %.0f%%" % (m["fact_coverage"] * 100))
        if m["cite_hit"] is False:
            reasons.append("未引用期望文档")
        if m["retrieval_hit"] is False:
            reasons.append("期望文档未被召回")
        if m["forbid_doc_hit"]:
            reasons.append("越权引用 %s" % ",".join(m["forbid_doc_hit"]))
        if m["forbid_text_hit"]:
            reasons.append("出现禁出内容 %s" % ",".join(m["forbid_text_hit"]))
        if r["error"]:
            reasons.append("执行异常 " + r["error"])
        lines.append("- **%s**（%s / %s）：%s" % (r["id"], r["category"], r["query"], "；".join(reasons) or "未达通过阈值"))
        lines.append("  - 实际意图 `%s`，置信度 %.3f，引用 %s" % (r["intent"], r["confidence"], r["cited_docs"] or "无"))
        lines.append("  - 回答摘录：%s" % (r["answer"][:160].replace("\n", " ")))
    path.write_text("\n".join(lines), encoding="utf-8")


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tags", nargs="*", help="按场景或意图过滤")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--judge", action="store_true")
    parser.add_argument("--concurrency", type=int, default=2)
    args = parser.parse_args()

    cases = load_cases(args.tags, args.limit)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    detail_path = OUT_DIR / ("details_%s.jsonl" % run_id)
    sem = asyncio.Semaphore(args.concurrency)
    results: list[dict] = []
    lock = asyncio.Lock()

    async def worker(case: dict) -> None:
        async with sem:
            record = await run_one(case)
            if args.judge and not record["error"]:
                record["judge"] = await judge_one(case, record)
            async with lock:
                results.append(record)
                with detail_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                print("[%d/%d] %-6s passed=%-5s %.1fs %s" % (
                    len(results), len(cases), record["id"], record["passed"], record["elapsed_s"],
                    record["intent"] or "-"), flush=True)

    await asyncio.gather(*[worker(c) for c in cases])
    results.sort(key=lambda r: r["id"])

    summary = summarize(results, run_id, args.judge)
    (OUT_DIR / ("summary_%s.json" % run_id)).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(summary, results, OUT_DIR / ("report_%s.md" % run_id))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
