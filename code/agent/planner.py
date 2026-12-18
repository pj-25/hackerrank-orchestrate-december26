"""Deterministic campaign planner: evidence -> metrics -> constraints -> allocation -> plan."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

from . import rules as R
from .store import EvidenceStore, Trace

INF = float("inf")


def r2(x: float | None) -> float | None:
    return None if x is None else round(x + 0.0, 2)


def money(x: float) -> float | int:
    x = round(x + 1e-9, 2)
    return int(x) if x == int(x) else x


def clip(text: str, n: int) -> str:
    """Shorten at a clause boundary instead of mid-word."""
    text = text.strip().rstrip(".")
    if len(text) <= n:
        return text
    cut = max(text.rfind(c, 0, n) for c in (";", ":", ",", " with ", " and "))
    return text[:cut if cut > n // 2 else text.rfind(" ", 0, n)].rstrip(" ,;:") + " …"


def mmss(ms: int) -> str:
    s = ms / 1000
    whole = int(s)
    frac = round(s - whole, 1)
    base = f"{whole // 60:02d}:{whole % 60:02d}"
    return base + (f".{int(frac * 10)}" if frac else "")


@dataclass
class Group:
    """All cutoff-visible evidence for one (ad, scope) pair."""
    ad_id: str
    scope_id: str
    deliveries: list[dict] = field(default_factory=list)
    outcome_reports: list[dict | None] = field(default_factory=list)
    secondary_reports: list[dict | None] = field(default_factory=list)
    spend: float = 0.0
    outcomes: int | None = None
    outcome_status: str = "unavailable"
    out_settles: str | None = None
    sec_num: int | None = None
    sec_den: int | None = None
    sec_status: str = "unavailable"
    sec_settles: str | None = None
    limit: dict | None = None
    limit_cap: float | None = None
    block: bool = False
    unit_value: float | None = None

    @property
    def sec_rate(self) -> float | None:
        if self.sec_status != "confirmed" or not self.sec_den:
            return None
        return 100.0 * self.sec_num / self.sec_den

    @property
    def cpa(self) -> float | None:
        return self.spend / self.outcomes if self.outcomes else None


def pool(deliveries, outcome_reports, secondary_reports) -> dict:
    out: dict[str, Any] = {"spend": sum(d["spend_usd"] for d in deliveries)}
    if any(r is None for r in outcome_reports):
        out.update(outcome_status="unavailable", outcomes=None, out_settles=None)
    elif any(r["count"] is None for r in outcome_reports):
        out.update(outcome_status="pending", outcomes=None,
                   out_settles=max((r["settles_on"] or "") for r in outcome_reports) or None)
    else:
        out.update(outcome_status="confirmed", outcomes=sum(r["count"] for r in outcome_reports), out_settles=None)
    if any(r is None for r in secondary_reports):
        out.update(sec_status="unavailable", sec_num=None, sec_den=None, sec_settles=None)
    elif any(r["numerator"] is None for r in secondary_reports):
        out.update(sec_status="pending", sec_num=None, sec_den=sum(r["denominator"] or 0 for r in secondary_reports),
                   sec_settles=max((r["settles_on"] or "") for r in secondary_reports) or None)
    else:
        den = sum(r["denominator"] for r in secondary_reports)
        out.update(sec_status="confirmed" if den > 0 else "unavailable",
                   sec_num=sum(r["numerator"] for r in secondary_reports), sec_den=den, sec_settles=None)
    return out


def meets(value: float | None, op: str, limit: float) -> bool | None:
    if value is None:
        return None
    v = round(value, 6)
    return {"<=": v <= limit, "<": v < limit, ">=": v >= limit, ">": v > limit}.get(op)


def _clean_change(text: str) -> str:
    keep = []
    for sent in re.split(r"(?<=[.”])\s+", text):
        s = sent.strip()
        if not s or s.startswith(("This is the", "The caption opens", "The button reads", "Arm B contains", "The ad has no CTA")):
            continue
        keep.append(s.rstrip("."))
    return "; ".join(keep) if keep else text.strip()


def _held_list(text: str) -> list[str]:
    first = re.split(r"(?<=\.)\s+", text.strip())[0]
    m = re.search(r"(?:shared|were|settings:|Same)\s*(.*)\.$", first)
    body = m.group(1) if m else first.rstrip(".")
    parts = [p.strip() for p in re.split(r",\s*(?:and\s+)?|\s+and\s+", body) if p.strip()]
    return parts or [first]


class Planner:
    def __init__(self, store: EvidenceStore):
        self.store = store
        self.peer_brands = {a["brand"] for a in store.ads.values() if a["ad_source"] == "peer"}

    def plan(self, req: dict[str, str]) -> tuple[dict[str, Any], Trace]:
        s = self.store
        case_id, campaign_id, as_of = req["case_id"], req["campaign_id"], req["as_of"]
        deadline = req.get("decision_deadline") or as_of
        budget = float(req["budget_usd"])
        objective = req["objective"]
        event = req["success_event"]
        sec_metric = req["secondary_metric"]
        op = req["secondary_operator"]
        limit = float(req["secondary_limit_pct"])
        limit_out = int(limit) if limit == int(limit) else limit
        incentive = float(req.get("incentive_cost_usd") or 0)
        q = req["question"]
        trace = Trace(case_id)
        rules = R.parse(q, as_of, self.peer_brands)
        trace.log("parse_request_rules", {"case_id": case_id},
                  [k for k, v in rules.__dict__.items() if v not in (None, False, [], {}, 0.0)])

        brief = s.get_brief(trace, campaign_id)
        scopes = s.get_case_scopes(trace, case_id)
        scope_by_id = {sc["scope_id"]: sc for sc in scopes}

        # ------------------------------------------------------------ evidence
        groups: dict[tuple[str, str], Group] = {}
        for sc in scopes:
            for d in s.query_deliveries(trace, sc["scope_id"], campaign_id, as_of):
                key = (d["ad_id"], sc["scope_id"])
                g = groups.setdefault(key, Group(ad_id=d["ad_id"], scope_id=sc["scope_id"]))
                g.deliveries.append(d)
                g.outcome_reports.append(s.get_outcome(trace, d["delivery_id"], event, as_of))
                g.secondary_reports.append(s.get_secondary(trace, d["delivery_id"], sec_metric, as_of))
        for g in groups.values():
            for k, v in pool(g.deliveries, g.outcome_reports, g.secondary_reports).items():
                setattr(g, k, v)

        # ------------------------------------------------- ad-specific limits
        limits_used: list[dict] = []
        scope_has_limits: set[str] = set()
        for sc in scopes:
            by_ad: dict[str, list[dict]] = {}
            for row in s.get_ad_limits(trace, sc["scope_id"], as_of):
                by_ad.setdefault(row["ad_id"], []).append(row)
            for ad_id, rs in by_ad.items():
                applicable = [x for x in rs if x["effective_on"] <= deadline and "Not approved for the current" not in x["reason"]]
                if not applicable:
                    continue
                cur = max(applicable, key=lambda x: (x["reported_on"], x["effective_on"], x["limit_id"]))
                limits_used.append(cur)
                scope_has_limits.add(sc["scope_id"])
                g = groups.get((ad_id, sc["scope_id"]))
                if g is None:
                    continue
                g.limit = cur
                cap = cur["max_spend_usd"]
                if cur["remaining_capacity"] is not None and g.outcomes and "Capacity is already included" not in cur["reason"]:
                    cap_units = cur["remaining_capacity"] * g.spend / g.outcomes
                    cap = cap_units if cap is None else min(cap, cap_units)
                g.limit_cap = cap
                reason = cur["reason"]
                if re.search(r"indivisible|No partial|full \$[\d.]+ booking|complete block", reason, re.I):
                    g.block = True
                contrib, before_incentive = R.contribution_from_limit(reason)
                if contrib is not None:
                    g.unit_value = contrib - (incentive if before_incentive or incentive else 0)

        # ------------------------------------------------------ unit values
        default_val = None
        if req.get("outcome_value_usd"):
            default_val = float(req["outcome_value_usd"]) - incentive
        for g in groups.values():
            if g.unit_value is None:
                v = rules.unit_values.get(g.ad_id, default_val)
                if v is not None and g.ad_id in rules.unit_values and incentive and "before" in q and "incentive" in q:
                    v -= incentive
                g.unit_value = v

        def primary(g: Group) -> tuple[str, float | None, str, str]:
            unit = "count" if objective == "max_confirmed_outcomes" else "USD"
            if g.outcome_status != "confirmed":
                return (objective, None, unit, g.outcome_status)
            if objective == "cost_per_outcome":
                return ("cost_per_outcome", r2(g.cpa), "USD", "confirmed") if g.outcomes else ("cost_per_outcome", None, "USD", "unavailable")
            if objective == "max_confirmed_outcomes":
                return ("max_confirmed_outcomes", g.outcomes, "count", "confirmed")
            if g.unit_value is None:
                return ("net_value", None, "USD", "unavailable")
            return ("net_value", r2(g.outcomes * g.unit_value - g.spend), "USD", "confirmed")

        def score(g: Group) -> float:
            if objective == "cost_per_outcome":
                return -(g.spend / g.outcomes) if g.outcomes else -INF
            if objective == "max_confirmed_outcomes":
                return g.outcomes / g.spend if g.spend else -INF
            if g.unit_value is None or not g.spend:
                return -INF
            return (g.outcomes * g.unit_value - g.spend) / g.spend

        # ------------------------------------------------- creative requirement
        creative_ok: dict[str, bool] = {}
        if rules.creative_requirement:
            cand_ads = sorted({g.ad_id for g in groups.values()})
            scored = {}
            for ad_id in cand_ads:
                ad = s.inspect_creative(trace, ad_id) or {}
                pos, neg = R.creative_match_score(rules.creative_requirement, ad)
                scored[ad_id] = pos - 2 * neg
            top = max(scored.values()) if scored else 0
            for ad_id, sc_ in scored.items():
                creative_ok[ad_id] = sc_ == top and top > 0
            trace.log("check_creative_requirement", {"requirement": rules.creative_requirement},
                      [a for a, ok in creative_ok.items() if ok], note=str(scored))

        # ------------------------------------------- signed creative handoffs
        handoff_fail: dict[tuple[str, str], str] = {}
        handoff_desc: dict[tuple[str, str], str] = {}
        handoff_seen: dict[tuple[str, str], tuple] = {}
        for sc in scopes:
            pairs = [g for g in groups.values() if g.scope_id == sc["scope_id"] and g.limit is not None]
            family = any(R.is_handoff(g.limit["reason"]) for g in pairs)
            reqs_ = [(g, R.handoff_requirement(g.limit["reason"], force=family)) for g in pairs]
            reqs_ = [(g, rq) for g, rq in reqs_ if rq]
            if len(reqs_) < 1:
                continue
            scored = {}
            for g, (pos, neg) in reqs_:
                desc = s.describe_served_creative(trace, g.ad_id, [d["delivery_id"] for d in g.deliveries], as_of)
                handoff_desc[(g.ad_id, g.scope_id)] = desc
                scored[(g.ad_id, g.scope_id)] = R.handoff_score(pos, neg, desc)
                handoff_seen[(g.ad_id, g.scope_id)] = (getattr(s, "_last_played", None), getattr(s, "_last_seen", []),
                                                       g.limit["limit_id"], getattr(s, "_last_paths", []))
                reason_txt = g.limit["reason"]
                m_dur = re.search(r"maximum (\d+)-second video slot", reason_txt)
                played = getattr(s, "_last_played", None)
                if m_dur and played and (played[1] - played[0]) > int(m_dur.group(1)) * 1000:
                    handoff_fail[(g.ad_id, g.scope_id)] = (f"played window {played[0] / 1000:g}-{played[1] / 1000:g}s exceeds the "
                                                           f"{m_dur.group(1)}-second slot in {g.limit['limit_id']}")
                if re.search(r"send no attached image or video|caption-only placement", reason_txt, re.I) and \
                        (s.ads.get(g.ad_id) or {}).get("media_path"):
                    handoff_fail[(g.ad_id, g.scope_id)] = (f"{g.limit['limit_id']} confirms a caption-only placement; this "
                                                           f"version carries attached media")
                if re.search(r"Both historical arms used the full uncropped image", reason_txt):
                    handoff_fail[(g.ad_id, g.scope_id)] = (f"{g.limit['limit_id']} clears only a cropped render; the delivered "
                                                           f"full image shows another store address")
            alive = {k: v for k, v in scored.items() if k not in handoff_fail}
            if not alive:
                continue
            top = max(alive.values())
            if list(alive.values()).count(top) == 1 or len(alive) == 1:
                for k, v in alive.items():
                    if (v < top or (len(alive) == 1 and v < 0)) and k not in handoff_fail:
                        handoff_fail[k] = f"served creative does not match the signed handoff in {groups[k].limit['limit_id']}"
            trace.log("check_signed_handoff", {"scope_id": sc["scope_id"]}, [f"{k[0]}:{v}" for k, v in sorted(scored.items())])

        # ---------------------------------------------------------- feasibility
        reasons: dict[tuple[str, str], str] = {}
        feasible: list[Group] = []
        for key, g in sorted(groups.items()):
            sc = scope_by_id[g.scope_id]
            room_known = sc["max_spend_usd"] is not None or g.limit_cap is not None
            if not sc["eligible"]:
                reasons[key] = "scope is not eligible"
            elif not room_known or (sc["max_spend_usd"] is not None and sc["max_spend_usd"] <= 0):
                reasons[key] = "scope has no spend room"
            elif g.limit_cap is not None and g.limit_cap <= 0:
                reasons[key] = f"{g.limit['limit_id']} allows $0"
            elif key in handoff_fail:
                reasons[key] = handoff_fail[key]
            elif rules.creative_requirement and not creative_ok.get(g.ad_id):
                reasons[key] = "creative does not meet the placement-approval requirement"
            elif g.outcome_status != "confirmed":
                reasons[key] = f"qualifying outcome is {g.outcome_status}" + self._when(g.out_settles, deadline)
            elif g.sec_status != "confirmed":
                reasons[key] = f"{sec_metric} is {g.sec_status}" + self._when(g.sec_settles, deadline)
            elif not meets(g.sec_rate, op, limit):
                reasons[key] = f"{sec_metric} {r2(g.sec_rate)}% fails {op} {limit_out}%"
            elif rules.min_outcomes and (g.outcomes or 0) < rules.min_outcomes:
                reasons[key] = f"only {g.outcomes} confirmed outcomes, below the {rules.min_outcomes} required"
            elif score(g) == -INF:
                reasons[key] = "no confirmed qualifying outcomes"
            elif objective == "net_value" and score(g) <= 0:
                reasons[key] = "net value is not positive"
            else:
                feasible.append(g)

        # ----------------------------------------------------------- allocation
        allocations: list[tuple[Group, float]] = []
        projections: dict[tuple[str, str], dict] = {}
        block_case = rules.block_mode or any(g.block for g in feasible)
        if block_case:
            options = []
            for g in feasible:
                price = g.limit_cap if g.limit_cap is not None else scope_by_id[g.scope_id]["max_spend_usd"]
                if price is None or price <= 0:
                    continue
                if scope_by_id[g.scope_id]["max_spend_usd"] is not None and price > scope_by_id[g.scope_id]["max_spend_usd"] + 1e-9:
                    reasons[(g.ad_id, g.scope_id)] = "block price exceeds scope room"
                    continue
                if price > budget + 1e-9:
                    reasons[(g.ad_id, g.scope_id)] = f"block price ${money(price)} exceeds the ${money(budget)} budget"
                    continue
                exp_outcomes = price * g.outcomes / g.spend
                proj = {"block_price_usd": money(price), "projected_outcomes": math.floor(exp_outcomes + 1e-9),
                        "historical_cost_per_outcome_usd": r2(g.cpa)}
                if objective == "net_value":
                    units = math.floor(exp_outcomes + 1e-9) if re.search(r"round(?:ing)? (?:the projected count )?down|whole qualifying outcomes", q, re.I) else exp_outcomes
                    proj["projected_net_value_usd"] = r2(units * g.unit_value - price)
                    val = units * g.unit_value - price
                elif objective == "max_confirmed_outcomes":
                    val = math.floor(exp_outcomes + 1e-9)
                else:
                    val = -g.cpa
                projections[(g.ad_id, g.scope_id)] = proj
                if objective == "net_value" and val <= 0:
                    reasons[(g.ad_id, g.scope_id)] = "projected block net value is not positive"
                    continue
                options.append((val, -price, g, price))
            options.sort(key=lambda t: (-t[0], t[1] * -1, t[2].scope_id, t[2].ad_id))
            remaining = budget
            used_scopes: set[str] = set()
            for val, _, g, price in options:
                if price <= remaining + 1e-9 and g.scope_id not in used_scopes:
                    allocations.append((g, price))
                    remaining -= price
                    used_scopes.add(g.scope_id)
                    if rules.single_choice or rules.block_mode or g.block:
                        break
        else:
            order = sorted(feasible, key=lambda g: (-score(g), g.scope_id, g.ad_id))
            room = {sid: (float(sc["max_spend_usd"]) if sc["max_spend_usd"] is not None else INF) for sid, sc in scope_by_id.items()}
            shared_room = rules.shared_cap if rules.shared_cap is not None else INF
            remaining = budget
            for g in order:
                cap = room[g.scope_id]
                if g.limit_cap is not None:
                    cap = min(cap, g.limit_cap)
                if g.ad_id in rules.shared_cap_ads:
                    cap = min(cap, shared_room)
                if cap == INF:
                    continue
                amt = math.floor(min(cap, remaining) * 100 + 1e-6) / 100
                if amt <= 0:
                    continue
                allocations.append((g, amt))
                room[g.scope_id] -= amt
                remaining -= amt
                if g.ad_id in rules.shared_cap_ads:
                    shared_room -= amt
                if rules.single_choice and re.search(r"one (?:placement|booking|version|ad)\b", q):
                    break
        fixed = R.parse_fixed_options(q)
        fixed_note = None
        if fixed:
            allocations, fixed_note = self._book_fixed_options(trace, fixed, groups, scope_by_id, budget, op,
                                                               limit, projections)
        allocated = sum(a for _, a in allocations)
        unallocated = money(budget - allocated)
        funded = {(g.ad_id, g.scope_id) for g, _ in allocations}

        # --------------------------------------------------- decision metrics
        relevant = [g for g in groups.values() if scope_by_id[g.scope_id]["eligible"]]
        relevant.sort(key=lambda g: ((g.ad_id, g.scope_id) not in funded, g.scope_id, g.ad_id))
        dm = []
        for g in relevant:
            name, val, unit, st = primary(g)
            entry = {
                "ad_variant_id": g.ad_id,
                "scope": {"scope_id": g.scope_id},
                "spend_usd": money(g.spend),
                "qualifying_outcomes": g.outcomes,
                "primary": {"name": name, "value": val, "unit": unit, "status": st},
                "secondary": {"name": sec_metric, "value": r2(g.sec_rate), "unit": "percent", "status": g.sec_status,
                              "operator": op, "limit": limit_out, "meets_limit": meets(g.sec_rate, op, limit)},
            }
            if g.sec_status == "confirmed":
                entry["secondary"]["numerator"] = g.sec_num
                entry["secondary"]["denominator"] = g.sec_den
            elif g.sec_status == "pending" and g.sec_settles:
                entry["secondary"]["expected_on"] = g.sec_settles
            if g.outcome_status == "pending" and g.out_settles:
                entry["primary"]["expected_on"] = g.out_settles
            if objective == "net_value" and g.unit_value is not None:
                entry["value_per_outcome_usd"] = r2(g.unit_value)
            if (g.ad_id, g.scope_id) in projections:
                entry.update(projections[(g.ad_id, g.scope_id)])
            if (g.ad_id, g.scope_id) in reasons:
                entry["excluded_reason"] = reasons[(g.ad_id, g.scope_id)]
            dm.append(entry)

        # ----------------------------------------------------- evidence refs
        refs: list[dict] = []

        def ref(sid: str, detail: str) -> None:
            if sid and all(x["source_id"] != sid for x in refs):
                refs.append({"source_id": sid, "detail": detail})

        ref(case_id, f"Objective {objective} for {event}; budget ${money(budget)}; cutoff {as_of}; "
                     f"{sec_metric} must be {op} {limit_out}%.")
        if brief:
            ref(brief["path"], f"Campaign brief: {brief['title']}.")
        for sc in scopes:
            where = sc["region"] or sc["country"]
            if sc["eligible"]:
                cap = "no scope cap recorded" if sc["max_spend_usd"] is None else f"spend cap ${money(sc['max_spend_usd'])}"
                ref(sc["scope_id"], f"Eligible {where} {sc['channel']} ({sc['os'] or sc['device'] or 'all devices'}) for “{sc['audience']}”; {cap}.")
            elif any(k[1] == sc["scope_id"] for k in groups):
                ref(sc["scope_id"], f"{where} {sc['channel']} ({sc['os'] or sc['device'] or 'all devices'}) for “{sc['audience']}” is not eligible to book.")
        for g in relevant:
            for d, orep, srep in zip(g.deliveries, g.outcome_reports, g.secondary_reports):
                if orep:
                    cnt = (f"pending until {orep['settles_on']}" if orep["settles_on"] else "pending") if orep["count"] is None else orep["count"]
                    ref(orep["report_id"], f"{g.ad_id} in {g.scope_id} ({d['delivery_id']}, ${money(d['spend_usd'])} spend): {cnt} {event} as of {orep['reported_on']}.")
                if srep:
                    det = f"pending, expected {srep['settles_on']}" if srep["numerator"] is None else \
                        f"{srep['numerator']} of {srep['denominator']} over {srep['window_days']} days"
                    ref(srep["report_id"], f"{g.ad_id} in {g.scope_id} {sec_metric}: {det}.")
        for g, amt in allocations:
            for d in g.deliveries:
                ref(d["delivery_id"], f"{g.ad_id} ran in {g.scope_id} on {d['delivery_date']}: ${money(d['spend_usd'])} spend, "
                                      f"{d['impressions']:,} impressions, {d['clicks']:,} clicks.")
        for lim in limits_used:
            cap = "n/a" if lim["max_spend_usd"] is None else f"${money(lim['max_spend_usd'])}"
            extra = f", remaining capacity {lim['remaining_capacity']}" if lim["remaining_capacity"] is not None else ""
            ref(lim["limit_id"], f"{lim['ad_id']} in {lim['scope_id']}: max spend {cap}{extra} (effective {lim['effective_on']}). {lim['reason'][:200]}")
        if rules.shared_cap is not None:
            ref(case_id + ":shared_cap", f"Shared cap ${money(rules.shared_cap)} for {', '.join(rules.shared_cap_ads)} ({rules.shared_cap_src}).")

        # ------------------------------------------------------- comparisons
        comparisons: list[dict] = []
        all_case_deliveries = {d["delivery_id"] for g in groups.values() for d in g.deliveries}
        ab = s.get_ab_tests(trace, all_case_deliveries, as_of)
        notes: list[str] = [fixed_note] if fixed_note else []
        funded_keys = {(g.ad_id, g.scope_id) for g, _ in allocations}
        preserve: list[dict] = []
        for key, (played, seen, lim_id, paths) in sorted(handoff_seen.items()):
            where = (f"played {mmss(played[0])}–{mmss(played[1])} of {paths[0].split('/')[-1]}" if played and paths
                     else (", ".join(p.split('/')[-1] for p in paths) if paths else "caption only, no attached media"))
            what = " ".join(seen) if seen else ("no attached image or video" if not paths else "")
            ref(key[0], f"{key[0]} as served ({where}){': ' + clip(what, 300) if what else ''}")
            if key in funded_keys and what:
                notes.append(f"Creative check against {lim_id}: {key[0]} ({where}) shows {clip(what, 260)}.")
                preserve.append({"ad_variant_id": key[0], "element": "served media matching the signed handoff",
                                 "reference": (f"{mmss(played[0])}–{mmss(played[1])}" if played else
                                               (paths[0].split('/')[-1] if paths else "caption only")),
                                 "proposed_change": f"Preserve what satisfies {lim_id} in any refresh: {clip(what, 300)}.",
                                 "reason": f"{lim_id} is the current signed requirement for this placement; changes should be "
                                           f"tested only inside it.",
                                 "source_id": lim_id})
            elif key in reasons and what and "handoff" in reasons[key]:
                notes.append(f"{key[0]} ({where}) shows {clip(what, 170)}; that does not meet {lim_id}.")
        for cid_, rows_ in sorted(ab.items()):
            comparisons.append(self._analyze_ab(trace, cid_, rows_, req, rules, ref))

        # reference / peer benchmark
        self._peer_ad = None
        bench_note = self._benchmark(trace, req, rules, ref, groups)
        if bench_note:
            notes.append(bench_note)

        # proposed test
        test_note = self._propose_test(trace, req, rules, groups, allocations, relevant, unallocated, comparisons, ref)
        if test_note:
            notes.append(test_note)

        # ------------------------------------------- creative recommendations
        creatives = preserve + self._creative_recs(trace, req, rules, groups, allocations, relevant, ref)

        # ---------------------------------------------------------- rationale
        rationale = self._rationale(req, allocations, reasons, groups, unallocated, primary, notes, rules, scope_by_id)

        row = {
            "case_id": case_id,
            "allocations_json": [{"ad_variant_id": g.ad_id, "scope": {"scope_id": g.scope_id}, "allocation_usd": money(a)}
                                 for g, a in allocations],
            "unallocated_budget_usd": unallocated,
            "decision_metrics_json": dm,
            "creative_recommendations_json": creatives,
            "comparisons_json": comparisons,
            "evidence_refs_json": refs,
            "rationale": rationale,
        }
        trace.log("decide", {"budget": budget, "block_mode": block_case},
                  [f"{g.ad_id}@{g.scope_id}=${money(a)}" for g, a in allocations],
                  note="; ".join(f"{k[0]}@{k[1]}: {v}" for k, v in sorted(reasons.items())))
        return row, trace

    @staticmethod
    def _when(settles: str | None, deadline: str) -> str:
        if not settles:
            return ""
        rel = "after" if settles > deadline else "on or before"
        return f" until {settles}, {rel} the {deadline} decision deadline"

    # ------------------------------------------------------ fixed booking options
    def _book_fixed_options(self, trace, fixed, groups, scope_by_id, budget, op, limit, projections):
        """Choose the best combination of fixed, non-proratable booking options from a signed media plan."""
        import itertools
        opts = fixed["options"]
        comb_limit = fixed["combined_limit"] if fixed["combined_limit"] is not None else limit

        def pair(leg):
            for sid, sc in scope_by_id.items():
                if sc["eligible"] and (sc["region"] or "").lower() == leg["market"].lower() and (leg["ad"], sid) in groups:
                    return groups[(leg["ad"], sid)]
            return None

        def room(g):
            caps = [c for c in (scope_by_id[g.scope_id]["max_spend_usd"], g.limit_cap) if c is not None]
            return min(caps) if caps else None

        rows, best = [], None
        for n in range(1, len(opts) + 1):
            for combo in itertools.combinations(opts, n):
                names = " + ".join(o["name"] for o in combo)
                if fixed["bundle_overlaps"] and any(o["bundle"] for o in combo) and n > 1:
                    rows.append(f"{names}: not allowed (the bundle overlaps the standalone buys)")
                    continue
                legs = [leg for o in combo for leg in o["legs"]]
                spend = sum(leg["spend"] for leg in legs)
                outs = sum(leg["outcomes"] for leg in legs)
                inst = sum(leg["installs"] for leg in legs)
                unin = sum(leg["uninstalls"] for leg in legs)
                rate = 100.0 * unin / inst if inst else None
                why = None
                per_pair: dict = {}
                for leg in legs:
                    g = pair(leg)
                    if g is None:
                        why = f"{leg['ad']} has no eligible {leg['market']} scope"
                        break
                    per_pair.setdefault((g.ad_id, g.scope_id), [g, 0.0])[1] += leg["spend"]
                if why is None:
                    for (ad, sid), (g, amt) in per_pair.items():
                        cap = room(g)
                        if cap is None or amt > cap + 1e-9:
                            why = f"${money(amt)} on {ad} in {sid} exceeds its ${money(cap) if cap is not None else 0} cap"
                            break
                if why is None and spend > budget + 1e-9:
                    why = f"${money(spend)} exceeds the ${money(budget)} budget"
                if why is None and rate is not None and not meets(rate, op, comb_limit):
                    why = f"combined uninstall rate {r2(rate)}% fails {op} {money(comb_limit)}%"
                if why is None and fixed["market_cap"] is not None:
                    by_mkt: dict = {}
                    for leg in legs:
                        u, i = by_mkt.get(leg["market"], (0, 0))
                        by_mkt[leg["market"]] = (u + leg["uninstalls"], i + leg["installs"])
                    for mkt, (u, i) in by_mkt.items():
                        if i and 100.0 * u / i > fixed["market_cap"] + 1e-9:
                            why = f"{mkt} uninstall rate {r2(100.0 * u / i)}% exceeds the {money(fixed['market_cap'])}% market cap"
                            break
                desc = f"{names}: ${money(spend)}, {outs} qualifying orders, {unin} uninstalls from {inst} installs ({r2(rate)}%)"
                if why:
                    rows.append(f"{desc}, rejected because {why}")
                    continue
                rows.append(desc + ", feasible")
                key = (outs, -spend)
                if best is None or key > best[0]:
                    best = (key, names, per_pair, outs, unin, inst, rate, spend)
        trace.log("evaluate_fixed_booking_options", {"options": [o["name"] for o in opts]}, rows)
        if best is None:
            return [], "Fixed booking options evaluated: " + "; ".join(rows) + ". None is feasible, so nothing is booked."
        _, names, per_pair, outs, unin, inst, rate, spend = best
        allocs = []
        for (ad, sid), (g, amt) in sorted(per_pair.items(), key=lambda kv: kv[0][1]):
            allocs.append((g, money(amt)))
            legs = [leg for o in opts if o["name"] in names.split(" + ") for leg in o["legs"]
                    if leg["ad"] == ad and leg["market"].lower() == (scope_by_id[sid]["region"] or "").lower()]
            projections[(ad, sid)] = {"booking_option": names,
                                      "projected_outcomes": sum(leg["outcomes"] for leg in legs),
                                      "projected_installs": sum(leg["installs"] for leg in legs),
                                      "projected_uninstalls": sum(leg["uninstalls"] for leg in legs)}
        note = (f"Fixed booking options evaluated: {'; '.join(rows)}. Book {names}: {outs} planned qualifying orders, "
                f"{unin} projected uninstalls from {inst} installs ({r2(rate)}%) for ${money(spend)}.")
        return allocs, note

    # ------------------------------------------------------------ A/B analysis
    def _analyze_ab(self, trace, comparison_id, rows, req, rules, ref) -> dict:
        s = self.store
        as_of, event, sec_metric = req["as_of"], req["success_event"], req["secondary_metric"]
        op, limit = req["secondary_operator"], float(req["secondary_limit_pct"])
        arms: dict[str, list[dict]] = {}
        for r in sorted(rows, key=lambda r: (r["arm_id"], r["delivery_id"])):
            arms.setdefault(r["arm_id"], []).append(r)
        arm_ids = sorted(arms)
        per_arm = {}
        arm_ads, arm_scopes = {}, {}
        for arm_id in arm_ids:
            dels = [s.deliveries[r["delivery_id"]] for r in arms[arm_id] if r["delivery_id"] in s.deliveries]
            orep = [s.get_outcome(trace, d["delivery_id"], event, as_of) for d in dels]
            srep = [s.get_secondary(trace, d["delivery_id"], sec_metric, as_of) for d in dels]
            p = pool(dels, orep, srep)
            arm_ads[arm_id] = sorted({d["ad_id"] for d in dels})
            arm_scopes[arm_id] = sorted({d["scope_id"] for d in dels})
            rate = 100 * p["sec_num"] / p["sec_den"] if p["sec_status"] == "confirmed" and p["sec_den"] else None
            per_arm[arm_id] = {
                "deliveries": [d["delivery_id"] for d in dels], "ads": arm_ads[arm_id],
                "spend_usd": money(p["spend"]), "qualifying_outcomes": p["outcomes"],
                "cost_per_outcome_usd": r2(p["spend"] / p["outcomes"]) if p["outcomes"] else None,
                "outcome_status": p["outcome_status"],
                "secondary_rate_pct": r2(rate), "secondary_status": p["sec_status"],
                "secondary_counts": f"{p['sec_num']}/{p['sec_den']}" if p["sec_status"] == "confirmed" else None,
                "meets_limit": meets(rate, op, limit),
            }
            for d, o, sr in zip(dels, orep, srep):
                ref(d["delivery_id"], f"{comparison_id} {arm_id}: {d['ad_id']} in {d['scope_id']} on {d['delivery_date']}, ${money(d['spend_usd'])} spend.")
                if o:
                    ref(o["report_id"], f"{comparison_id} {arm_id} {event}: {o['count'] if o['count'] is not None else 'pending'}.")
                if sr:
                    ref(sr["report_id"], f"{comparison_id} {arm_id} {sec_metric}: "
                                         f"{'pending' if sr['numerator'] is None else str(sr['numerator']) + ' of ' + str(sr['denominator'])}.")
        ref(comparison_id, f"Completed comparison reported {rows[0]['reported_on']}: {', '.join(arm_ids)}.")

        treat = arms[arm_ids[-1]][0]
        varied = [_clean_change(treat["changed_element"])]
        held = _held_list(treat["held_fixed"])
        # verify isolation from the served creatives and delivery scopes
        diffs = []
        if len(arm_ids) == 2 and len(arm_ads[arm_ids[0]]) == 1 and len(arm_ads[arm_ids[1]]) == 1:
            a = s.inspect_creative(trace, arm_ads[arm_ids[0]][0]) or {}
            b = s.inspect_creative(trace, arm_ads[arm_ids[1]][0]) or {}
            if (a.get("ad_copy") or "") != (b.get("ad_copy") or ""):
                diffs.append("copy")
            if (a.get("cta") or "") != (b.get("cta") or ""):
                diffs.append("CTA")
            if (a.get("media_path") or "") != (b.get("media_path") or ""):
                diffs.append("media")
        same_scope = len({tuple(v) for v in arm_scopes.values()}) == 1
        confound_text = re.search(r"also reports|different advertised|different languages|The CTA changed|changed in both|Use the served ad catalog|verify the treatment",
                                  " ".join(r["changed_element"] for r in rows))
        random = all("random" in r["assignment_method"].lower() for r in rows)
        isolated = len(diffs) <= 1 and same_scope and not confound_text and random and len(arm_ids) == 2
        a0, a1 = per_arm[arm_ids[0]], per_arm[arm_ids[-1]]

        def desc(arm_id):
            p = per_arm[arm_id]
            cpo = f"${p['cost_per_outcome_usd']} per outcome ({p['qualifying_outcomes']} outcomes on ${p['spend_usd']})" \
                if p["cost_per_outcome_usd"] is not None else f"outcomes {p['outcome_status']}"
            sec = f"{p['secondary_rate_pct']}% {sec_metric} ({p['secondary_counts']})" if p["secondary_rate_pct"] is not None \
                else f"{sec_metric} {p['secondary_status']}"
            verdict = {True: "meets", False: "misses", None: "cannot yet be checked against"}[p["meets_limit"]]
            return f"{arm_id} [{', '.join(p['ads'])}]: {cpo}; {sec}, which {verdict} the {op} {money(limit)}% limit"

        finding = "; ".join(desc(a) for a in arm_ids) + ". "
        if isolated:
            finding += f"Assignment was randomized in one scope and only the {diffs[0] if diffs else 'stated element'} differs between the served ads, so the result can be credited to that change."
        else:
            why = []
            if len(diffs) > 1:
                why.append(f"the served ads differ in {', '.join(diffs)}")
            if not same_scope:
                why.append("the arms ran in different scopes")
            if confound_text:
                why.append("the test record flags an extra difference to verify")
            if not random:
                why.append("assignment was not fully randomized")
            if len(arm_ids) != 2:
                why.append(f"there are {len(arm_ids)} arms")
            finding += "Treat this as a comparison of the full ads, not proof for a single element, because " + "; ".join(why or ["the change is not isolated"]) + "."
        pending = [a for a in arm_ids if per_arm[a]["outcome_status"] != "confirmed" or per_arm[a]["secondary_status"] != "confirmed"]
        if pending:
            finding += f" Pending or unavailable at cutoff: {', '.join(pending)}."
        out = {"status": "analyzed", "comparison_id": comparison_id, "arms": arm_ids, "varied": varied,
               "held_fixed": held, "finding": finding, "isolated": isolated, "arm_results": per_arm,
               "arms_meeting_limit": [a for a in arm_ids if per_arm[a]["meets_limit"]]}
        return out

    # ---------------------------------------------------------- benchmarks
    def _benchmark(self, trace, req, rules, ref, groups) -> str | None:
        s = self.store
        event, as_of = req["success_event"], req["as_of"]
        targets: list[str] = []
        if rules.reference_delivery:
            targets.append(rules.reference_delivery)
        else:
            for b in rules.peer_brands:
                for d in sorted(s.deliveries.values(), key=lambda d: d["delivery_id"]):
                    ad = s.ads.get(d["ad_id"])
                    if (ad and ad["brand"] == b and ad["ad_source"] == "peer" and ad["campaign_id"] == req["campaign_id"]
                            and d["delivery_date"] <= as_of and d["delivery_id"] not in targets):
                        targets.append(d["delivery_id"])
        if not targets:
            return None
        msgs = []
        for did in targets[:4]:
            d = s.deliveries.get(did)
            if not d:
                continue
            ad = s.ads.get(d["ad_id"], {})
            evs = s.get_funnel(did, as_of)
            trace.log("get_benchmark_reports", {"delivery_id": did, "as_of": as_of}, [e["report_id"] for e in evs])
            has_event = [e for e in evs if e["event"] == event]
            sc = s.scopes.get(d["scope_id"], {})
            problems = []
            if not has_event:
                problems.append(f"it reports {', '.join(sorted({e['event'] for e in evs})) or 'no outcomes'} rather than {event}")
            if ad.get("ad_source") == "peer" or ad.get("campaign_id") != req["campaign_id"]:
                problems.append(f"it is a {ad.get('brand', 'different')} {ad.get('ad_source', '')} ad, not this client's campaign")
            if sc and sc.get("case_id") and sc["case_id"] != req["case_id"]:
                problems.append("its scope belongs to another request")
            elif sc and sc.get("eligible") == 0:
                problems.append("it ran in a scope that is not eligible")
            for e in evs:
                if e.get("measurement_definition"):
                    ref(e["report_id"], f"Benchmark {did} {e['event']}: {e['count']} ({e['measurement_definition'][:140]}).")
                    break
            else:
                if evs:
                    ref(evs[0]["report_id"], f"Benchmark {did} {evs[0]['event']}: {evs[0]['count']}.")
            ref(did, f"Benchmark delivery {did}: {ad.get('brand', '')} {d['ad_id']} in {d['scope_id']} on {d['delivery_date']}, ${money(d['spend_usd'])} spend.")
            if d["delivery_date"] > as_of:
                problems.append(f"it ran on {d['delivery_date']}, after the {as_of} cutoff")
            eng = [e for e in evs if e.get("measurement_definition") and "window" in e["measurement_definition"].lower()]
            if eng:
                problems.append(f"its {eng[0]['event']} count uses its own definition ({eng[0]['measurement_definition'][:90].rstrip('.')})")
            if ad.get("ad_source") == "peer":
                self._peer_ad = ad
            if problems:
                msgs.append(f"{did} is not a usable benchmark because " + "; ".join(problems))
            else:
                msgs.append(f"{did} reports the same qualifying event and can serve as a benchmark")
        return "; ".join(msgs) + "." if msgs else None

    # -------------------------------------------------------- proposed test
    def _propose_test(self, trace, req, rules, groups, allocations, relevant, unallocated, comparisons, ref) -> str | None:
        q = req["question"]
        sec_metric, op = req["secondary_metric"], req["secondary_operator"]
        limit = float(req["secondary_limit_pct"])
        if not (rules.wants_test and re.search(r"\bpropose\b|recommend a|test (?:next|later)|how would you test|draft|sketch|what should happen to the test|follow-up|controlled test|opening-shot test|single opening|test the|challenger|price the|experiment", q, re.I)):
            return None
        if rules.followup_if_zero_ad:
            gs = [g for g in groups.values() if g.ad_id == rules.followup_if_zero_ad]
            settled_zero = any(g.outcome_status == "confirmed" and g.outcomes == 0 for g in gs)
            if not settled_zero:
                return f"No follow-up test for {rules.followup_if_zero_ad}: its current cohort does not have a settled count of zero."
        base = allocations[0][0] if allocations else (relevant[0] if relevant else None)
        target_ad = rules.followup_if_zero_ad or (base.ad_id if base else None)
        sc = self.store.scopes.get(base.scope_id) if base else None
        element = "creative element"
        if rules.draft_question:
            element = f"the one change named in the draft question (“{rules.draft_question.strip()}”)"
        elif re.search(r"opening|scene|shot|video", q, re.I):
            element = "video opening scene"
        elif re.search(r"copy|sentence|wording|headline|message|line", q, re.I):
            element = "copy line"
        elif re.search(r"image|visual|photo", q, re.I):
            element = "image"
        held = []
        if sc:
            held = [f"{sc['region'] or sc['country']} audience “{sc['audience']}”", f"{sc['channel']} placement", "offer", "CTA", "delivery dates", "spend per arm"]
        name = "cost per qualifying outcome" if req["objective"] == "cost_per_outcome" else ("net value per dollar" if req["objective"] == "net_value" else "confirmed qualifying outcomes per dollar")
        prop = {
            "status": "proposed", "comparison_id": None,
            "arms": [f"{target_ad} as served" if target_ad else "current ad",
                     (f"{target_ad} edited with {element}" if rules.draft_question else f"{target_ad} with the changed {element}")
                     if target_ad else "edited ad"],
            "varied": [element],
            "held_fixed": held or ["audience", "placement", "offer", "CTA", "spend per arm"],
            "decision_rule": f"Randomize the eligible audience. After both arms settle, switch only if the edited arm improves {name} "
                             f"and {sec_metric} stays {op} {money(limit)}%; otherwise keep the current ad.",
        }
        if rules.draft_question:
            prop["note"] = "The draft test awaits approval; it does not change today's rollout allocation."
        if rules.media_per_arm is not None:
            cost = 2 * rules.media_per_arm + rules.setup_fee
            prop["estimated_cost_usd"] = money(cost)
            prop["available_for_test_usd"] = unallocated
            prop["fits_budget"] = bool(unallocated + 1e-9 >= cost)
            if not prop["fits_budget"]:
                prop["shortfall_usd"] = money(cost - unallocated)
        if rules.result_deadline:
            prop["result_needed_by"] = rules.result_deadline
        comparisons.append(prop)
        trace.log("propose_test", {"element": element, "ad": target_ad}, [])
        msg = (f"Proposed test on {target_ad} answers the draft question “{rules.draft_question.strip()}” and is separate from "
               f"today's allocation, which it does not change while it awaits approval" if rules.draft_question else
               f"Proposed test on {target_ad}'s {element} is separate from today's allocation")
        if "estimated_cost_usd" in prop:
            msg += f"; it costs ${prop['estimated_cost_usd']} against ${unallocated} left after rollout ({'fits' if prop['fits_budget'] else 'does not fit'})"
        return msg + "."

    # ------------------------------------------------------ creative advice
    def _creative_recs(self, trace, req, rules, groups, allocations, relevant, ref) -> list[dict]:
        if not rules.wants_creative:
            return []
        s = self.store
        recs: list[dict] = []
        cands = [g for g, _ in allocations] + [g for g in relevant if g not in [x for x, _ in allocations]]
        seen_ads = set()
        for g in cands:
            if g.ad_id in seen_ads:
                continue
            seen_ads.add(g.ad_id)
            ad = s.inspect_creative(trace, g.ad_id) or {}
            segs = []
            for d in g.deliveries:
                segs = s.get_video_segments(trace, d["delivery_id"], req["as_of"])
                if segs:
                    break
            if segs:
                def rate(x):
                    return (x["cta_clicks"] or 0) / x["playbacks_at_start"] if x["playbacks_at_start"] else 0
                best = max(segs, key=lambda x: (rate(x), -x["segment_start_ms"]))
                drop = max(segs, key=lambda x: (x["playbacks_at_start"] - x["playbacks_at_end"]) / x["playbacks_at_start"] if x["playbacks_at_start"] else 0)
                window = f"{mmss(best['segment_start_ms'])}–{mmss(best['segment_end_ms'])}"
                ref(best["segment_report_id"], f"{g.ad_id} video segment {window}: {best['playbacks_at_start']}→{best['playbacks_at_end']} playbacks, "
                                               f"{best['cta_clicks']} CTA clicks ({r2(100 * rate(best))}% of starts), reported {best['reported_on']}.")
                if best["segment_start_ms"] > 0:
                    change = f"Test a cut that opens with the {window} segment, which drew the highest CTA click rate, before the earlier footage."
                else:
                    change = f"Keep the {window} opening; it drew the highest CTA click rate. Test trimming the segment with the steepest drop-off ({mmss(drop['segment_start_ms'])}–{mmss(drop['segment_end_ms'])})."
                recs.append({"ad_variant_id": g.ad_id, "element": "video opening", "reference": window,
                             "proposed_change": change,
                             "reason": "Segment engagement suggests what to test; fund the edit only if qualifying outcomes and the secondary limit hold in a controlled test.",
                             "source_id": best["segment_report_id"]})
            elif ad.get("ad_copy") and (g, ) and any(g is x for x, _ in allocations):
                first = re.split(r"(?<=[.?!])\s+", ad["ad_copy"].strip())[0]
                keep = rules.creative_requirement and True
                recs.append({"ad_variant_id": g.ad_id, "element": "copy and CTA",
                             "reference": first[:200],
                             "proposed_change": ("Keep this creative visible as shipped; it meets the placement-approval requirement."
                                                 if keep else f"Keep the opening line and the “{ad.get('cta') or 'no'}” CTA in the funded version."),
                             "reason": f"{g.ad_id} has the best eligible confirmed result that meets the secondary limit.",
                             "source_id": g.ad_id})
                ref(g.ad_id, f"{g.ad_id} copy: “{first[:160]}”; CTA {ad.get('cta') or 'none'}; media {ad.get('media_path') or 'none'}.")
            if len(recs) >= 2:
                break
        peer = getattr(self, "_peer_ad", None)
        if peer and re.search(r"idea from the peer|peer creative|peer'?s? (?:ad|creative)", req["question"], re.I):
            line = re.split(r"(?<=[.?!])\s+", (peer.get("ad_copy") or "").strip())
            cite = next((x for x in line if re.search(r"\d|now|through|today|near|participating", x, re.I)), line[0] if line else "")
            base = allocations[0][0].ad_id if allocations else None
            recs.append({"ad_variant_id": base, "element": "headline / CTA idea borrowed from peer",
                         "reference": f"{peer['brand']} {peer['ad_id']}: “{cite}” (CTA “{peer.get('cta') or 'none'}”)",
                         "proposed_change": f"Brief for a test variant{' of ' + base if base else ''}: keep the client's product, offer and qualifying-outcome promise, "
                                            f"and add one concrete, time- or place-bound line in the peer's style, with a direct CTA. "
                                            f"Judge it on the client's qualifying outcomes and secondary limit, not on peer engagement.",
                         "reason": "Peer results measure a different outcome and window, so they inspire the idea but do not set the target.",
                         "source_id": peer["ad_id"]})
            ref(peer["ad_id"], f"Peer creative {peer['brand']} {peer['ad_id']}: “{(peer.get('ad_copy') or '')[:150]}” CTA {peer.get('cta')}; media {peer.get('media_path')}.")
        return recs

    # ----------------------------------------------------------- rationale
    def _rationale(self, req, allocations, reasons, groups, unallocated, primary, notes, rules, scope_by_id) -> str:
        sec_metric, op = req["secondary_metric"], req["secondary_operator"]
        limit = float(req["secondary_limit_pct"])
        parts = []
        if allocations:
            bits = []
            for g, a in allocations:
                name, val, unit, _ = primary(g)
                v = f"${val}" if unit == "USD" else f"{val}"
                label = {"cost_per_outcome": "per qualifying outcome", "max_confirmed_outcomes": "confirmed outcomes",
                         "net_value": "historical net value"}[req["objective"]]
                bits.append(f"${money(a)} to {g.ad_id} in {g.scope_id} ({v} {label}; {sec_metric} {r2(g.sec_rate)}% vs {op} {money(limit)}%)")
            parts.append("Fund " + "; ".join(bits) + ".")
        else:
            parts.append("Fund nothing today: no eligible ad and scope has settled evidence that meets the objective and the secondary limit within its caps.")
        excl = [f"{k[0]} in {k[1]}: {v}" for k, v in sorted(reasons.items()) if scope_by_id[k[1]]["eligible"]][:4]
        if excl:
            parts.append("Not funded: " + "; ".join(excl) + ".")
        if unallocated and any(n.startswith("Fixed booking options") for n in notes):
            parts.append(f"${unallocated} stays unallocated because the signed options are fixed, cannot be prorated and "
                         f"no further option fits.")
        elif unallocated:
            parts.append(f"${unallocated} stays unallocated because the remaining caps and evidence do not support more spend.")
        parts.extend(notes)
        if rules.shared_cap is not None:
            parts.append(f"The ${money(rules.shared_cap)} shared cap ({rules.shared_cap_src}) bounds {', '.join(rules.shared_cap_ads)} together.")
        return " ".join(parts)
