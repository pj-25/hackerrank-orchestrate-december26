"""Evaluator for the campaign agent's full run.

Re-derives every check from the raw dataset with its own SQL (it does not import the
agent's planner), then reviews each scored case on three axes:

* Evidence  - cited records exist, belong to the case's scopes/comparisons and were
              published by ``as_of``; the agent trace retrieved nothing post-cutoff.
* Reasoning - reported spend, outcomes, cost per outcome and secondary rates match an
              independent recomputation; pending values are null, never 0; analyzed
              comparisons match the recorded arms; proposed tests are well formed and
              their cost/fit arithmetic is consistent.
* Decision  - allocations use eligible client scopes and campaign ads, respect scope
              caps, ad limits and the budget, fund only pairs whose secondary metric is
              settled and within the limit, and include the best feasible option.

Writes evaluation/evaluation.md with one verdict per scored case.

Usage:
    python3 code/evaluation/main.py                    # scored run (output.csv + traces)
    python3 code/evaluation/main.py --samples          # also calibrate against worked samples
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parent            # the solution folder (code/ in the repo, or the root of an extracted code.zip)
ROOT = CODE.parent            # the repository root, where dataset/ and output.csv live
COLUMNS = ["case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
           "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale"]
TOL = 0.011


class Data:
    def __init__(self, d: Path):
        def q(db, sql):
            con = sqlite3.connect(f"file:{d / db}?mode=ro", uri=True)
            con.row_factory = sqlite3.Row
            rows = [dict(r) for r in con.execute(sql)]
            con.close()
            return rows
        self.scopes = {r["scope_id"]: r for r in q("case_scopes.sqlite", "select * from case_scopes")}
        self.ads = {r["ad_id"]: r for r in q("ads.sqlite", "select * from ads")}
        self.dlv = {r["delivery_id"]: r for r in q("delivery_report.sqlite", "select * from delivery_report")}
        self.out = {r["report_id"]: r for r in q("outcome_reports.sqlite", "select * from outcome_reports")}
        self.sec = {r["report_id"]: r for r in q("secondary_reports.sqlite", "select * from secondary_reports")}
        self.lim = {r["limit_id"]: r for r in q("ad_limits.sqlite", "select * from ad_limits")}
        self.ab = q("ab_tests.sqlite", "select * from ab_tests")
        self.seg = {r["segment_report_id"]: r for r in q("video_segment_metrics.sqlite", "select * from video_segment_metrics")}
        self.ab_ids = defaultdict(list)
        for r in self.ab:
            self.ab_ids[r["comparison_id"]].append(r)
        self.out_by_dlv = defaultdict(list)
        for r in self.out.values():
            self.out_by_dlv[r["delivery_id"]].append(r)
        self.sec_by_dlv = defaultdict(list)
        for r in self.sec.values():
            self.sec_by_dlv[r["delivery_id"]].append(r)
        self.dlv_by_scope = defaultdict(list)
        for r in self.dlv.values():
            self.dlv_by_scope[r["scope_id"]].append(r)
        self.lim_by_scope_ad = defaultdict(list)
        for r in self.lim.values():
            self.lim_by_scope_ad[(r["scope_id"], r["ad_id"])].append(r)

    def published_on(self, sid: str) -> str | None:
        """Publication date of a cited record, or None when it is not a dated record."""
        if sid in self.out:
            return self.out[sid]["reported_on"]
        if sid in self.sec:
            return self.sec[sid]["reported_on"]
        if sid in self.lim:
            return self.lim[sid]["reported_on"]
        if sid in self.seg:
            return self.seg[sid]["reported_on"]
        if sid in self.dlv:
            return self.dlv[sid]["delivery_date"]
        if sid in self.ab_ids:
            return min(r["reported_on"] for r in self.ab_ids[sid])
        return None

    def latest(self, rows, as_of):
        vis = [r for r in rows if r["reported_on"] <= as_of]
        return max(vis, key=lambda r: r["reported_on"]) if vis else None

    def pair_metrics(self, req, ad_id, scope_id):
        as_of, campaign = req["as_of"], req["campaign_id"]
        dels = [d for d in self.dlv_by_scope[scope_id] if d["ad_id"] == ad_id and d["delivery_date"] <= as_of
                and self.ads.get(ad_id, {}).get("campaign_id") == campaign]
        if not dels:
            return None
        spend = sum(d["spend_usd"] for d in dels)
        outs = [self.latest([r for r in self.out_by_dlv[d["delivery_id"]] if r["event"] == req["success_event"]], as_of) for d in dels]
        secs = [self.latest([r for r in self.sec_by_dlv[d["delivery_id"]] if r["metric"] == req["secondary_metric"]], as_of) for d in dels]
        if any(o is None for o in outs):
            ost, oc = "unavailable", None
        elif any(o["count"] is None for o in outs):
            ost, oc = "pending", None
        else:
            ost, oc = "confirmed", sum(o["count"] for o in outs)
        if any(x is None for x in secs):
            sst, rate = "unavailable", None
        elif any(x["numerator"] is None for x in secs):
            sst, rate = "pending", None
        else:
            den = sum(x["denominator"] for x in secs)
            sst = "confirmed" if den else "unavailable"
            rate = 100 * sum(x["numerator"] for x in secs) / den if den else None
        return {"spend": spend, "outcome_status": ost, "outcomes": oc, "sec_status": sst, "rate": rate}

    def ad_limit(self, req, scope_id, ad_id):
        rows = [r for r in self.lim_by_scope_ad[(scope_id, ad_id)] if r["reported_on"] <= req["as_of"]
                and r["effective_on"] <= (req["decision_deadline"] or req["as_of"])
                and "Not approved for the current" not in r["reason"]]
        return max(rows, key=lambda r: (r["reported_on"], r["effective_on"], r["limit_id"])) if rows else None


def meets(v, op, lim):
    if v is None:
        return None
    v = round(v, 6)
    return {"<=": v <= lim, "<": v < lim, ">=": v >= lim, ">": v > lim}[op]


def evaluate_case(D: Data, req: dict, row: dict, trace: dict | None) -> dict:
    cid, as_of = req["case_id"], req["as_of"]
    budget = float(req["budget_usd"])
    op, limit = req["secondary_operator"], float(req["secondary_limit_pct"])
    fails, warns, notes = [], [], []
    parsed = {}
    # ---------------------------------------------------------------- format
    for c in COLUMNS:
        if c.endswith("_json"):
            try:
                v = json.loads(row[c])
                if not isinstance(v, list) or any(not isinstance(x, dict) for x in v):
                    fails.append(f"format: {c} is not an array of objects")
                parsed[c] = v if isinstance(v, list) else []
            except Exception as e:  # noqa: BLE001
                fails.append(f"format: {c} does not parse ({e.__class__.__name__})")
                parsed[c] = []
    try:
        unalloc = float(row["unallocated_budget_usd"])
    except ValueError:
        fails.append("format: unallocated_budget_usd is not numeric")
        unalloc = float("nan")
    if not row.get("rationale", "").strip():
        fails.append("format: empty rationale")

    # -------------------------------------------------------------- evidence
    case_scopes = {s for s, r in D.scopes.items() if r["case_id"] == cid}
    future, unknown = [], []
    for ref in parsed["evidence_refs_json"]:
        sid = str(ref.get("source_id", ""))
        pub = D.published_on(sid)
        if pub is None:
            if not (sid.startswith(("case_", "campaign_briefs/", "scope_", "ad_")) or ":" in sid):
                unknown.append(sid)
            continue
        if pub > as_of:
            future.append(f"{sid}@{pub}")
    if future:
        fails.append(f"evidence: cites records published after the {as_of} cutoff: {', '.join(future[:5])}")
    if unknown:
        warns.append(f"evidence: unrecognised source ids {unknown[:5]}")
    for sid in [r.get("source_id") for r in parsed["evidence_refs_json"]]:
        if isinstance(sid, str) and sid.startswith("scope_") and sid not in case_scopes:
            fails.append(f"evidence: cites {sid}, which is not one of this case's scopes")
    if trace:
        leaked = []
        for st in trace["steps"]:
            for rid in st.get("returned", []):
                pub = D.published_on(rid)
                if pub and pub > as_of:
                    leaked.append(rid)
        if leaked:
            fails.append(f"evidence: trace retrieved post-cutoff records {leaked[:5]}")
        tools = Counter(st["tool"] for st in trace["steps"])
        notes.append("trace: " + ", ".join(f"{k}×{v}" for k, v in sorted(tools.items())))
    else:
        warns.append("evidence: no agent trace for this case")

    # -------------------------------------------------------------- decision
    allocs = parsed["allocations_json"]
    total = 0.0
    per_scope = defaultdict(float)
    for a in allocs:
        ad_id = a.get("ad_variant_id")
        sid = (a.get("scope") or {}).get("scope_id")
        amt = a.get("allocation_usd")
        if not isinstance(amt, (int, float)) or amt <= 0:
            fails.append(f"decision: non-positive or non-numeric allocation for {ad_id}@{sid}")
            continue
        total += amt
        per_scope[sid] += amt
        sc = D.scopes.get(sid)
        if not sc or sc["case_id"] != cid:
            fails.append(f"decision: {sid} is not a scope of {cid}")
            continue
        if sc["eligible"] != 1:
            fails.append(f"decision: {sid} is not eligible")
        ad = D.ads.get(ad_id)
        if not ad or ad["campaign_id"] != req["campaign_id"] or ad["ad_source"] != "campaign":
            fails.append(f"decision: {ad_id} is not a campaign ad for {req['campaign_id']}")
        lim = D.ad_limit(req, sid, ad_id)
        if lim and lim["max_spend_usd"] is not None and amt > lim["max_spend_usd"] + TOL:
            fails.append(f"decision: {ad_id}@{sid} ${amt} exceeds {lim['limit_id']} (${lim['max_spend_usd']})")
        if sc["max_spend_usd"] is None and not lim:
            fails.append(f"decision: {sid} has no recorded cap or ad limit to authorise spend")
        m = D.pair_metrics(req, ad_id, sid)
        if not m:
            fails.append(f"decision: {ad_id}@{sid} has no cutoff-visible delivery evidence")
        else:
            if m["outcome_status"] != "confirmed":
                fails.append(f"decision: {ad_id}@{sid} funded with {m['outcome_status']} qualifying outcomes")
            if m["sec_status"] != "confirmed":
                fails.append(f"decision: {ad_id}@{sid} funded with {m['sec_status']} {req['secondary_metric']}")
            elif not meets(m["rate"], op, limit):
                fails.append(f"decision: {ad_id}@{sid} funded although {req['secondary_metric']} {m['rate']:.2f}% fails {op} {limit}")
    for sid, amt in per_scope.items():
        cap = (D.scopes.get(sid) or {}).get("max_spend_usd")
        if cap is not None and amt > cap + TOL:
            fails.append(f"decision: {sid} receives ${amt:g}, above its ${cap:g} cap")
    if total > budget + TOL:
        fails.append(f"decision: allocations ${total:g} exceed the ${budget:g} budget")
    if abs(total + unalloc - budget) > TOL:
        fails.append(f"decision: allocations ${total:g} + unallocated ${unalloc:g} != budget ${budget:g}")

    # best feasible option check (cost_per_outcome / max outcomes only; blocks and text rules may override)
    feas = []
    for sid in case_scopes:
        sc = D.scopes[sid]
        if sc["eligible"] != 1:
            continue
        for ad_id in sorted({d["ad_id"] for d in D.dlv_by_scope[sid]}):
            lim = D.ad_limit(req, sid, ad_id)
            room = sc["max_spend_usd"] if sc["max_spend_usd"] is not None else (lim["max_spend_usd"] if lim else 0)
            if lim and lim["max_spend_usd"] is not None:
                room = min(room or 0, lim["max_spend_usd"])
            if not room:
                continue
            m = D.pair_metrics(req, ad_id, sid)
            if m and m["outcome_status"] == "confirmed" and m["outcomes"] and m["sec_status"] == "confirmed" and meets(m["rate"], op, limit):
                feas.append((m["spend"] / m["outcomes"], ad_id, sid))
    if feas and req["objective"] == "cost_per_outcome" and not allocs:
        warns.append(f"decision: nothing funded although {len(feas)} settled option(s) pass the limit (check request-specific rules)")
    if feas and allocs and req["objective"] == "cost_per_outcome":
        best = min(feas)
        if (best[1], best[2]) not in {(a["ad_variant_id"], a["scope"]["scope_id"]) for a in allocs}:
            warns.append(f"decision: lowest-cost passing option {best[1]}@{best[2]} (${best[0]:.2f}) is not funded")

    # ------------------------------------------------------------- reasoning
    mism = 0
    for e in parsed["decision_metrics_json"]:
        ad_id, sid = e.get("ad_variant_id"), (e.get("scope") or {}).get("scope_id")
        m = D.pair_metrics(req, ad_id, sid)
        if not m:
            warns.append(f"reasoning: metric row {ad_id}@{sid} has no matching evidence")
            continue
        p, s = e.get("primary", {}), e.get("secondary", {})
        if p.get("status") == "pending" and p.get("value") is not None:
            fails.append(f"reasoning: {ad_id}@{sid} pending primary has a value")
        if s.get("status") == "pending" and s.get("value") is not None:
            fails.append(f"reasoning: {ad_id}@{sid} pending secondary has a value")
        if s.get("status") != m["sec_status"]:
            mism += 1
            fails.append(f"reasoning: {ad_id}@{sid} secondary status {s.get('status')} but evidence is {m['sec_status']}")
        elif m["rate"] is not None and (s.get("value") is None or abs(s["value"] - round(m["rate"], 2)) > TOL):
            mism += 1
            fails.append(f"reasoning: {ad_id}@{sid} secondary {s.get('value')} vs recomputed {m['rate']:.2f}")
        if s.get("meets_limit") != meets(m["rate"], op, limit):
            fails.append(f"reasoning: {ad_id}@{sid} meets_limit {s.get('meets_limit')} is inconsistent")
        if req["objective"] == "cost_per_outcome" and m["outcomes"]:
            exp = round(m["spend"] / m["outcomes"], 2)
            if p.get("value") is None or abs(p["value"] - exp) > TOL:
                mism += 1
                fails.append(f"reasoning: {ad_id}@{sid} cost per outcome {p.get('value')} vs recomputed {exp}")
        if e.get("qualifying_outcomes") != m["outcomes"]:
            fails.append(f"reasoning: {ad_id}@{sid} outcomes {e.get('qualifying_outcomes')} vs recomputed {m['outcomes']}")
    reported_pairs = {(e.get("ad_variant_id"), (e.get("scope") or {}).get("scope_id")) for e in parsed["decision_metrics_json"]}
    for a in allocs:
        if (a.get("ad_variant_id"), (a.get("scope") or {}).get("scope_id")) not in reported_pairs:
            warns.append(f"reasoning: funded {a.get('ad_variant_id')}@{(a.get('scope') or {}).get('scope_id')} has no metric row")

    for c in parsed["comparisons_json"]:
        st = c.get("status")
        for k in ("arms", "varied", "held_fixed"):
            if not isinstance(c.get(k), list) or not all(isinstance(x, str) for x in c.get(k, [])):
                fails.append(f"reasoning: comparison {c.get('comparison_id')} field {k} is not a list of strings")
        if st == "analyzed":
            rows = D.ab_ids.get(c.get("comparison_id"), [])
            if not rows:
                fails.append(f"reasoning: analyzed comparison {c.get('comparison_id')} does not exist")
            else:
                if min(r["reported_on"] for r in rows) > as_of:
                    fails.append(f"reasoning: {c['comparison_id']} was reported after the cutoff")
                if sorted({r["arm_id"] for r in rows}) != sorted(c.get("arms", [])):
                    fails.append(f"reasoning: {c['comparison_id']} arms do not match the recorded arms")
                if not c.get("finding"):
                    fails.append(f"reasoning: {c['comparison_id']} has no finding")
        elif st == "proposed":
            if c.get("comparison_id") is not None:
                fails.append("reasoning: proposed test must use a null comparison_id")
            if not c.get("decision_rule"):
                fails.append("reasoning: proposed test lacks a decision rule")
            if "estimated_cost_usd" in c:
                if abs(float(c.get("available_for_test_usd", -1)) - unalloc) > TOL:
                    fails.append("reasoning: available_for_test_usd does not equal the post-rollout balance")
                if bool(c.get("fits_budget")) != (unalloc + TOL >= float(c["estimated_cost_usd"])):
                    fails.append("reasoning: fits_budget is inconsistent with the estimate")
        else:
            fails.append(f"reasoning: comparison status {st!r} is not analyzed/proposed")
    for cr in parsed["creative_recommendations_json"]:
        if not cr.get("element") or not cr.get("proposed_change"):
            warns.append("reasoning: creative recommendation lacks element or proposed_change")
        src = cr.get("source_id")
        if src and D.published_on(src) and D.published_on(src) > as_of:
            fails.append(f"reasoning: creative recommendation cites post-cutoff {src}")

    verdict = "FAIL" if fails else ("PASS_WITH_WARNINGS" if warns else "PASS")
    return {"case_id": cid, "verdict": verdict, "fails": fails, "warns": warns, "notes": notes,
            "allocated": round(total, 2), "unallocated": unalloc, "n_allocs": len(allocs),
            "n_metrics": len(parsed["decision_metrics_json"]), "n_refs": len(parsed["evidence_refs_json"]),
            "n_comparisons": len(parsed["comparisons_json"]), "n_creatives": len(parsed["creative_recommendations_json"])}


def read_csv(p: Path) -> list[dict]:
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def calibrate(D: Data, dataset: Path, sample_out: Path) -> list[str]:
    """Compare a run on the sample requests with the worked plans."""
    gold = {r["case_id"]: r for r in read_csv(dataset / "sample_output.csv")}
    mine = {r["case_id"]: r for r in read_csv(sample_out)}
    alloc_ok = metric_pairs = metric_ok = 0
    lines = []
    for cid, g in gold.items():
        m = mine.get(cid)
        if not m:
            lines.append(f"- {cid}: missing from sample run")
            continue
        def norm(x):
            return sorted((a["ad_variant_id"], a["scope"]["scope_id"], round(float(a["allocation_usd"]), 2)) for a in json.loads(x))
        same = norm(g["allocations_json"]) == norm(m["allocations_json"]) and abs(float(g["unallocated_budget_usd"]) - float(m["unallocated_budget_usd"])) < TOL
        alloc_ok += same
        if not same:
            lines.append(f"- {cid}: allocation differs (worked {norm(g['allocations_json'])}, ours {norm(m['allocations_json'])})")
        gm = {(e["ad_variant_id"], e["scope"]["scope_id"]): e for e in json.loads(g["decision_metrics_json"])}
        mm = {(e["ad_variant_id"], e["scope"]["scope_id"]): e for e in json.loads(m["decision_metrics_json"])}
        for k, ge in gm.items():
            if k in mm:
                metric_pairs += 1
                a, b = ge["secondary"].get("value"), mm[k]["secondary"].get("value")
                pa, pb = ge["primary"].get("value"), mm[k]["primary"].get("value")
                ok = (a is None) == (b is None) and (a is None or abs(a - b) <= 0.02) and \
                     ((pa is None) == (pb is None)) and (pa is None or abs(float(pa) - float(pb)) <= 0.02)
                metric_ok += ok
    head = [f"- Allocation and unallocated budget match the worked plan: **{alloc_ok}/{len(gold)}**",
            f"- Primary and secondary metric values match on shared (ad, scope) rows: **{metric_ok}/{metric_pairs}**"]
    return head + lines


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(ROOT / "dataset"))
    ap.add_argument("--output", default=str(ROOT / "output.csv"))
    ap.add_argument("--traces", default=str(CODE / "traces" / "agent_traces.jsonl"))
    ap.add_argument("--report", default=str(HERE / "evaluation.md"))
    ap.add_argument("--samples", action="store_true", help="also run the agent on the sample requests and calibrate")
    a = ap.parse_args()
    dataset = Path(a.dataset)
    D = Data(dataset)
    reqs = read_csv(dataset / "marketing_requests.csv")
    out_rows = read_csv(Path(a.output))
    traces = {}
    tp = Path(a.traces)
    if tp.exists():
        for line in tp.read_text(encoding="utf-8").splitlines():
            t = json.loads(line)
            traces[t["case_id"]] = t

    header_ok = list(out_rows[0].keys()) == COLUMNS if out_rows else False
    by_id = {}
    dupes = []
    for r in out_rows:
        if r["case_id"] in by_id:
            dupes.append(r["case_id"])
        by_id[r["case_id"]] = r
    req_ids = [r["case_id"] for r in reqs]
    missing = [c for c in req_ids if c not in by_id]
    extra = [c for c in by_id if c not in set(req_ids)]
    raw = Path(a.output).read_bytes()
    has_crlf = b"\r\n" in raw

    results = []
    for req in reqs:
        row = by_id.get(req["case_id"])
        if row is None:
            results.append({"case_id": req["case_id"], "verdict": "FAIL", "fails": ["coverage: no output row"], "warns": [], "notes": []})
            continue
        results.append(evaluate_case(D, req, row, traces.get(req["case_id"])))

    calib = []
    if a.samples:
        import subprocess, sys, tempfile  # noqa: E401
        with tempfile.TemporaryDirectory() as td:
            so = Path(td) / "sample_output_run.csv"
            subprocess.run([sys.executable, str(CODE / "main.py"), "--dataset", str(dataset),
                            "--requests", str(dataset / "sample_marketing_requests.csv"), "--out", str(so),
                            "--traces", str(Path(td) / "t.jsonl")], check=True)
            calib = calibrate(D, dataset, so)

    verdicts = Counter(r["verdict"] for r in results)
    fail_kinds = Counter(f.split(":")[0] for r in results for f in r["fails"])
    warn_kinds = Counter(w.split(" ")[1] if " " in w else w for r in results for w in r["warns"])
    lines = ["# Evaluation report", "",
             "Generated by `python3 code/evaluation/main.py --samples` on the scored run that produced `output.csv`.",
             "The evaluator re-derives every metric and constraint from the raw SQLite files with its own queries, independent of the agent's planner code.",
             "", "## Run-level checks", "",
             f"- Header matches the output contract: **{header_ok}**",
             f"- Rows: {len(out_rows)}; scored requests: {len(reqs)}; missing: {len(missing)}; duplicates: {len(dupes)}; extra: {len(extra)}",
             f"- UTF-8 decodes: **{_utf8(raw)}**; CRLF line endings present: **{has_crlf}**",
             f"- Agent traces available: {sum(1 for r in reqs if r['case_id'] in traces)}/{len(reqs)}",
             "", "## Verdict summary", "",
             "| Verdict | Cases |", "| --- | --- |"]
    for v in ("PASS", "PASS_WITH_WARNINGS", "FAIL"):
        lines.append(f"| {v} | {verdicts.get(v, 0)} |")
    lines += ["", f"Failure categories: {dict(fail_kinds) or 'none'}", f"Warning categories: {dict(warn_kinds) or 'none'}", ""]
    if calib:
        lines += ["## Calibration on the 37 worked samples", ""] + calib + [""]
    lines += ["## What each verdict checks", "",
              "- **Evidence**: cited records exist, belong to the case and were published on or before `as_of`; the trace retrieved nothing after the cutoff.",
              "- **Reasoning**: spend, qualifying outcomes, cost per outcome and secondary rates match an independent recomputation from the latest cutoff-visible snapshot; pending values are `null`; analyzed comparisons match the recorded arms and cutoff; proposed tests have a null ID, a decision rule and consistent cost/fit arithmetic.",
              "- **Decision**: funded scopes are the case's eligible scopes, ads are the client's campaign ads, scope caps, ad limits and the budget hold, `unallocated_budget_usd` reconciles, and every funded pair has settled outcomes and a settled secondary metric within the limit. A warning flags when the lowest-cost passing option is not funded.",
              "", "## Per-case verdicts", ""]
    for r in results:
        lines.append(f"### {r['case_id']} — {r['verdict']}")
        if "allocated" in r:
            lines.append(f"- Decision: {r['n_allocs']} allocation(s), ${r['allocated']:g} allocated, ${r['unallocated']:g} unallocated; "
                         f"{r['n_metrics']} metric rows, {r['n_comparisons']} comparison(s), {r['n_creatives']} creative rec(s), {r['n_refs']} evidence refs.")
        for n in r["notes"]:
            lines.append(f"- Steps: {n}")
        if not r["fails"] and not r["warns"]:
            lines.append("- Reason: evidence is cutoff-clean, recomputed metrics match, and the plan respects eligibility, caps, ad limits, budget and the secondary limit.")
        for f in r["fails"]:
            lines.append(f"- FAIL {f}")
        for w in r["warns"]:
            lines.append(f"- WARN {w}")
        lines.append("")
    Path(a.report).write_text("\n".join(lines), encoding="utf-8")
    print(f"verdicts: {dict(verdicts)}; fails: {dict(fail_kinds)}; warns: {dict(warn_kinds)}")
    if calib:
        print("\n".join(calib[:2]))


def _utf8(b: bytes) -> bool:
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


if __name__ == "__main__":
    main()
