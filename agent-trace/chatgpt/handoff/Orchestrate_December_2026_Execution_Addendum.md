# HackerRank Orchestrate — December 2026
## Knowledge Transfer Addendum · Execution Readiness, System Model & Mission Restart

**Updated:** 13 December 2026, 12:47 IST  
**Repository:** https://github.com/pj-25/hackerrank-orchestrate-december26  
**Challenge:** https://www.hackerrank.com/contests/hackerrank-orchestrate-december26/challenges/are-the-campaigns-working  
**Parent handoff:** `Orchestrate_December_2026_Knowledge_Transfer.md`  
**Status:** Pre-execution. The user has not started the previously proposed implementation mission.

---

## 1. Executive handoff — read this first

### The current truth

The previous knowledge-transfer record contains a substantial problem analysis, repository findings, architecture recommendations, constraints, acceptance criteria and a proposed execution sequence. It does **not** mean those tasks have been implemented.

The user's current status is:

- Has reviewed and validated the previous analysis and proposed mission.
- Has **not started** the mission titled “Resume Mission: HackerRank Orchestrate — Win Through Execution”.
- Has not yet begun the implementation, full SQLite schema audit, 500-case taxonomy, requirement matrix, baseline generation, evaluator run, packaging or submission work described in the prior handoff.
- Has now produced an initial hand-drawn understanding map to validate the system concept. This is a thinking artefact, not an implementation specification.

**Do not report planned work as completed. Do not infer that local folders or code are current without inspecting the actual working tree.**

### Immediate strategic correction

The next session must not repeat broad brainstorming or produce another long architecture proposal. It must:

1. Inspect the actual working repository and reconcile it against the prior handoff.
2. Verify the live deadline, submission mechanics and mandatory interview requirements immediately.
3. Read the exact output contract and the smallest set of critical instructions needed to run the starter.
4. Build a thin end-to-end baseline that produces valid output for the scored requests.
5. Evaluate, fix high-impact systematic errors, and package only what can be verified before the deadline.

The challenge's earlier reported closing time was 18:00 IST on 13 December 2026, which would leave approximately **5 hours 13 minutes** from this record's timestamp. This is a planning assumption from earlier conversation, **not a live-verified deadline**. Verify the challenge page immediately. Recalculate the available time and protect a submission buffer.

---

## 2. Original hand-drawn model — preserve as the user's initial mental model

The user sketched an initial system understanding with these visible concepts:

- **Marketing Agency** as the broader business context.
- An **AI Agentic Ads Campaign** capability.
- **500 scored marketing requests** and request context flowing into the agent.
- An **Intelligence Integration** concept.
- A **Personalized Recommendation Engine** connected to the campaign agent.
- **Campaign Intelligence** and **Budget Allocation** as key decision capabilities.
- **Optimisation** as a desired outcome.
- A client-facing output described as high-actionable recommendations / a Google Sheet / fund allocation plan (some small handwriting is ambiguous).
- Business outcomes including **client satisfaction** and **business growth**.
- Engineering and trust qualities: **correctness, control, reliable evaluation, constrained decision-making, explainable recommendations, accurate evidence reconstruction**.

Some labels in the photograph are difficult to read. Treat the list above as an interpretation, not a verbatim transcription of every handwritten word.

### Validated interpretation

The user's mental model is broader than a campaign-report generator. It imagines a marketing-agency intelligence system that turns client context and campaign evidence into actionable recommendations and budget decisions, with client outcomes as the business purpose.

This is a valuable product vision. For the hackathon, however, the scope must remain the specific scored challenge: evidence-grounded campaign assessment and recommendations across the supplied requests.

### Refined conceptual architecture

Use this as a thinking aid, not a requirement to build five separate agents:

1. **AI Agentic Campaign Orchestrator**
   - Understand the request and its intent.
   - Coordinate retrieval, analysis, decision and explanation.
   - Produce the required structured campaign plan.

2. **Evidence Intelligence**
   - Reconstruct what was knowable at the request's `as_of` cutoff.
   - Retrieve relevant campaign, delivery, outcome, attribution, comparison and creative evidence.
   - Preserve source references and uncertainty.

3. **Personalised Recommendation Engine**
   - Interpret the client's objective, qualifying event, constraints and context.
   - Distinguish generic performance from performance relevant to this client's definition of success.

4. **Campaign Decision & Budget Optimisation**
   - Apply eligibility, caps, secondary-metric limits, block pricing and budget constraints.
   - Compare feasible alternatives against the actual objective.
   - Leave budget unallocated when evidence or constraints do not justify spending.

5. **Actionable Deliverables**
   - Produce the exact required output schema, evidence references and rationale.
   - The Google Sheet / client-facing reporting concept is part of the broader product vision; do not build an additional UI unless the challenge contract requires it.

**Cross-cutting engineering foundation:** correctness, control, traceability, explainability, reliable evaluation and reproducibility.

### Important distinction

The refined architecture clarifies responsibilities. It does not imply microservices, multiple autonomous agents, a UI, a spreadsheet integration or an elaborate framework. A compact, testable pipeline may implement all these capabilities.

---

## 3. What the previous handoff already established

The parent record remains the detailed source for repository and challenge analysis. Key conclusions to carry forward:

- Challenge: **“Are the Campaigns Working?”**
- Task: make evidence-grounded campaign recommendations for 500 scored marketing requests across 30 client campaigns.
- The decision must respect each request's `as_of` evidence cutoff, client-specific qualifying outcome, primary objective, secondary metric constraint, budget, deadline, eligibility and spending limits.
- The task is not solved by simply choosing the lowest CPA or spending the entire budget.
- The documented starter execution path is Python: `python3 code/main.py`.
- The earlier inspection found `code/main.py` empty (0 bytes) at that time. Recheck before relying on this.
- The exact output contract previously inspected was an eight-column CSV:
  `case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale`
- The output must contain one row per scored case; prior handoff identified 500 scored requests.
- The official instructions require an evaluator verdict for each scored case, a full-run usage/cost report, an append-only `log.txt`, agent traces, and three separate submission artefacts: `code.zip`, `output.csv`, and `chat_transcript.zip`.
- Prior handoff recommended a deterministic Python core with selective, bounded LLM use. Defer LangChain, Claude SDK as runtime dependency, TypeScript rewrite and unnecessary multi-agent complexity unless repository/runtime evidence proves they are needed.
- Important case patterns include time cutoffs, pending vs zero vs unavailable evidence, cohort alignment, client-specific qualifying events, secondary constraints, multiple caps, block buys, signed contribution economics, A/B tests, attribution controls, creative approvals, and benchmark comparability.

Refer to the parent handoff for the longer rationale, component design, acceptance criteria and submission details. Re-open the official repository files for any decision that depends on exact wording.

---

## 4. Status ledger — do not lose the distinction between known and unknown

| Workstream | Status at this handoff | Required next action |
|---|---|---|
| Challenge and problem understanding | Reviewed; prior handoff contains findings | Reconcile only critical details against live repo |
| Repository fork and clone | User previously reported done | Inspect actual local repo, branch and working tree |
| `foundation/`, `engspace/`, `deliverables/` | User previously reported creating them | Verify they exist and inspect contents |
| Official problem / instructions | Previously inspected | Re-open only exact critical sections if changed or needed |
| SQLite schema audit | Not started / not verified complete | Inspect schemas, row counts and date/status fields |
| All campaign briefs | Not verified as fully audited | Inventory and extract client-specific rules |
| 500-case taxonomy | Not started | Classify cases by objective and special constraints |
| Requirement/data-lineage matrix | Not started | Map requirements and output fields to evidence/rules |
| Implementation | Not started per user's current status | Build minimal end-to-end baseline |
| Evaluator / tests | Not started | Run, classify failures and fix systemic causes |
| `output.csv` | Not generated / not verified | Generate from the solution, never hand-edit rows |
| Usage report and traces | Not generated / not verified | Capture actual run metadata; never invent |
| Submission ZIPs | Not packaged / not verified | Package and inspect required contents |
| Contest submission / interview | Not confirmed | Verify live instructions and completion status |

**The only reliable completion evidence is the current repository, actual command output, generated files and platform status.**

---

## 5. Deadline-aware execution strategy

### First 10 minutes — establish reality

1. Open the live challenge page and verify:
   - exact deadline and timezone;
   - whether submission is still open;
   - required submission fields and file formats;
   - whether interview is mandatory, its duration and deadline;
   - whether any runtime/model/API restrictions apply.
2. Inspect `git status`, current branch, latest commit and repository tree.
3. Inspect `AGENTS.md`, `README.md`, `SUBMISSION.md`, `agent_trace_instructions.md`, the exact output schema and starter entry point.
4. Run the documented starter or test command once. Capture errors.

Do not spend this window rewriting the architecture.

### Next 15–25 minutes — data reconnaissance, not exhaustive research

- List every supplied SQLite database and table.
- Extract table schemas, row counts, key relationships, date ranges and status fields.
- Inventory campaign briefs and identify their objective, qualifying event and constraints.
- Inspect all request IDs and a small representative set of cases.
- Identify the simplest reliable way to query evidence and preserve source IDs.

If the time budget is shorter, prioritise the output contract, one end-to-end case, and database schemas over exhaustive narrative review.

### Build a thin vertical slice immediately

Choose one representative request and implement the full path:

`request → brief/spec → evidence retrieval → metric reconstruction → constraints → allocation → serialization → validation`

Then run it. A working vertical slice is more valuable than a comprehensive design document.

### Expand to the full scored set

- Add case-specific rules based on actual evidence and request taxonomy.
- Run all 500 cases.
- Validate exact row coverage, schema, JSON parsing, budget arithmetic, evidence cutoff and legal allocations.
- Generate evaluator verdicts and usage report.
- Prioritise systemic failure classes with the highest expected impact.

### Protect a hard final buffer

Reserve at least the final 30–45 minutes, or more if upload/interview logistics require it, for:
- final full run;
- output validation;
- archive integrity and clean extraction;
- submission;
- interview completion or scheduling as required.

If the live deadline is earlier than expected, shrink optional creative analysis and architecture polish first. Do not sacrifice basic output validity, submission mechanics or mandatory interview requirements.

---

## 6. Tactical decision rules for winning under time pressure

1. **Valid end-to-end beats elegant incomplete architecture.**
2. **Evidence and constraints beat persuasive prose.**
3. **Deterministic calculations beat LLM arithmetic.**
4. **A small number of well-tested rules beats an untested generic agent.**
5. **Fix root causes across case families, not individual output rows.**
6. **Never patch generated CSV rows manually; fix code and rerun.**
7. **Do not invent missing evidence, API usage, token counts, costs, traces or evaluation results.**
8. **Keep every decision reproducible and explainable.**
9. **Use model calls only where they materially improve interpretation or creative reasoning and are allowed by the challenge environment.**
10. **Do not add a framework, UI, dashboard, spreadsheet integration or extra agent unless it directly improves scored outcomes within the remaining time.**
11. **Maintain the required append-only development log accurately. Do not fabricate historical turns or metadata.**
12. **The technical interview is part of the result: understand and be able to explain every major design choice and limitation.**

### Minimum credible quality gates

Before considering the run submission-ready, verify:

- Exact expected header and one row per scored `case_id`.
- No missing, duplicate or extra IDs.
- Every JSON column parses and has the required shape.
- Every allocation references valid ads/scopes.
- No budget or cap violations.
- `unallocated_budget_usd` reconciles with the budget and allocations.
- No post-cutoff evidence is used.
- Pending, unavailable and measured-zero states remain distinct.
- Client-specific qualifying outcomes and secondary constraints are respected.
- Evidence references support important claims.
- Evaluator coverage is complete.
- Usage report reflects the actual final run.
- ZIPs contain the required files and no prohibited data/secrets.

---

## 7. How to use the coding agent effectively

Use Claude Code as an execution partner, not as a substitute for verifying the challenge.

- Start in the actual cloned repository root.
- Give it the parent handoff and this addendum as context.
- Require it to inspect before modifying.
- Ask for a concise status report and then immediate execution.
- Let it create a small plan, but do not let planning consume the deadline.
- Require commands, test results, changed files and remaining risks to be reported.
- Keep the implementation aligned with the official starter and submission contract.
- Ask it to preserve user work and avoid destructive cleanup.
- Review the final diff and run the final commands yourself where possible.

### First response expected from Claude Code

It should report:
1. Live deadline and submission/interview requirements verified, or explicitly say what could not be verified.
2. Actual branch, working-tree state and repo contents.
3. What from the prior handoff is still accurate, stale or unverified.
4. Exact first vertical slice and files it will touch.
5. A time-boxed plan with a protected submission buffer.
6. Then begin the first useful implementation step without waiting for another broad approval, unless a destructive action, external submission or credential-sensitive action is involved.

---

## 8. Quick resume prompt for Claude Code

Paste the prompt below in Claude Code from the repository root. Ensure both knowledge-transfer files are accessible at the specified paths; if the addendum is stored elsewhere, update the path.

```text
Resume the HackerRank Orchestrate December 2026 challenge from the existing work. Your mission is to maximise the quality and submission readiness of the solution under the remaining deadline.

READ FIRST:
- /mnt/data/Orchestrate_December_2026_Knowledge_Transfer.md
- /mnt/data/Orchestrate_December_2026_Execution_Addendum.md
- The repository's current AGENTS.md, README.md, SUBMISSION.md,
  agent_trace_instructions.md, problem_statement.md, output schema,
  starter code and relevant dataset files.

CRITICAL STATUS:
I have NOT started the previously proposed implementation mission.
I was reviewing and validating the plan. Treat implementation, full data
audit, evaluator runs, output generation, packaging and submission as NOT
DONE unless you verify evidence of completion in the current repository.
Do not claim planned work is complete.

MISSION:
Win through disciplined execution. Move quickly without rushing.
Do not restart broad brainstorming or write another long architecture proposal.
Reconcile the handoff with the actual repo, verify the live deadline and
submission/interview requirements immediately, then execute.

OPERATING RULES:
1. Inspect before modifying. Preserve existing user work and official files.
2. Verify the live challenge deadline, timezone, submission requirements,
   interview requirements and runtime restrictions. If you cannot access
   the live page, state that explicitly and ask me only for the missing
   critical detail while continuing safe local work.
3. Check git branch/status/diff and inspect the actual repo tree.
4. Follow official AGENTS.md and submission instructions exactly.
5. The documented starter is Python. Prefer a deterministic, reproducible
   Python solution unless repository evidence proves otherwise.
6. Do not introduce LangChain, a Claude runtime SDK, TypeScript, extra agents,
   a UI or other dependencies without a concrete, time-justified need.
7. Build a thin end-to-end vertical slice immediately:
   request → client rules → evidence → metrics → constraints → allocation
   → exact output serialization → validation.
8. Then expand to all scored requests. Fix systemic failure classes, not
   individual generated rows. Never hand-edit output.csv.
9. Respect as_of cutoffs, client-specific qualifying events, attribution,
   eligibility, secondary constraints, caps, pending-vs-zero states,
   all-or-nothing blocks, comparison validity and evidence provenance.
10. Keep arithmetic, filtering, joins, budget constraints and validation
    deterministic. Use an LLM only where it demonstrably helps and is
    permitted. Never fabricate evidence, traces, usage or costs.
11. Maintain the required append-only log and capture genuine coding-agent
    traces/usage. Keep secrets and prohibited dataset files out of archives.
12. Reserve a hard final buffer for a full run, validation, packaging,
    clean extraction, submission and any mandatory interview.
13. Report concrete evidence: commands run, tests, row counts, files changed,
    failures, remaining risks and exact next action.

EXECUTION:
A. In the first 10 minutes, establish deadline, submission/interview rules,
   repo state, output contract and whether the starter runs.
B. Perform only the highest-value schema/brief/request reconnaissance needed
   to implement the vertical slice. Do not get stuck in exhaustive analysis.
C. Implement and run one representative case end-to-end.
D. Expand to the complete scored set and run validators/evaluator.
E. Fix the highest-impact systemic errors and rerun.
F. Generate and inspect every required deliverable. Do not claim submission
   unless platform confirmation is visible.

FIRST RESPONSE:
Give me a compact status report with:
- verified time remaining and mandatory deliverables;
- actual repo/working-tree state;
- what is complete vs not complete;
- critical blockers and risks;
- the first vertical slice you will implement;
- a time-boxed execution plan including a protected final buffer.

Then start executing the first safe, high-value step. Do not wait for me to
approve ordinary read-only inspection or reversible local implementation.
Ask only if an irreversible/destructive action or a genuinely blocking
decision requires my input.
```

---

## 9. Personal learning and compounding lens

The user's initial map adds an important product-level lens to the technical challenge:

- Start with the client's real objective and context.
- Reconstruct reality from evidence before making claims.
- Personalise recommendations to the client's qualifying outcome and constraints.
- Optimise decisions under explicit constraints.
- Explain why the recommendation is justified.
- Evaluate whether the system's decisions are actually reliable.
- Feed learning back into the system.

This is aligned with the broader Chitváài direction of amplifying human intelligence: the agent should help make better decisions, not merely generate more content. For this challenge, however, the best expression of that vision is a trustworthy, evidence-grounded, working solution.

**Guiding principle:** Amplify, don't overwhelm. Evidence before claims. Execution before embellishment. Verify, learn, improve and ship.

---

## 10. Handoff integrity

This addendum is an extension to the parent knowledge-transfer record, not a replacement. The parent contains the deeper original repository analysis and technical design. This addendum records the later conversation, the user's initial conceptual map, the corrected pre-execution status and the restart mission.

**No implementation, evaluation, output generation, packaging or submission is asserted as completed by this document.**
