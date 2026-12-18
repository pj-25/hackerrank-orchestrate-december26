"""Campaign allocation agent: writes one plan per scored request to <repo>/output.csv.

Usage:
    python3 code/main.py                       # scored run -> output.csv, traces, usage report
    python3 code/main.py --requests dataset/sample_marketing_requests.csv --out sample_run.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from agent.planner import Planner  # noqa: E402
from agent.store import EvidenceStore, read_requests  # noqa: E402

COLUMNS = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
           "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]


def run(dataset: Path, requests_path: Path, out_path: Path, trace_path: Path | None,
        usage_path: Path | None = None) -> list[dict]:
    store = EvidenceStore(dataset)
    planner = Planner(store)
    reqs = read_requests(requests_path)
    rows, traces = [], []
    t0 = time.time()
    for req in reqs:
        row, trace = planner.plan(req)
        rows.append(row)
        traces.append({"case_id": trace.case_id, "steps": trace.steps})
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS)
        for row in rows:
            w.writerow([json.dumps(row[c], ensure_ascii=False, separators=(",", ":")) if c.endswith("_json")
                        else row[c] for c in COLUMNS])
    if trace_path:
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        with open(trace_path, "w", encoding="utf-8") as f:
            for t in traces:
                f.write(json.dumps(t, ensure_ascii=False) + "\n")
    elapsed = time.time() - t0
    print(f"wrote {len(rows)} plans to {out_path} in {elapsed:.2f}s", file=sys.stderr)
    if usage_path:
        write_usage_report(usage_path, requests_path, out_path, len(rows), elapsed,
                           sum(len(t["steps"]) for t in traces))
    return rows


def write_usage_report(path: Path, requests_path: Path, out_path: Path, n: int, elapsed: float, tool_calls: int) -> None:
    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        "# Token usage and cost report",
        "",
        f"Generated automatically by `python3 code/main.py` for the run that wrote `{out_path.name}`.",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| Run finished (UTC) | {ts} |",
        f"| Requests file | `{requests_path.name}` |",
        f"| Requests in run | {n} |",
        f"| Output SHA-256 | `{digest}` |",
        f"| Wall-clock time | {elapsed:.2f} s |",
        f"| Deterministic tool calls (retrieval, checks, decisions) | {tool_calls} ({tool_calls / max(n, 1):.1f} per request) |",
        "",
        "## Model usage",
        "",
        "| Provider | Model | Calls | Input tokens | Output tokens | Total tokens | Est. cost (USD) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        "| none | none (deterministic agent) | 0 | 0 | 0 | 0 | 0.00 |",
        "| **Total** | | **0** | **0** | **0** | **0** | **0.00** |",
        "",
        f"- Average tokens per request: 0 (0 tokens / {n} requests)",
        f"- Estimated cost per request: $0.00 ($0.00 / {n} requests)",
        "",
        "## Notes",
        "",
        "- The scored run makes no LLM or other paid API calls. Retrieval, metric reconstruction, constraint checks,",
        "  allocation, comparison analysis and rationale text are deterministic Python over the supplied files, so the",
        "  run is reproducible byte for byte and costs nothing to rerun.",
        "- The solution was built with a coding agent (Claude Code, model claude-opus-5-5). That development usage is",
        "  recorded in the chat transcript and agent traces, not here, because it did not run as part of the scored pipeline.",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    root = HERE.parent
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(root / "dataset"))
    ap.add_argument("--requests", default=None)
    ap.add_argument("--out", default=str(root / "output.csv"))
    ap.add_argument("--traces", default=str(HERE / "traces" / "agent_traces.jsonl"))
    ap.add_argument("--usage-report", default=None,
                    help="defaults to code/evaluation/usage_report.md for the scored run only")
    a = ap.parse_args()
    dataset = Path(a.dataset)
    requests_path = Path(a.requests) if a.requests else dataset / "marketing_requests.csv"
    usage = Path(a.usage_report) if a.usage_report else (HERE / "evaluation" / "usage_report.md" if not a.requests else None)
    run(dataset, requests_path, Path(a.out), Path(a.traces) if a.traces else None, usage)


if __name__ == "__main__":
    main()
