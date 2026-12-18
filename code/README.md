# Campaign allocation agent — HackerRank Orchestrate December 2026

A deterministic, tool-using agent that answers each marketing request in
`dataset/marketing_requests.csv` with an evidence-backed campaign plan. It decides
which ads to fund, in which eligible scopes, and how much to spend, and it writes
`output.csv` in the published 8-column contract. An independent evaluator reviews
every case and writes `evaluation/evaluation.md`.

## Setup

- Python 3.9 or newer. **Standard library only**; there are no third-party dependencies
  (`requirements.txt` is intentionally empty) and no API keys or `.env` file.
- The supplied `dataset/` folder sits beside `code/` (the repository layout), or pass `--dataset`.

## Reproduce

From the repository root:

```bash
python3 code/main.py                           # writes output.csv, code/traces/agent_traces.jsonl, code/evaluation/usage_report.md
python3 code/evaluation/main.py --samples      # writes code/evaluation/evaluation.md (also calibrates on the 37 worked samples)
```

From an extracted `code.zip` (its root is this folder), either extract it into `code/` beside `dataset/` and use
the commands above, or point it at the data explicitly:

```bash
python3 main.py --dataset /path/to/dataset --out /path/to/output.csv
python3 evaluation/main.py --dataset /path/to/dataset --output /path/to/output.csv --samples
```

Optional flags: `--dataset`, `--requests`, `--out` and `--traces` on `main.py`. Use them, for example,
to run the sample requests: `python3 code/main.py --requests dataset/sample_marketing_requests.csv --out /tmp/sample.csv`.
The full run takes well under a second.

## How the agent works

```
request ─► parse request rules ─► retrieve brief + case scopes ─► per scope: deliveries ≤ as_of
        ─► per delivery: latest outcome / secondary snapshot published ≤ as_of ─► pool per (ad, scope)
        ─► ad limits (visible ≤ as_of, effective by the decision deadline) ─► feasibility gates
        ─► allocation (greedy by objective, or one indivisible block) ─► A/B analysis, benchmarks,
           proposed test, creative advice ─► evidence refs + rationale ─► output row + trace
```

- `agent/store.py`: the **tools**: `get_brief`, `get_case_scopes`, `query_deliveries`, `get_outcome`,
  `get_secondary`, `get_ad_limits`, `get_ab_tests`, `get_video_segments`, `inspect_creative` and
  `describe_served_creative`.
  Every tool enforces the `as_of` cutoff and logs its arguments, the record IDs it returned and the
  post-cutoff records it ignored to a per-case trace (`code/traces/agent_traces.jsonl`).
- `agent/rules.py`: narrow parsers for request-level rules stated in the question text. These cover
  minimum confirmed outcomes, shared caps across ads (with dated revisions), placement-approval
  creative requirements, indivisible or full-budget blocks, reference or peer benchmark deliveries,
  conditional follow-up tests, draft test questions, test pricing (media per arm plus setup fee),
  result deadlines and signed per-unit contributions.
- `agent/planner.py`: metric reconstruction, constraints, allocation and rendering.
- `agent/media_annotations.json`: a cached description of what each relevant image, gallery card or
  video window visibly shows (see *Media checks* below). The scored run reads it through the
  `describe_served_creative` tool and never calls a model.

### Key decision rules

- **Cutoff:** use only deliveries dated on or before `as_of`, and for each delivery the latest outcome or
  secondary snapshot published on or before `as_of`. This way a later "signed review replacing the
  cumulative snapshot" is used only when it was visible. Post-cutoff records are ignored and logged.
- **Qualifying outcome:** counts come only from the request's exact `success_event`. Funnel events,
  deck-credited or dashboard placeholder events are never used as outcomes.
- **Pending, unavailable and zero:** a snapshot with `count`/`numerator` = NULL and a `settles_on` date is
  `pending` (value `null`, with the expected date). A missing report or zero denominator is `unavailable`.
  A settled 0 is reported as `0`. Pending and unavailable options are never funded. The rationale says
  whether a pending result settles before or after the decision deadline.
- **Secondary limit:** the rate is numerator over denominator from the same delivery cohort. A pair is fundable
  only when this is settled and passes the request's operator and limit.
- **Eligibility and caps:** fund only `eligible = 1` scopes of the case and the client's own `campaign` ads.
  Scope cap, the latest applicable ad limit (`remaining_capacity` is converted to dollars at the pair's
  historical cost per outcome unless the quote already includes capacity), shared caps and the budget all
  bind at once. Scopes with no scope cap are funded only through an explicit ad limit or quote.
- **Objective:** `cost_per_outcome` ranks by spend ÷ outcomes, `max_confirmed_outcomes` by outcomes per
  dollar, and `net_value` by (outcomes × signed contribution − spend) ÷ spend. Signed contribution comes from
  the request text, the signed limit terms or `outcome_value_usd`, less `incentive_cost_usd`. Funds go
  greedily to the best pair first, and leftover scope room passes to the next passing ad.
- **Blocks:** when the request or the signed quote says the booking is indivisible or full-budget, at most one
  complete block is booked at its quoted price. Projected outcomes are price ÷ historical cost per outcome,
  rounded down. Net value must be positive. Unused budget stays unallocated.
- **Creative requirement:** when placement approval requires a specific creative, each candidate's copy, CTA
  and media name are scored against the requirement (negations such as "no checklist" count against an ad).
  Only the best-matching ads remain fundable.

- **Signed creative handoffs (media checks):** about 45 requests reserve a placement for a specific
  visual, for example "the forward-facing outdoor footage", "a legible Salted Caramel Creme wrapper in the
  opening second", "send no attached image or video" or "a maximum 4-second video slot". Copy and CTA are
  often identical across the variants, so the decision depends on what actually played. For each candidate
  the agent builds a description of the creative as served: body copy, its language, CTA, format (single
  image, swipe gallery, video or caption only), the played window from `video_segment_metrics` and the cached
  annotations that overlap that window. It then scores the description against the current limit's positive
  sentences ("requires…", "cleared only if…") and negative sentences ("cannot substitute", "is outside this
  booking"). Hard rules come first: a played window longer than a maximum slot, media on a caption-only
  placement, or a cleared crop the delivered artwork did not use. Among the remaining ads, the clear best
  match stays fundable and any lower-scoring ad is excluded. A tie excludes nothing. The rationale, evidence
  refs and a "preserve" creative recommendation state what the funded version shows and at which timestamp.

### Media checks: how the annotations were made

The dataset's requirements refer to visual content (framing, legibility, on-screen text, colors, a cast
opening) that cannot be recovered from SQL or file names. During development the coding agent (Claude Opus 5.5
in Claude Code) extracted frames with AVFoundation inside each played window that `video_segment_metrics`
reports, viewed them and the still images, and wrote a neutral description of what is visible. These are the
`media_annotations.json` entries, which name no case and no decision. That one-time multimodal step is
recorded in the development transcript. The scored run is deterministic and only looks the descriptions up.
All 44 affected cases were checked by hand against the frames, including three where the correct answer is to
fund nothing. A new dataset would need its media annotated the same way, or a vision model call at that step.

### How comparisons are used

- **Completed A/B tests** (`ab_tests.sqlite`, reported by `as_of`) that touch the case's deliveries are
  reconstructed arm by arm from the arm's own delivery records. The analysis reports spend, outcomes,
  cost per outcome, secondary counts and rate, and whether each arm passes the limit, with pending arms
  flagged. Credit goes to a single element only when assignment was randomized, both arms ran in the same
  scope, the served creatives differ in exactly one of copy, CTA or media, and the test record flags no
  extra difference. Otherwise the finding compares the full ads.
- **Proposed tests** are kept separate from today's allocation (`status: proposed`, null ID). Each states
  its arms, the varied element, what is held fixed, and a decision rule on both metrics. When the request
  prices the test, the proposal includes `estimated_cost_usd` (both arms plus fees), `available_for_test_usd`
  (budget left after rollout) and `fits_budget`. `unallocated_budget_usd` is always computed from the
  rollout allocations alone.
- **Benchmarks:** a reference or peer delivery is judged usable only if it reports the client's
  qualifying event, belongs to the client's eligible scopes and uses a comparable measurement window.
  Otherwise it is rejected with the reason and only inspires a creative idea.
- **Creative advice:** for video ads, segment engagement (`video_segment_metrics.sqlite`) points to the
  window with the highest CTA rate, cited with its timestamp bounds. For copy, the exact line is quoted.

## How the evaluator reviews decisions

`evaluation/main.py` does not import the planner. It recomputes everything from the raw SQLite files
with its own queries and gives each scored case a PASS, PASS_WITH_WARNINGS or FAIL verdict:

- **Evidence:** every cited record exists, belongs to the case and was published by `as_of`, and the
  agent trace shows no post-cutoff retrieval.
- **Reasoning:** reported spend, outcomes, cost per outcome, secondary rates and `meets_limit` match the
  recomputation, and pending values are `null`. Analyzed comparisons match the recorded arms and cutoff.
  Proposed tests have a null ID, a decision rule and consistent cost and fit arithmetic.
- **Decision:** allocations use eligible case scopes and campaign ads, respect scope caps, ad limits and
  the budget, reconcile `unallocated_budget_usd`, and fund only settled pairs that pass the secondary
  limit. A warning flags when the lowest-cost passing option is unfunded; this is expected when a request
  rule, such as a creative requirement or a block, overrides it.
- **Calibration:** with `--samples`, the agent is also run on the 37 sample requests and compared with the
  worked plans (allocation exact match and metric agreement).

## Reproducibility, cost and nondeterminism

The scored run makes **no model calls**, so it costs nothing. Its output is fully deterministic: the same
inputs give a byte-identical `output.csv`. The usage report records its SHA-256. The only run-to-run
difference is the timestamp in `usage_report.md`. The trade-off is that the agent understands only the
request phrasings its rule parsers cover. Unmatched phrasing falls back to the generic evidence,
constraint and objective logic. The media descriptions are fixed development-time inputs (see *Media
checks*), not runtime model output.

Fixed booking options: when a signed media plan in the question text sells fixed, non-proratable options
(standalone buys and an overlapping bundle with projected orders, installs and uninstalls), the agent
enumerates every allowed combination. It checks the scope and ad caps, the budget, the combined projected
secondary rate and any per-market cap, then books the feasible combination with the most projected orders.
Every option and why it was rejected is listed in the rationale.
