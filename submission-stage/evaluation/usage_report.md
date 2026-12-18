# Token usage and cost report

Generated automatically by `python3 code/main.py` for the run that wrote `output.csv`.

| Field | Value |
| --- | --- |
| Run finished (UTC) | 2026-12-13T11:50:55Z |
| Requests file | `marketing_requests.csv` |
| Requests in run | 500 |
| Output SHA-256 | `d53b137a3630e997570df03bfa6cffa01895681a6e2a59094ccc9115eda45e06` |
| Wall-clock time | 0.16 s |
| Deterministic tool calls (retrieval, checks, decisions) | 10044 (20.1 per request) |

## Model usage

| Provider | Model | Calls | Input tokens | Output tokens | Total tokens | Est. cost (USD) |
| --- | --- | --- | --- | --- | --- | --- |
| none | none (deterministic agent) | 0 | 0 | 0 | 0 | 0.00 |
| **Total** | | **0** | **0** | **0** | **0** | **0.00** |

- Average tokens per request: 0 (0 tokens / 500 requests)
- Estimated cost per request: $0.00 ($0.00 / 500 requests)

## Notes

- The scored run makes no LLM or other paid API calls. Retrieval, metric reconstruction, constraint checks,
  allocation, comparison analysis and rationale text are deterministic Python over the supplied files, so the
  run is reproducible byte for byte and costs nothing to rerun.
- The solution was built with a coding agent (Claude Code, model claude-opus-5-5). That development usage is
  recorded in the chat transcript and agent traces, not here, because it did not run as part of the scored pipeline.
