import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

# Resolve paths relative to doctriage/eval/
EVAL_DIR = Path(__file__).resolve().parent
ROOT_DIR = EVAL_DIR.parent
BACKEND_DIR = ROOT_DIR / "backend"
DATASET_PATH = EVAL_DIR / "data" / "dataset.jsonl"
RESULTS_DIR = EVAL_DIR / "results"

# Allow importing app.* from backend/
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.pipeline import run_triage_text

def _sets_match_amounts(expected: list[float], predicted: list[float], tol: float = 0.01) -> bool:
    """Return True if every expected amount appears in predicted amounts within tolerance."""
    if not expected:
        return len(predicted) == 0
    return all(any(abs(e - p) <= tol for p in predicted) for e in expected)


def _sets_match_dates(expected: list[str], predicted: list[str]) -> bool:
    """Return True if every expected ISO date appears in predicted deadline dates."""
    if not expected:
        return len(predicted) == 0
    pred_set = {d for d in predicted if d}
    return all(e in pred_set for e in expected)


def run_evaluation(tag: str, limit: int | None = None, delay_sec: float = 0.5) -> None:
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {DATASET_PATH}. Run Phase 4 first.")

    lines = DATASET_PATH.read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    if limit is not None:
        records = records[:limit]

    total = len(records)
    print(f"Running evaluation '{tag}' on {total} letters...")

    type_correct = 0
    urgency_correct = 0
    deadline_correct = 0
    amount_correct = 0
    citation_rates: list[float] = []
    latencies_ms: list[float] = []
    failures: list[dict] = []
    per_letter: list[dict] = []

    for idx, rec in enumerate(records, start=1):
        letter_id = rec["id"]
        text = rec["text"]
        exp = rec["expected"]

        t0 = time.perf_counter()
        try:
            resp = run_triage_text(text)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            latencies_ms.append(elapsed_ms)

            pred = resp.result
            pred_type = pred.letter_type.value
            pred_urgency = pred.urgency.value
            pred_dates = [d.date for d in pred.deadlines if d.date]
            pred_amounts = [a.amount for a in pred.amounts_due]

            t_ok = pred_type == exp["letter_type"]
            u_ok = pred_urgency == exp["urgency"]
            d_ok = _sets_match_dates(exp["deadline_dates"], pred_dates)
            a_ok = _sets_match_amounts(exp["amounts"], pred_amounts)

            type_correct += int(t_ok)
            urgency_correct += int(u_ok)
            deadline_correct += int(d_ok)
            amount_correct += int(a_ok)
            citation_rates.append(resp.citation_pass_rate)

            entry = {
                "id": letter_id,
                "latency_ms": elapsed_ms,
                "type_ok": t_ok,
                "urgency_ok": u_ok,
                "deadline_ok": d_ok,
                "amount_ok": a_ok,
                "citation_pass_rate": resp.citation_pass_rate,
                "expected": exp,
                "predicted": {
                    "letter_type": pred_type,
                    "urgency": pred_urgency,
                    "deadline_dates": pred_dates,
                    "amounts": pred_amounts,
                },
            }
            per_letter.append(entry)

            if not (t_ok and u_ok and d_ok and a_ok and resp.citation_pass_rate == 1.0):
                failures.append(entry)

            print(
                f"  [{idx:02d}/{total}] {letter_id} | "
                f"type={'OK' if t_ok else 'FAIL'} urg={'OK' if u_ok else 'FAIL'} "
                f"date={'OK' if d_ok else 'FAIL'} amt={'OK' if a_ok else 'FAIL'} "
                f"cite={resp.citation_pass_rate:.2f} ({elapsed_ms:.0f}ms)"
            )
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            err_entry = {
                "id": letter_id,
                "error": str(exc),
                "latency_ms": elapsed_ms,
            }
            per_letter.append(err_entry)
            failures.append(err_entry)
            print(f"  [{idx:02d}/{total}] {letter_id} | ERROR: {exc}")

        if delay_sec > 0 and idx < total:
            time.sleep(delay_sec)

    succeeded = len(citation_rates)
    metrics = {
        "tag": tag,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "total_letters": total,
        "succeeded": succeeded,
        "errors": total - succeeded,
        "letter_type_accuracy": round(type_correct / succeeded, 4) if succeeded else 0.0,
        "urgency_accuracy": round(urgency_correct / succeeded, 4) if succeeded else 0.0,
        "deadline_recall": round(deadline_correct / succeeded, 4) if succeeded else 0.0,
        "amount_recall": round(amount_correct / succeeded, 4) if succeeded else 0.0,
        "avg_citation_pass_rate": round(sum(citation_rates) / succeeded, 4) if succeeded else 0.0,
        "avg_latency_ms": round(sum(latencies_ms) / len(latencies_ms), 1) if latencies_ms else 0.0,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = RESULTS_DIR / f"{tag}.json"
    json_path.write_text(
        json.dumps({"metrics": metrics, "failures": failures, "details": per_letter}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    md_path = RESULTS_DIR / f"{tag}.md"
    md_lines = [
        f"# DocTriage Evaluation Report — `{tag}`",
        "",
        f"- **Timestamp:** {metrics['timestamp']}",
        f"- **Dataset size:** {total} letters ({succeeded} succeeded, {metrics['errors']} errors)",
        "",
        "| Metric | Score |",
        "| :--- | :--- |",
        f"| Letter Type Accuracy | {metrics['letter_type_accuracy'] * 100:.1f}% |",
        f"| Urgency Accuracy | {metrics['urgency_accuracy'] * 100:.1f}% |",
        f"| Deadline Extraction Recall | {metrics['deadline_recall'] * 100:.1f}% |",
        f"| Amount Extraction Recall | {metrics['amount_recall'] * 100:.1f}% |",
        f"| Avg Citation Pass Rate | {metrics['avg_citation_pass_rate'] * 100:.1f}% |",
        f"| Avg Latency | {metrics['avg_latency_ms']:.0f} ms |",
        "",
        f"## Letters with Issues ({len(failures)})",
        "",
    ]
    for f in failures[:15]:
        if "error" in f:
            md_lines.append(f"- `{f['id']}`: **ERROR** — {f['error']}")
        else:
            issues = [k for k in ("type_ok", "urgency_ok", "deadline_ok", "amount_ok") if not f[k]]
            if f["citation_pass_rate"] < 1.0:
                issues.append(f"cite={f['citation_pass_rate']:.2f}")
            md_lines.append(f"- `{f['id']}`: {', '.join(issues)}")

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print("\n--- Summary ---")
    for k, v in metrics.items():
        print(f"  {k}: {v}")
    print(f"\nSaved JSON report to: {json_path}")
    print(f"Saved Markdown report to: {md_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate DocTriage backend against dataset.jsonl")
    parser.add_argument("--tag", default="baseline", help="Name for the saved report files")
    parser.add_argument("--limit", type=int, default=None, help="Run on only the first N letters (smoke test)")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds to pause between LLM calls")
    args = parser.parse_args()
    run_evaluation(tag=args.tag, limit=args.limit, delay_sec=args.delay)