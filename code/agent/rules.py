"""Deterministic parsing of request-level rules stated in the question text.

Each extractor is a narrow regex over phrasing the request set actually uses.
Anything not matched falls back to the generic planner behaviour.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

STOP = {"and", "or", "the", "a", "an", "with", "to", "of", "for", "in", "use", "creative", "copy", "wording",
        "message", "visual", "guide", "no", "without", "only", "first", "its", "that"}


@dataclass
class Rules:
    min_outcomes: int | None = None
    shared_cap_ads: list[str] = field(default_factory=list)
    shared_cap: float | None = None
    shared_cap_src: str | None = None
    creative_requirement: str | None = None
    block_mode: bool = False
    single_choice: bool = False
    reference_delivery: str | None = None
    followup_if_zero_ad: str | None = None
    draft_question: str | None = None
    media_per_arm: float | None = None
    setup_fee: float = 0.0
    result_deadline: str | None = None
    wants_test: bool = False
    wants_creative: bool = False
    unit_values: dict[str, float] = field(default_factory=dict)
    peer_brands: list[str] = field(default_factory=list)
    defer_pending_audit: bool = False


MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def _date_from_words(text: str, year: str) -> str | None:
    m = re.search(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2})\b", text)
    if not m:
        return None
    return f"{year}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"


def parse(q: str, as_of: str, peer_brands: set[str]) -> Rules:
    r = Rules()
    m = re.search(r"at least (\d+) confirmed outcomes", q)
    if m:
        r.min_outcomes = int(m.group(1))

    m = re.search(r"shared cap covers ((?:ad_\d+(?:,\s*|\s+and\s+)?)+)\s*together", q)
    if m:
        r.shared_cap_ads = re.findall(r"ad_\d+", m.group(1))
        best = None
        for d, amt in re.findall(r"shared cap published and effective on (\d{4}-\d{2}-\d{2}) (?:was|is) \$([\d.]+)", q):
            if d <= as_of and (best is None or d > best[0]):
                best = (d, float(amt))
        if best:
            r.shared_cap, r.shared_cap_src = best[1], f"shared cap effective {best[0]}"

    m = re.search(r"Placement approval requires the shipped creative to use ([^.]+)\.", q)
    if m:
        r.creative_requirement = m.group(1).strip()

    if re.search(r"No partial|complete block|full-budget alternatives|indivisible|whole block", q, re.I):
        r.block_mode = True
    if re.search(r"at most one|Use at most one|only one (?:block|reservation)|room for one", q, re.I):
        r.single_choice = True

    m = re.search(r"Use (delivery_\d+) as the reference", q)
    if m:
        r.reference_delivery = m.group(1)

    m = re.search(r"follow-up creative test for (ad_\d+) only if the current cohort has a settled count of zero", q)
    if m:
        r.followup_if_zero_ad = m.group(1)

    m = re.search(r"draft creative question is ['‘\"“](.+?)['’\"”](?:\s|$)", q)
    if m:
        r.draft_question = m.group(1).strip()

    m = re.search(r"at least \$([\d.]+) of media per arm(?: plus a one-time \$([\d.]+) setup fee)?", q) or \
        re.search(r"\$([\d.]+) of media for each arm(?: plus a one-time \$([\d.]+) setup fee)?", q) or \
        re.search(r"\$([\d.]+)-per-arm", q)
    if m:
        r.media_per_arm = float(m.group(1))
        if m.lastindex and m.lastindex >= 2 and m.group(2):
            r.setup_fee = float(m.group(2))

    m = re.search(r"(?:report|settle|result[^.]*?) by ((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2})", q)
    if m:
        r.result_deadline = _date_from_words(m.group(1), as_of[:4])
        if r.result_deadline and r.result_deadline < as_of:
            r.result_deadline = f"{int(as_of[:4]) + 1}{r.result_deadline[4:]}"

    r.wants_test = bool(re.search(r"\btest|experiment|comparison|A/B|challenger", q, re.I))
    r.wants_creative = bool(re.search(r"opening|timestamp|video|scene|creative|copy|headline|image|visible|edit|shot|wording", q, re.I))
    r.defer_pending_audit = bool(re.search(r"If the latest audit is pending, defer", q))

    for amt, ad in re.findall(r"\$(-?[\d.]+)\s+(?:per [^,.;$]*?\s+)?(?:for|on)\s+(ad_\d+)", q):
        r.unit_values[ad] = float(amt.rstrip("."))
    for b in peer_brands:
        if b and re.search(r"\b" + re.escape(b) + r"\b", q):
            r.peer_brands.append(b)
    return r


def creative_match_score(requirement: str, ad: dict) -> tuple[int, int]:
    """(positive keyword hits, negated keyword hits) of a requirement against copy + CTA + media name."""
    text = " ".join([ad.get("ad_copy") or "", ad.get("cta") or "", (ad.get("media_path") or "").replace("-", " ").replace("/", " ")]).lower()
    media = (ad.get("media_path") or "").lower()
    # negation only for space-separated "no X" / "without X"; hyphenated names such as
    # "views-without-conversions" are creative titles, not negations
    neg_terms = set(re.findall(r"(?<![-\w])(?:no|without)[ ]+(\w+)", requirement.lower()))
    req = requirement.lower().replace("-", " ")
    pos, neg = 0, 0
    for tok in re.findall(r"[a-z0-9]+", req):
        if tok in STOP or tok in neg_terms or len(tok) < 3:
            continue
        if tok == "video":
            pos += media.endswith((".mp4", ".mov", ".webm"))
            continue
        if tok in {"still", "image", "photo"}:
            pos += media.endswith((".jpg", ".jpeg", ".png", ".webp"))
            continue
        stem = tok[:5]
        pos += stem in text
    for t in neg_terms:
        neg += t[:5] in text
    return pos, neg


def contribution_from_limit(reason: str) -> tuple[float | None, bool]:
    """Signed per-outcome contribution in a limit's reason, and whether it is before incentive."""
    m = re.search(r"[Cc]ontribution (?:is )?\$([\d.]+) per qualifying", reason)
    if not m:
        return None, False
    return float(m.group(1).rstrip(".")), "before the per-order incentive" in reason or "before incentive" in reason


# ---------------------------------------------------------------- signed handoffs
BOILERPLATE = re.compile(
    r"^(Signed trafficking handoff for both trial variants in this placement|The approved package uses the delivered ad"
    r"|Apply the limit to the footage that actually played|Check the media as served|A preview master is available"
    r"|Cross-check this unit against the same placement sign-off|Preliminary slot spec superseded|Next booking proposal"
    r"|Different slot requirements after this report)", re.I)
NEG_MARK = re.compile(r"does not satisfy|cannot be used|cannot fill|do not ship|insufficient|is excluded|excluded from"
                      r"|cannot substitute|booked separately|separate placement|does not count"
                      r"|do not establish|does not establish|alone cannot|is not approved|not the accepted|not accepted"
                      r"|is not in this booking|not approved for|outside (?:the|this|its)\b", re.I)
REQ_MARK = re.compile(r"requires|needs|must|reserved for|\buses\b|\bKeep\b|cleared only|signed off only|only approved"
                      r"|is available if|is the version cleared|has cleared only|Use the|Use a\b|only if|cleared for"
                      r"|Reserve only|can safely show|\bShow the\b", re.I)
HANDOFF_STOP = STOP | {"slot", "placement", "requires", "require", "needs", "need", "must", "this", "these", "same",
                       "current", "approved", "booking", "uses", "keep", "show", "shown", "visible", "may", "carry",
                       "not", "does", "cannot", "can", "any", "its", "are", "flight", "page", "now", "is", "be",
                       "satisfy", "fill", "ship", "count", "establish", "alone", "outside", "clearance", "excluded",
                       "from", "substitute", "separately", "separate", "version", "unit", "artwork", "image",
                       "picture", "itself", "into", "before", "after", "while", "which", "exact", "explicitly",
                       "only", "cleared", "signed", "partner", "inventory", "available", "actual", "shows", "comparison",
                       "asset", "window", "playback", "screen", "visibly", "booked", "version", "for", "with", "the", "and"}


def is_handoff(reason: str) -> bool:
    return bool(re.search(r"Signed trafficking handoff|placement sign-off|signed handoff", reason or "", re.I))


def handoff_requirement(reason: str, force: bool = False) -> tuple[list[str], list[str]] | None:
    """Positive and negative requirement sentences of a signed creative handoff, if any."""
    sents = [x.strip() for x in re.split(r"(?<=\.)\s+", reason or "") if x.strip()]
    body = [x for x in sents if not BOILERPLATE.search(x)]
    if not body or not any(REQ_MARK.search(x) or NEG_MARK.search(x) for x in body):
        return None
    if not force and not re.search(r"handoff|sign-off|slot|artwork|caption|footage|creative|image|copy|wrapper|shot|card|shoe|SKU",
                     reason, re.I):
        return None
    neg = [x for x in body if NEG_MARK.search(x)]
    pos = [x for x in body if x not in neg]
    return pos, neg


def body_language(copy: str) -> str:
    if re.search(r"[ఀ-౿]", copy or ""):
        return "Telugu"
    if re.search(r"[ऀ-ॿ]", copy or ""):
        return "Marathi/Hindi (Devanagari)"
    if re.search(r"[áéíóúñ¿¡]", copy or "") and re.search(r"\b(el|la|los|las|tu|para|con)\b", copy or "", re.I):
        return "Spanish"
    return "English"


def _prefixes(text: str) -> set[str]:
    return {t[:5] for t in re.findall(r"[a-z0-9]+", text.lower().replace("-", " ")) if len(t) >= 3}


def handoff_score(pos: list[str], neg: list[str], description: str) -> int:
    have = _prefixes(description)
    score = 0
    for sents, sign in ((pos, 1), (neg, -1)):
        for s in sents:
            for tok in set(re.findall(r"[a-z0-9]+", s.lower().replace("-", " "))):
                if len(tok) < 3 or tok in HANDOFF_STOP:
                    continue
                if tok[:5] in have:
                    score += sign
    return score


# ------------------------------------------------------- fixed booking options
def parse_fixed_options(q: str) -> dict | None:
    """Signed media plans that sell fixed, non-proratable booking options with projected counts."""
    if not re.search(r"fixed booking options", q, re.I):
        return None
    opts = []
    for m in re.finditer(r"([A-Z][\w -]*?): spend \$(\d+(?:\.\d+)?) on (ad_\d+) in ([A-Z][\w ]*?) for (\d+) qualifying \w+ "
                         r"from (\d+) installs with (\d+) expected uninstalls?", q):
        opts.append({"name": m.group(1).strip(), "bundle": False,
                     "legs": [{"ad": m.group(3), "market": m.group(4).strip(), "spend": float(m.group(2)),
                               "outcomes": int(m.group(5)), "installs": int(m.group(6)), "uninstalls": int(m.group(7))}]})
    mb = re.search(r"([A-Z][\w -]*?bundle): spend \$(\d+(?:\.\d+)?) on ([A-Z]\w*) (ad_\d+) for (\d+) qualifying \w+ and "
                   r"\$(\d+(?:\.\d+)?) on ([A-Z]\w*) (ad_\d+) for (\d+)\. The bundle projects (\d+) uninstalls? from (\d+) \w+ "
                   r"installs and (\d+) from (\d+) \w+ installs", q)
    if mb:
        opts.append({"name": mb.group(1).strip(), "bundle": True, "legs": [
            {"ad": mb.group(4), "market": mb.group(3), "spend": float(mb.group(2)), "outcomes": int(mb.group(5)),
             "uninstalls": int(mb.group(10)), "installs": int(mb.group(11))},
            {"ad": mb.group(8), "market": mb.group(7), "spend": float(mb.group(6)), "outcomes": int(mb.group(9)),
             "uninstalls": int(mb.group(12)), "installs": int(mb.group(13))}]})
    if len(opts) < 2:
        return None
    comb = re.search(r"Apply the (\d+(?:\.\d+)?)% secondary limit to the rollout using its combined", q)
    mcap = re.search(r"(\d+(?:\.\d+)?)% uninstall cap in every funded market", q)
    return {"options": opts, "bundle_overlaps": bool(re.search(r"bundle overlaps both standalone", q)),
            "combined_limit": float(comb.group(1)) if comb else None,
            "market_cap": float(mcap.group(1)) if mcap else None}
