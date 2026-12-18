# HackerRank Orchestrate — December 2026
## Knowledge Transfer Record · Campaign Intelligence Agent

**Record status:** Current handoff / living document  
**Repository:** https://github.com/pj-25/hackerrank-orchestrate-december26 (Forked).
**Challenge:** https://www.hackerrank.com/contests/hackerrank-orchestrate-december26/challenges/are-the-campaigns-working  
**Working objective:** Maximise the chance of a strong hackathon result while compounding product-engineering and agentic-systems learning into Chitváài.
**Source**: Pre-hackathon preparation chat from ChatGPT

---

## 1. Executive summary

The December 2026 Orchestrate challenge is **“Are the Campaigns Working?”** It is an agentic marketing-campaign planning and evaluation problem. It is **not** the earlier voice-agent / Gemini challenge theme. The solution must make evidence-grounded recommendations about which ads to fund, where to run them and how much to allocate across 500 scored marketing requests covering 30 client campaigns.

Each request has a decision cutoff (`as_of`), deadline, budget, primary objective, qualifying outcome and secondary metric constraint. The agent must reconstruct what was knowable at the cutoff, use the relevant local campaign evidence, respect eligibility and spending constraints, and generate a structured campaign plan. It must also propose or interpret creative comparisons where relevant and explain its evidence.

The challenge explicitly requires both:
1. A runnable agent that generates `output.csv` for all 500 scored requests.
2. An evaluator that reviews retrieval, reasoning and decisions, with one verdict per scored case.

The official submission has three separate artifacts: `code.zip`, `output.csv`, and `chat_transcript.zip`. The full-run token and cost report, agent traces, and append-only development log are explicit deliverables. These are not optional polish.

**Strategic recommendation:** Build a deterministic, reproducible Python core for data access, temporal filtering, metric reconstruction, constraint checking, allocation and CSV validation. Use an LLM selectively for interpreting ambiguous request language, evidence synthesis, creative reasoning and concise rationale. Do not commit to LangChain + Claude SDK + TypeScript as the core architecture until the official execution and scoring interface is verified to support it. The checked-in Python starter `code/main.py` is currently empty, and the official README documents `python3 code/main.py` as the starter execution path.

---

## 2. Strategic intent and expected compounding returns

### Primary objective

Win or place as strongly as possible in the Orchestrate challenge through a high-quality, well-evidenced, reproducible agent and a strong technical interview.

### Secondary returns

1. **Product engineering:** Practise rapid problem framing, agent design, deterministic systems, evaluation, multimodal evidence handling and delivery under a fixed deadline.
2. **Google interview preparation:** Build practical understanding of marketing/ad campaign analytics, measurement, attribution, constraints and decision systems. This is transferable preparation, not a claim of inside knowledge of Google's interview process.
3. **Chitváài × OCCE:** Reuse validated agent-engineering patterns, evaluation harnesses, tool boundaries, evidence/provenance models and contributor workflows in future Chitváài/OCCE agents.
4. **Marketing capability:** Learn campaign planning and performance measurement concepts relevant to future Chitváài growth and contributor acquisition. Any use of advertising credits or campaigns is a future opportunity, not a guaranteed hackathon benefit.
5. **Professional growth:** Create defensible evidence of engineering judgement, AI-assisted execution and ownership that can support future portfolio and career opportunities.
6. **Network and recognition:** Use the hackathon to meet builders and create opportunities. Winning, prize access and recognition are goals, not guaranteed outcomes.

### Operating philosophy

- Optimise for winning, learning and future growth together.
- Be practically, fearlessly and exceptionally authentic.
- Use first-principles reasoning; verify assumptions against the repo and rules.
- Keep scope focused on the scored problem.
- Think deeply, execute simply.
- Prefer measured evidence over plausible narratives.
- Work quickly without rushing or skipping validation.
- Preserve learnings so later work compounds rather than restarts.

---

## 3. Work completed before this handoff

### User-reported actions

1. Strengthened Hackathon Participation Intent
2. Read and understood the hackathon requirements and problem statement.
3. Forked the official repository and cloned the fork locally.
4. Created additional local working folders:
   - `foundation/` — motive, objectives, strategy, base instructions and KPIs.
   - `engspace/` — codebase, development specification and design/develop/test/iterate/evaluate assets.
   - `deliverables/` — final submission outputs.
5. Identified the problem as marketing-agency campaign business intelligence / campaign allocation.
6. Proposed an initial stack and a staged, intent-driven engineering process.

### Independently verified repository state

The GitHub connector confirmed:

- Fork: `pj-25/hackerrank-orchestrate-december26`.
- Parent: `interviewstreet/hackerrank-orchestrate-december26`.
- Default branch: `main`.
- Repository is public and the authenticated account has admin/push access.
- The checked-in `code/main.py` is present but empty (0 bytes) at the time of inspection.
- The repository contains the official starter files, problem statement, sample data, scored requests, campaign briefs, SQLite databases, media directory and output schema guide.

The local-only `foundation/`, `engspace/`, and `deliverables/` directories were reported by the user but were not confirmed in the GitHub default-branch tree during this review.

### Official repository documents inspected

- `problem_statement.md`
- `AGENTS.md`
- `README.md`
- `SUBMISSION.md`
- `agent_trace_instructions.md`
- `dataset/output_json.md`
- `dataset/sample_marketing_requests.csv`
- `dataset/sample_output.csv`
- `dataset/marketing_requests.csv` (preview)
- A campaign brief example: `dataset/campaign_briefs/starbucks.md`

---

## 4. Actual problem statement and task boundaries

### Problem title

**Are the Campaigns Working?**

### Business scenario

A marketing agency manages 30 client campaigns. Each client has several ads and variants, a fixed budget, a desired primary result and a secondary metric limit to protect. The agent recommends which ad variants to fund, in which eligible scopes/placements, and how much to spend. It may also recommend creative changes or future tests. Unsupported spend should remain unallocated with an explanation of what evidence would change the decision.

### Required agent capabilities

- Retrieve the client brief.
- Query performance evidence across the supplied data sources.
- Inspect creative details when they can change the decision.
- Use `as_of` as the strict cutoff for evidence available to the decision.
- Compare delivery dimensions (market, region, language, age band, platform, placement, date, device environment) to decide where to invest.
- Compare creative tags and actual copy/image/video to decide what to keep or test.
- Follow performance from initial interaction through the client's qualifying outcome.
- Use completed A/B comparisons when relevant.
- Propose a future A/B test where more evidence would change the decision; state arms, varied element, held-fixed conditions and decision rule.
- Respect scope eligibility, scope caps, ad-specific caps and other constraints.
- Reconcile allocations with the requested budget.
- Cite evidence for material claims.

### Dataset supplied

- `dataset/marketing_requests.csv` — 500 scored requests.
- `dataset/sample_marketing_requests.csv` — 37 sample requests.
- `dataset/sample_output.csv` — 37 worked plans aligned by `case_id`.
- `dataset/output.csv` — blank header template.
- `dataset/campaign_briefs/` — 30 campaign briefs.
- `dataset/case_scopes.sqlite` — case/client markets, audiences, placements, eligibility and spend limits.
- `dataset/ad_limits.sqlite` — ad-specific spending or fulfillment limits.
- `dataset/ads.sqlite` and `dataset/media/` — ad catalog, client/peer creatives and media paths.
- `dataset/delivery_report.sqlite` — delivery segments, spend, impressions and engagement.
- `dataset/outcome_reports.sqlite` — funnel/outcome snapshots, publication dates and measurement definitions.
- `dataset/secondary_reports.sqlite` — secondary metrics, counts, denominators and review windows.
- `dataset/ab_tests.sqlite` — completed comparison designs and delivery IDs assigned to each arm.
- `dataset/video_segment_metrics.sqlite` — timestamped segment engagement for selected video deliveries.

### Required output

`output.csv` must have exactly these columns in this exact order:

```csv
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

Each JSON column must contain an array of objects. Use `[]` for an empty array, JSON `null` for pending/undefined/unavailable values where appropriate, and numeric `0` for a measured zero.

The submission instructions require exactly one output record per one of the 500 scored `case_id` values.

### Evaluator requirements

`code/evaluation/evaluation.md` must contain one verdict per scored `case_id`, reviewing:
- Whether the right evidence was retrieved from the correct scope and by the cutoff.
- Whether metric calculations are correct and definitions/denominators are respected.
- Whether creative claims follow from actual evidence.
- Whether A/B findings and proposed tests are valid, including cost/timing when specified.
- Whether the final plan meets client objective, eligibility, budget and secondary-metric constraints.

`code/evaluation/usage_report.md` must report the final full-dataset run that generated the submitted CSV: providers, model names, call counts, input/output tokens, total tokens, average tokens per request, estimated total cost and per-request cost; include per-model breakdowns if multiple models are used.

---

## 5. Important problem characteristics discovered in the samples

The sample requests and worked plans show that this is not a simple ranking problem. Examples include:

1. **Time-aware evidence:** A report expected after `as_of` must not affect today's decision, even if it later becomes available.
2. **Cohort alignment:** Spend and qualifying outcomes must come from the same eligible delivery/cohort and attribution/fulfilment window.
3. **Secondary-limit gates:** A low cost per outcome is not sufficient if the secondary metric fails the contract limit.
4. **Scope eligibility:** A city or market name alone does not prove that a specific audience/placement is currently bookable.
5. **Multiple caps:** Scope caps and ad-specific spend/fulfilment limits can bind independently.
6. **Pending vs zero vs unavailable:** These are distinct states; a missing or late count is not a measured zero.
7. **Non-additive business outcomes:** Some clients count first qualifying events per person, household, company, campaign code, fulfilled order, retained unit or other special definition. Follow each brief's qualifying event exactly.
8. **Metric direction varies:** Some requests minimise cost per outcome; others maximise confirmed outcomes, net value or another defined objective.
9. **Net economics:** Some cases provide signed contribution per qualifying outcome and incentive cost; calculate the requested net value rather than using revenue/volume as a proxy.
10. **All-or-nothing blocks:** Some placements require a complete quoted reservation block, disallow partial allocations, and ask for whole projected outcomes rounded down.
11. **Completed A/B tests:** Interpret actual assigned arms and deliveries; only attribute a creative effect to the isolated variable when other relevant factors were held fixed.
12. **Proposed tests:** Keep them separate from today's spend allocation. Include estimated costs for both arms/fees, budget remaining after rollout, and deadline feasibility when the request specifies pricing/deadlines.
13. **Creative grounding:** When creative content changes a recommendation, cite exact copy, image detail or relevant video timestamp/segment window.
14. **Peer benchmarks:** Peer performance is a benchmark only if objective, audience and measurement window are comparable.
15. **Approval and policy context:** A creative or placement may be blocked by approval status or requirements, even if historical performance looks attractive.
16. **Attribution and causal claims:** Assignment audits, cohort membership, paid receipts, rejected codes and other controls may be needed before crediting a change to a creative edit.

A naive strategy such as “choose the lowest CPA and spend the whole budget” will fail important cases.

---

## 6. Assumptions, constraints and open questions

### Verified constraints from official repository instructions

- Use the provided participant-facing inputs as given; keep them intact.
- `as_of` is the historical evidence cutoff.
- Do not hand-edit or patch individual rows of generated `output.csv`; fix the solution and rerun.
- Keep a single append-only `log.txt` beside the top-level `AGENTS.md` in the submission checkout.
- Each turn in `log.txt` needs `User Prompt`, `Agent Response Summary`, `Actions`, and `Context` sections, in that order.
- Include the actual session-start entry and then check the first-turn log entry for completeness.
- Preserve actual coding-agent traces. Export them by tool and include only relevant, reviewed, credential-scrubbed sessions.
- Keep logs, staged traces and generated submission artifacts out of version control.
- `code.zip` must contain the runnable solution, dependencies/config templates, prompts, solution README, evaluator, scored agent traces and both evaluation reports. Do not include the supplied dataset, secrets, `.env` credentials, virtual environments, caches or `node_modules`.
- `chat_transcript.zip` must contain `log.txt` and `agent-trace.zip` at its root.
- Generate all three submission artifacts and verify their contents before upload.

### User-proposed stack (not yet approved as final)

- Agentic development: Claude Code.
- Agentic framework: LangChain.
- Agentic solution: Claude SDK.
- Deterministic programming: TypeScript ecosystem.
- Package manager: pnpm.
- Engineering practice: intent-driven development.
- Versioning: GitHub.

### Recommended stack decision

**Recommended initial implementation:** Python for the executable solution, deterministic data processing, evaluator and CSV generation. The official starter file and README already establish Python as the default documented execution route. Use the standard library/SQLite and a small, explicit dependency set unless repository inspection identifies a concrete need for more.

**LLM usage:** Select one model provider/model only after checking the actual challenge environment, availability, latency/cost and model access. Keep the LLM behind a small adapter. Use deterministic code for joins, temporal filtering, aggregations, constraint checks, allocation arithmetic, output schema and validation. Use the model for interpreting natural-language questions, summarising/grounding evidence, qualitative creative inspection and rationale. Avoid requiring Claude SDK as a runtime dependency unless challenge rules explicitly permit and the evaluator can reliably access it.

**LangChain:** Defer unless it materially simplifies a required integration. It adds abstraction and dependency surface; a narrow tool interface may be easier to test and explain.

**TypeScript/pnpm:** Do not force them into the main solution. They can be useful for a separate interface or later reusable Chitváài engineering asset, but the scored task is a batch data/agent pipeline with a Python starter. A second language risks slowing delivery and complicating packaging.

**Claude Code:** Strong choice as the development harness. The development agent should follow official `AGENTS.md` and produce genuine traces. Keep the final submitted agent independent of the coding assistant's private workspace.

### Open questions requiring local inspection before final specification

- Exact table schemas, primary/foreign keys, timestamps and report status fields in every SQLite database.
- Exact contents of the 30 campaign briefs, including differing qualifying-event and metric definitions.
- Full `output_json.md` examples and any fields beyond the examples already reviewed.
- Default agent instructions and any hidden runtime/tool assumptions beyond the checked-in `AGENTS.md`.
- Whether evaluation environment allows outbound model API calls, what credentials/runtime are supplied, and whether model calls are expected or optional.
- Exact contest deadline and interview deadline from the live challenge page at submission time; do not infer from an earlier event recap.
- Exact local repository working tree status and whether the reported `foundation/`, `engspace/`, `deliverables/` are untracked/local-only.

---

## 7. Proposed intent-driven architecture

### Guiding design

**Interpret intent → retrieve evidence → reconstruct metrics → enforce constraints → optimise allocation → explain with citations → evaluate.**

### Suggested components

1. **Input loader**
   - Read scored/sample requests, briefs and SQLite databases.
   - Validate required files, schemas and IDs.
2. **Intent/spec parser**
   - Convert the request and brief into a typed case specification: objective, qualifying event, cutoff, primary metric, secondary metric/operator/limit, budget, deadline, special rules, required comparisons/tests.
   - Use deterministic parsing where possible; use the LLM for ambiguous natural-language instructions, returning a validated structured object.
3. **Evidence retrieval layer**
   - Query only relevant campaign, case scope, ad, delivery, outcome, secondary, limit, comparison and creative records.
   - Preserve source IDs and provenance.
   - Apply `as_of` consistently to evidence publication/availability and observation windows.
4. **Metric reconstruction layer**
   - Calculate same-cohort spend/outcome ratios, count-based rates, settled/pending states, projections and net value.
   - Keep raw numerator, denominator, window, spend and source references internally for auditability.
5. **Eligibility and constraint engine**
   - Enforce approved creative/placement, audience/market eligibility, scope caps, ad limits, secondary thresholds, booking rules, whole-block requirements and budget.
   - Never fund an option with a known failed secondary constraint unless request explicitly specifies another interpretation.
   - Treat pending/unknown evidence distinctly; apply conservative rules based on request/brief and document uncertainty.
6. **Allocation engine**
   - Choose allocations under objective-specific rules: minimise cost per outcome, maximise confirmed outcomes, or maximise net value.
   - Support per-market caps, all-or-nothing blocks, minimum evidence thresholds, reserve/unallocated budget and request-specific rules.
   - Do not equate full budget utilisation with optimality.
7. **Creative and comparison reasoning**
   - Inspect ad copy/tags and media only when it can alter the recommendation.
   - Use video segment metrics to select candidate timestamps, then inspect relevant source media if needed.
   - Distinguish observed test results from proposed future experiments.
   - Guard against causal attribution when several variables changed or assignment/approval evidence is incomplete.
8. **Plan serializer**
   - Emit the exact 8-column CSV contract with compact valid JSON arrays.
   - Maintain consistent identifiers and evidence references.
9. **Deterministic validator / evaluator**
   - Validate output coverage, JSON shape, types, arithmetic, budget reconciliation, eligibility, limit checks, cutoff, citations and rationale/evidence consistency.
   - Produce one verdict per scored `case_id` and aggregate error categories.
10. **Usage and provenance instrumentation**
    - Record model/provider/version, calls, token counts, retries, cost inputs, prompt/context size and per-case usage for the final full run.
    - Make it possible to reproduce the exact run and explain nondeterminism.

### Architecture principle

Keep the system modular, but do not over-engineer it into multiple autonomous agents without evidence. A single orchestrated pipeline with specialised deterministic modules and narrowly scoped model calls is likely easier to test, reason about and defend in the interview.

---

## 8. Technical requirements to define

### Functional requirements

- Produce one plan for every scored request.
- Resolve each request to the correct campaign brief and case scopes.
- Respect the evidence cutoff and measurement windows.
- Reconstruct objective-specific primary metrics and secondary constraints.
- Retrieve and cite the relevant source records.
- Check scope eligibility and ad/scope limits.
- Produce sensible allocation and unallocated-budget calculations.
- Analyse completed comparisons when relevant.
- Propose valid follow-up tests when evidence is insufficient and the request calls for one.
- Inspect creative details for creative-dependent decisions.
- Explain pending/unavailable/partial evidence honestly.
- Generate evaluation verdicts and usage report for the same final run as `output.csv`.

### Non-functional requirements

- Reproducible from a clean checkout with documented commands.
- Deterministic where decisions are arithmetic or rule-based.
- Bounded and auditable LLM usage.
- Strict schema validation and robust error handling.
- No secrets in repository or archives.
- Efficient processing of 500 requests and local SQLite data.
- Useful logs and per-case traces for debugging.
- No hand-edits to generated output.
- Packaging and clean-environment extraction test.

### Deterministic vs non-deterministic responsibilities

**Deterministic:** CSV parsing, joins, filters, date cutoffs, metric math, denominator selection, cap checks, budget arithmetic, allocation legality, JSON serialization, schema/coverage validation and evaluator checks.

**Potentially non-deterministic:** Free-text interpretation where request rules are ambiguous, multimodal creative interpretation, synthesis and rationale generation. Constrain with typed inputs/outputs, evidence-only prompts, validation and bounded retries. Record model and sampling configuration.

---

## 9. High-outcome execution sequence

1. **Repo and data audit** — map the tree, schemas, table row counts, sample files and campaign briefs. Preserve starter data.
2. **Requirement specification** — create a traceable matrix mapping each requirement and tricky request pattern to evidence, rule, output fields and tests.
3. **Case taxonomy** — classify all 500 requests by objective, special constraint, report status, comparison, creative inspection and unusual business rule. Use sample cases and worked outputs as references, not blind templates.
4. **Data model and evidence layer** — implement read-only typed access to all local evidence sources and provenance IDs.
5. **Deterministic baseline** — solve straightforward cases and output valid rows before adding agentic sophistication.
6. **Special-case handling** — implement pending evidence, A/B reconstruction, non-comparable peers, signed economics, block buys, assignment audits, approvals, creative rules, and deadlines.
7. **LLM reasoning layer** — add only where it demonstrably improves interpretation or creative reasoning.
8. **Evaluation harness** — run sample cases; inspect the full 500 case errors; classify root causes; fix systemically.
9. **Full run** — generate output and capture usage/cost/traces from the exact run.
10. **Independent audit** — verify every case, JSON shape, row count, budget math and evaluator coverage.
11. **Packaging** — create clean `code.zip`, `output.csv`, `chat_transcript.zip`; extract and test archives.
12. **Submission/interview** — follow the live challenge submission instructions and finish the required interview.

### Suggested prioritisation

- P0: Read exact contract, data schema, starter and scoring rules.
- P0: Valid output for all 500 cases; no malformed rows.
- P0: Correct cutoff, metrics, eligibility, limits and budgets.
- P0: Evaluator and reports that meet required deliverables.
- P1: Correct comparisons and special business-rule cases.
- P1: Grounded creative recommendations/media interpretation.
- P1: Token/cost efficiency and reproducibility.
- P2: Elegant architecture, optional orchestration frameworks, dashboards or UI.

---

## 10. Acceptance criteria / definition of done

### Output correctness

- Exactly 500 parsed data rows, one for each scored `case_id`, no missing/duplicate/extra IDs.
- Header exactly matches the published column order.
- All JSON columns parse and contain arrays of objects (or empty arrays).
- Each allocation references valid ad and scope IDs.
- All funded placements satisfy eligibility, approval and cap rules.
- Sum of allocations never exceeds request budget or applicable limits.
- `unallocated_budget_usd` equals budget less rollout allocations, with defined rounding policy.
- Metric values use correct source records and denominator/window.
- No evidence published after `as_of` is used to justify today's allocation.
- Pending is not represented as zero.
- Completed comparisons and proposed tests are correctly distinguished.
- Evidence references support key claims.
- Rationale is consistent with structured output.

### Evaluation quality

- Evaluator emits one verdict per scored case.
- It checks evidence retrieval, calculations, claims, decision constraints and output format.
- Evaluation findings are traceable to errors and can drive fixes.
- Reports are generated from the same full scored run as submitted output.

### Reproducibility and packaging

- A clean environment can install declared dependencies and reproduce output/evaluator with documented commands.
- `code.zip` contains required code, prompts, configuration templates, dependencies, README, evaluator, traces and reports; no dataset, secrets or local caches.
- `chat_transcript.zip` contains only the root-level `log.txt` and `agent-trace.zip` structure required by the instructions.
- ZIP archives pass integrity and clean extraction tests.
- The final upload artifacts are inspected before submission.

---

## 11. Immediate next actions

### First priority: requirements and data reconnaissance

1. Inspect every SQLite schema (`sqlite_master`, table schemas, indexes, foreign keys, row counts, min/max dates, status distributions).
2. Inspect all 30 briefs and group their rules/objectives.
3. Parse all 500 request questions and classify special-case patterns.
4. Inspect all 37 worked sample outputs, compare each output field with request + source evidence, and record patterns and any apparent inconsistencies for validation.
5. Create `foundation/requirement-spec.md` and `foundation/case-taxonomy.md`.
6. Create a data lineage map linking each output field to source tables and transformations.
7. Decide model/runtime only after checking challenge execution constraints and cost reporting requirements.
8. Start/maintain append-only `log.txt` exactly as `AGENTS.md` specifies; do not backfill invented tool/model metadata.

### Avoid for now

- Building a generic multi-agent framework.
- Introducing LangChain or an external agent SDK without a concrete need.
- Rewriting the solution in TypeScript only for architectural preference.
- Building a UI/dashboard not required by the contract.
- Using a model to calculate budgets, percentages or join datasets that deterministic code can handle.
- Using future evidence or post-cutoff outcomes.
- Filling all budget simply to appear decisive.
- Optimising only for sample output similarity instead of the actual evidence and constraints.

---

## 12. Personalised strategic lens

This challenge should be treated as a concentrated engineering apprenticeship and a proof of execution, not just a prize attempt.

It can compound into:
- Better product judgement around data-intensive decision systems.
- Stronger agent harness and evaluation design.
- Practical experience designing tool-using LLM systems with deterministic boundaries.
- Better understanding of ads measurement, attribution, optimisation and marketing economics.
- Reusable agent patterns and evaluation assets for Chitváài and OCCE.
- A credible engineering case study demonstrating problem framing, trade-offs, execution and verification.

Keep the larger ambition in perspective: the prize may accelerate future work, but the learning, reusable capabilities and shipped result remain valuable even if the prize is not won.

---

## 13. Change log and handoff status

### Session captured in this record

- User confirmed that the official problem statement has been received.
- User described forking/cloning the official challenge repo and creating local `foundation/`, `engspace/` and `deliverables/` folders.
- User outlined requirement analysis, technical specification, intent-driven design, execution, development, testing, iteration and finalisation.
- User proposed Claude Code, LangChain, Claude SDK, TypeScript/pnpm and GitHub.
- GitHub repository was inspected through the connected GitHub integration.
- The actual problem statement, starter instructions, README, submission guide, trace instructions, output JSON guide and sample data were inspected.
- Key mismatch identified: this is a 500-request campaign allocation/evaluation challenge, not the previous voice AI concept; Python starter exists and is currently empty.
- Stack recommendation: deterministic Python core; selective LLM adapter; defer framework complexity until justified.

### Not yet done / not claimed

- No implementation has been created or modified by this handoff.
- No SQLite schemas have yet been audited in full.
- No 500-case taxonomy or requirement matrix has yet been generated.
- No benchmark or evaluator has been run.
- No model provider, API or cost has been selected or measured.
- No output CSV has been generated.
- No submission artifact has been packaged or uploaded.
- No live deadline/interview timing has been independently verified in this record.

### Continuation instruction for future agents

Resume from Section 11. First inspect local files and the full SQLite schemas/briefs; do not repeat the broad repo inspection or re-derive the challenge theme. Preserve the official files. Build the requirement matrix and data lineage first, then implement the smallest deterministic end-to-end baseline. Treat this record as a handoff, not as evidence that any implementation or evaluation has already occurred.

**Guiding principle:** Win through evidence, engineering judgement and disciplined execution. Learn exceptionally. Compound everything useful into Chitváài.
