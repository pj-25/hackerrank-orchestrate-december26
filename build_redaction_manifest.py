#!/usr/bin/env python3
"""Write agent-trace/REDACTIONS.md: where each redaction is, its category and reason. Never the redacted text.

Inputs: redaction-audit/redactions.jsonl (from redact_trace.py), redaction-audit/sources.sha256 (from
package_submission.sh) and the _extract block of the staged ChatGPT JSON.
"""
from __future__ import annotations

import collections
import json
import pathlib

AUDIT = pathlib.Path("redaction-audit")
OUT = pathlib.Path("agent-trace/REDACTIONS.md")
REASON = {
    "R1": "Verbatim confidential professional details unrelated to the challenge, carried into the branched planning "
          "chat and surfaced while the export was inspected.",
    "R2": "Preview of the same confidential professional details in listings of the ChatGPT export. The listing row "
          "(index, time, size) is kept.",
    "R3": "URL or file name that refers to the same confidential professional details.",
    "R4": "Participant's personal Gmail address, or third-party addresses related to the same details.",
    "R5": "Single word or short phrase that identifies the same details. Surrounding text, commands and outputs are kept.",
}


def main() -> None:
    rows = [json.loads(x) for x in (AUDIT / "redactions.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    shas = (AUDIT / "sources.sha256").read_text(encoding="utf-8").strip().splitlines()
    by_file = collections.Counter((r["file"], r["rule"]) for r in rows)
    lines = collections.defaultdict(lambda: {"n": 0, "paths": set(), "ts": "", "type": ""})
    for r in rows:
        k = (r["file"], r["jsonl_line"], r["rule"])
        e = lines[k]
        e["n"] += 1; e["paths"].add(r["json_path"]); e["ts"] = r["timestamp"]; e["type"] = r["record_type"]
    md = ["# Redaction manifest", "",
          "This archive keeps the full development record. The only content removed is personal or confidential "
          "information that has nothing to do with the challenge. Every removal is replaced in place by a "
          "`[REDACTED...]` placeholder. No record, message, tool call or tool result was deleted, reordered, "
          "paraphrased or added. Timestamps, ids and parent links are unchanged.",
          "",
          "This file gives the location, category and reason of each redaction. It never reproduces the redacted text.",
          "",
          "## How the copies were made and checked", "",
          "- `redact_trace.py` (v2) parses each JSONL line and scrubs string values only. A record without a "
          "redaction keeps its original bytes.",
          "- `verify_redaction.py` compares each staged JSONL with its original and checks the following:",
          "  - the line count is the same;",
          "  - the JSON skeleton is the same (keys, list lengths, numbers, booleans);",
          "  - ids and timestamps are unchanged;",
          "  - record and content-block counts are the same;",
          "  - every changed string is the original with spans swapped for placeholders, and nothing else;",
          "  - no sensitive term remains;",
          "  - evidence markers occur as often as in the original (the CSV writer's `lineterminator`, "
          "`output.csv`, `evaluation.md`, `main.py` and others).",
          "- Associated files with nothing to redact (subagent metadata, model-call record, tool-result files) are "
          "copied byte for byte.",
          "- The original files stay where they were and are unchanged. SHA-256 of each source at packaging time:", "", "```"]
    md += shas + ["```", "", "## Summary by file and rule", "", "| File | Rule | Category | Count | Reason |", "| --- | --- | --- | --- | --- |"]
    cat = {r["rule"]: r["category"] for r in rows}
    for (f, rule), n in sorted(by_file.items()):
        md.append(f"| `{f}` | {rule} | {cat[rule]} | {n} | {REASON[rule]} |")
    md += ["", "Counts include the mirrored copies that Claude Code stores for each message: `message.content`, "
           "`toolUseResult`, `wireToolInputs` and api-request blobs.", "",
           "## Locations", "", "| File | JSONL line | Timestamp (UTC) | Record | Rule | Redactions | JSON paths |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for (f, ln, rule), e in sorted(lines.items()):
        paths = ", ".join(f"`{p}`" for p in sorted(e["paths"]))
        md.append(f"| `{f}` | {ln} | {e['ts'][:19] or 'n/a'} | {e['type']} | {rule} | {e['n']} | {paths} |")
    x = {}
    cj = sorted(pathlib.Path("agent-trace/chatgpt").glob("*.json"))
    if cj:
        x = json.loads(cj[0].read_text(encoding="utf-8")).get("_extract", {})
    md += ["", "## ChatGPT planning conversation (`chatgpt/`)", "",
           f"- **Branch cut:** messages before #{x.get('kept_from_message_index')} ({x.get('omitted_visible_messages_before_cut')} "
           f"visible, {x.get('omitted_nodes_total')} nodes) are omitted. They are the earlier, unrelated "
           "Chitváài development chat this one was branched from, and they predate the hackathon. Everything from the "
           "first Orchestrate prompt on is kept, including edits and regenerations.",
           "- **Redacted messages:** " + "; ".join(f"#{m['index']} ({m['role']}): {m['reason']}" for m in x.get("redacted_messages", [])) + ".",
           f"- **Redacted strings:** {x.get('redacted_strings')} exact strings: two file names and one "
           "third-party author address in a web-search snippet. Gmail addresses are also redacted.",
           "- **Restored in this revision:** #562–567 (the participant's own materials from an earlier hackathon: "
           "problem statements, team submission, idea doc, deck) and #570 (Chitváài/OCCE notes). These were "
           "attached to the first Orchestrate planning prompt and had been removed as \"unrelated\". They are not "
           "personal or confidential, and the planning conversation builds on them, so they are kept.",
           "", "## Deliberately not redacted", "",
           "- `lineterminator` / `line-terminator`: the CSV writer's LF setting, which is implementation evidence. "
           "Redactor v1 had masked it; v2 does not.",
           "- LinkedIn as an advertising channel in the challenge dataset and discussion.",
           "- The participant's name and GitHub handle in paths and repository URLs, `noreply@anthropic.com` in commit "
           "attribution, `alice@acme.com` (a tool-schema example) and `git@github.com`.",
           "- `OpenBridge_BuildWithGemini_*` file names in a ChatGPT sandbox listing. They come from the participant's "
           "own earlier hackathon and are not confidential.",
           "", "## Reviewed by the participant on 2026-12-13: kept as is", "",
           "1. The restored ChatGPT messages #562–567 and #570 listed above.",
           "2. The `OpenBridge_BuildWithGemini_*` file names.",
           "3. The branch cut before #561. That earlier history predates the challenge and is held locally.",
           "", "## Known limitation", "",
           "- The final-review session (`792c9d9f…`) is staged as it stood when packaging ran. Its last turn is "
           "complete only if `package_submission.sh` is rerun after that session exits.",
           ""]
    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"wrote {OUT}: {len(rows)} redactions in {len(lines)} (file, line, rule) groups")


if __name__ == "__main__":
    main()
