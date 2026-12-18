# My solution: HackerRank Orchestrate December 2026

This fork holds my submission for **"Are the Campaigns Working?"**, submitted on 2026-12-13. The challenge brief is in [`README.md`](README.md) and [`problem_statement.md`](problem_statement.md). The solution, how to run it and how it decides are in [`code/README.md`](code/README.md).

## What I built
- **A deterministic agent that works through tools** (`code/`, standard-library Python, no model calls at runtime). Ten tools each enforce the `as_of` cutoff and write a per-case trace. Parsers turn each request's text into typed rules. The planner rebuilds each ad and scope's primary metric and secondary rate, applies hard gates (eligibility, settled evidence within the limit, scope caps, ad limits, creative clearance) and allocates by the client's objective or books one indivisible block. It also analyses completed A/B tests, proposes priced tests and gives creative advice, with evidence references and a rationale.
- **Creative checks:** during development, the coding agent extracted frames from the video windows that actually played and wrote neutral descriptions (`code/agent/media_annotations.json`). At runtime the agent looks them up.
- **An independent evaluator** (`code/evaluation/main.py`) that recomputes every metric and constraint from the raw SQLite files without importing the planner.

## Results of the submitted run
| Check | Result |
|---|---|
| Rows | 500 of 500 requests, header matches the contract |
| Evaluator verdicts | 469 PASS · 31 PASS_WITH_WARNINGS · 0 FAIL |
| Worked samples | 37 of 37 allocations, 270 of 270 metric rows |
| Reproducibility | byte-identical `output.csv` on every rerun, 0.16 s, $0 |

## Known gaps (found in my final review)
- An eligible scope with no recorded spend cap and no ad limit is left unfunded. This is a policy choice that the worked samples don't cover, and it causes 14 of the 19 cases that fund nothing.
- The evaluator checks what block projections are built from, but not the rounded projections themselves.
- The evaluator shares the planner's reading of the rules, so it can't catch a misreading that both make. Only the worked samples are an independent check.
- The creative-requirement check scores keywords, so an ad can match on its words but not on what it shows.

## What's here
- `code/`: agent, evaluator, reports, traces. `output.csv` and `code.zip`: the files I submitted. `chat_transcript.zip`: rebuilt for this public copy (see below), so it differs from the submitted archive.
- `log.txt` and `agent-trace/`: the development log and the redacted coding-agent traces. For this public copy, my personal operating context (global agent instructions and memory index) was also removed from the Claude Code traces. `foundation/`: planning notes and the redacted ChatGPT planning extract. `redaction-audit/`: evidence that the redaction was checked against the originals.
- Not published: the redaction rules, the packaging script that runs them, and the pre-redaction copies. They contain the confidential details the redaction removes.

The dataset and challenge materials belong to HackerRank and come from the [upstream repository](https://github.com/interviewstreet/hackerrank-orchestrate-december26).
