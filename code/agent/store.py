"""Read-only evidence store with cutoff-aware retrieval tools.

Every tool call is recorded on a per-case ``Trace`` so the evaluator can audit
what evidence the agent looked at, from which scope, and whether it was visible
at the request's ``as_of`` cutoff.
"""
from __future__ import annotations

import csv
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any


def _rows(db: Path, sql: str) -> list[dict[str, Any]]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql)]
    finally:
        con.close()


class Trace:
    """Per-case record of tool calls and the record IDs each returned."""

    def __init__(self, case_id: str):
        self.case_id = case_id
        self.steps: list[dict[str, Any]] = []

    def log(self, tool: str, args: dict[str, Any], returned: list[str], note: str = "") -> None:
        step = {"tool": tool, "args": args, "returned": returned}
        if note:
            step["note"] = note
        self.steps.append(step)


class EvidenceStore:
    def __init__(self, dataset_dir: Path):
        d = Path(dataset_dir)
        self.dataset_dir = d
        self.briefs: dict[str, dict[str, str]] = {}
        for p in sorted((d / "campaign_briefs").glob("*.md")):
            text = p.read_text(encoding="utf-8")
            cid = None
            for line in text.splitlines():
                if "Campaign ID" in line and "`" in line:
                    cid = line.split("`")[1]
                    break
            if cid:
                self.briefs[cid] = {"path": f"campaign_briefs/{p.name}", "text": text,
                                    "title": text.splitlines()[0].lstrip("# ").strip()}

        self.ads = {r["ad_id"]: r for r in _rows(d / "ads.sqlite", "select * from ads")}
        self.scopes = {r["scope_id"]: r for r in _rows(d / "case_scopes.sqlite", "select * from case_scopes")}
        self.scopes_by_case: dict[str, list[dict]] = defaultdict(list)
        for s in self.scopes.values():
            if s["case_id"]:
                self.scopes_by_case[s["case_id"]].append(s)

        self.deliveries = {r["delivery_id"]: r for r in _rows(d / "delivery_report.sqlite", "select * from delivery_report")}
        self.deliveries_by_scope: dict[str, list[dict]] = defaultdict(list)
        for r in self.deliveries.values():
            self.deliveries_by_scope[r["scope_id"]].append(r)

        self.outcomes_by_delivery: dict[str, list[dict]] = defaultdict(list)
        for r in _rows(d / "outcome_reports.sqlite", "select * from outcome_reports"):
            self.outcomes_by_delivery[r["delivery_id"]].append(r)

        self.secondary_by_delivery: dict[str, list[dict]] = defaultdict(list)
        for r in _rows(d / "secondary_reports.sqlite", "select * from secondary_reports"):
            self.secondary_by_delivery[r["delivery_id"]].append(r)

        self.limits_by_scope: dict[str, list[dict]] = defaultdict(list)
        for r in _rows(d / "ad_limits.sqlite", "select * from ad_limits"):
            self.limits_by_scope[r["scope_id"]].append(r)

        self.ab_rows = _rows(d / "ab_tests.sqlite", "select * from ab_tests")
        self.ab_by_delivery: dict[str, list[dict]] = defaultdict(list)
        for r in self.ab_rows:
            self.ab_by_delivery[r["delivery_id"]].append(r)

        ann_path = Path(__file__).with_name("media_annotations.json")
        self.media_annotations = json.loads(ann_path.read_text(encoding="utf-8")) if ann_path.exists() else {}
        self.segments_by_delivery: dict[str, list[dict]] = defaultdict(list)
        for r in _rows(d / "video_segment_metrics.sqlite", "select * from video_segment_metrics"):
            self.segments_by_delivery[r["delivery_id"]].append(r)

    # ------------------------------------------------------------------ tools
    def get_brief(self, trace: Trace, campaign_id: str) -> dict[str, str] | None:
        b = self.briefs.get(campaign_id)
        trace.log("get_brief", {"campaign_id": campaign_id}, [b["path"]] if b else [])
        return b

    def get_case_scopes(self, trace: Trace, case_id: str) -> list[dict]:
        scopes = sorted(self.scopes_by_case.get(case_id, []), key=lambda s: s["scope_id"])
        trace.log("get_case_scopes", {"case_id": case_id}, [s["scope_id"] for s in scopes])
        return scopes

    def query_deliveries(self, trace: Trace, scope_id: str, campaign_id: str, as_of: str) -> list[dict]:
        """Client-campaign deliveries in a scope that ran on or before the cutoff."""
        out, excluded = [], []
        for r in sorted(self.deliveries_by_scope.get(scope_id, []), key=lambda r: (r["ad_id"], r["delivery_date"], r["delivery_id"])):
            ad = self.ads.get(r["ad_id"])
            if not ad or ad["campaign_id"] != campaign_id or ad["ad_source"] != "campaign":
                excluded.append(r["delivery_id"])
                continue
            if r["delivery_date"] > as_of:
                excluded.append(r["delivery_id"])
                continue
            out.append(r)
        trace.log("query_deliveries", {"scope_id": scope_id, "as_of": as_of},
                  [r["delivery_id"] for r in out],
                  note=f"excluded (peer/other campaign/after cutoff): {excluded}" if excluded else "")
        return out

    def get_outcome(self, trace: Trace, delivery_id: str, event: str, as_of: str) -> dict | None:
        """Latest snapshot of ``event`` for a delivery published on or before ``as_of``."""
        cands = [r for r in self.outcomes_by_delivery.get(delivery_id, [])
                 if r["event"] == event and r["reported_on"] <= as_of]
        best = max(cands, key=lambda r: r["reported_on"]) if cands else None
        hidden = [r["report_id"] for r in self.outcomes_by_delivery.get(delivery_id, [])
                  if r["event"] == event and r["reported_on"] > as_of]
        trace.log("get_outcome", {"delivery_id": delivery_id, "event": event, "as_of": as_of},
                  [best["report_id"]] if best else [],
                  note=f"ignored post-cutoff: {hidden}" if hidden else "")
        return best

    def get_funnel(self, delivery_id: str, as_of: str) -> list[dict]:
        latest: dict[str, dict] = {}
        for r in self.outcomes_by_delivery.get(delivery_id, []):
            if r["reported_on"] <= as_of and (r["event"] not in latest or r["reported_on"] > latest[r["event"]]["reported_on"]):
                latest[r["event"]] = r
        return list(latest.values())

    def get_secondary(self, trace: Trace, delivery_id: str, metric: str, as_of: str) -> dict | None:
        cands = [r for r in self.secondary_by_delivery.get(delivery_id, [])
                 if r["metric"] == metric and r["reported_on"] <= as_of]
        best = max(cands, key=lambda r: r["reported_on"]) if cands else None
        hidden = [r["report_id"] for r in self.secondary_by_delivery.get(delivery_id, [])
                  if r["metric"] == metric and r["reported_on"] > as_of]
        trace.log("get_secondary", {"delivery_id": delivery_id, "metric": metric, "as_of": as_of},
                  [best["report_id"]] if best else [],
                  note=f"ignored post-cutoff: {hidden}" if hidden else "")
        return best

    def get_ad_limits(self, trace: Trace, scope_id: str, as_of: str) -> list[dict]:
        visible = [r for r in self.limits_by_scope.get(scope_id, []) if r["reported_on"] <= as_of]
        hidden = [r["limit_id"] for r in self.limits_by_scope.get(scope_id, []) if r["reported_on"] > as_of]
        trace.log("get_ad_limits", {"scope_id": scope_id, "as_of": as_of}, [r["limit_id"] for r in visible],
                  note=f"ignored post-cutoff: {hidden}" if hidden else "")
        return visible

    def get_ab_tests(self, trace: Trace, delivery_ids: set[str], as_of: str) -> dict[str, list[dict]]:
        comps: dict[str, list[dict]] = defaultdict(list)
        hidden = set()
        cids = {r["comparison_id"] for d in delivery_ids for r in self.ab_by_delivery.get(d, [])}
        for r in self.ab_rows:
            if r["comparison_id"] in cids:
                if r["reported_on"] <= as_of:
                    comps[r["comparison_id"]].append(r)
                else:
                    hidden.add(r["comparison_id"])
        trace.log("get_ab_tests", {"deliveries": len(delivery_ids), "as_of": as_of}, sorted(comps),
                  note=f"ignored post-cutoff: {sorted(hidden)}" if hidden else "")
        return comps

    def get_video_segments(self, trace: Trace, delivery_id: str, as_of: str) -> list[dict]:
        segs = sorted([r for r in self.segments_by_delivery.get(delivery_id, []) if r["reported_on"] <= as_of],
                      key=lambda r: r["segment_start_ms"])
        trace.log("get_video_segments", {"delivery_id": delivery_id, "as_of": as_of}, [s["segment_report_id"] for s in segs])
        return segs

    def inspect_creative(self, trace: Trace, ad_id: str) -> dict | None:
        ad = self.ads.get(ad_id)
        trace.log("inspect_creative", {"ad_id": ad_id}, [ad_id] if ad else [])
        return ad


    def describe_served_creative(self, trace: Trace, ad_id: str, delivery_ids: list[str], as_of: str) -> str:
        """Copy, CTA, body-copy language and cached media descriptions for the portion that played."""
        from .rules import body_language
        ad = self.ads.get(ad_id) or {}
        windows = []
        for did in delivery_ids:
            for sgm in self.segments_by_delivery.get(did, []):
                if sgm["reported_on"] <= as_of:
                    windows.append((sgm["segment_start_ms"], sgm["segment_end_ms"]))
        played = (min(w[0] for w in windows), max(w[1] for w in windows)) if windows else None
        notes = []
        paths = [p.strip() for p in (ad.get("media_path") or "").splitlines() if p.strip()]
        for pth in paths:
            for a in self.media_annotations.get(pth, []):
                if played is None or "start_ms" not in a or (a["start_ms"] < played[1] and a["end_ms"] > played[0]):
                    notes.append(a["text"])
        if len(paths) > 1:
            fmt = f"swipe gallery of {len(paths)} cards (full gallery)"
        elif paths and paths[0].lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            fmt = "exactly one image (single stand-alone image tile)"
        elif paths:
            fmt = "video"
        else:
            fmt = "text only, no media"
        desc = (f"Body copy ({body_language(ad.get('ad_copy') or '')}): {ad.get('ad_copy') or ''} | CTA: {ad.get('cta') or 'none'} | "
                f"Format: {fmt}" + (f", played {played[0]}-{played[1]} ms" if played else "")
                + (" | Seen: " + " ".join(notes) if notes else ""))
        trace.log("describe_served_creative", {"ad_id": ad_id, "played_ms": list(played) if played else None},
                  [ad_id], note=desc[:300])
        self._last_played = played
        self._last_seen = list(notes)
        self._last_paths = paths
        return desc


def read_requests(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
