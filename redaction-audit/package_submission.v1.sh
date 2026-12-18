#!/usr/bin/env bash
# Rebuild the three December submission artefacts from the repository root:
#   code.zip, output.csv, chat_transcript.zip (log.txt + agent-trace.zip)
# Run it again after exiting Claude Code so the session trace is complete.
# This script is a local helper; it is not part of code.zip.
set -euo pipefail
cd "$(dirname "$0")"
REPO="$(pwd)"
SESSION="3cd366a3-f33a-4576-924f-f03c0667d4b7"
PROJ="$HOME/.claude/projects/-Users-prashant-joshi-Projects"

echo "== 1. scored run + evaluator"
python3 code/main.py
python3 code/evaluation/main.py --samples | tail -3

echo "== 2. code.zip (fresh, from a clean stage)"
rm -rf submission-stage && mkdir submission-stage
rsync -a --exclude '__pycache__' --exclude '*.pyc' --exclude '.DS_Store' code/ submission-stage/
[ -f code.zip ] && mv code.zip "${TMPDIR:-/tmp}/code.zip.prev.$$"
(cd submission-stage && zip -qr ../code.zip .)
python3 -m zipfile -t code.zip >/dev/null && echo "code.zip ok: $(python3 -m zipfile -l code.zip | wc -l | tr -d ' ') entries"

echo "== 3. extraction test: rerun from the extracted archive and compare"
T="$(mktemp -d)"; mkdir -p "$T/code"
(cd "$T/code" && unzip -q "$REPO/code.zip")
ln -s "$REPO/dataset" "$T/dataset"
python3 "$T/code/main.py" --out "$T/output.csv" --traces "$T/traces.jsonl" >/dev/null
cmp "$T/output.csv" output.csv && echo "extracted code.zip reproduces output.csv byte for byte"
rm -rf "$T"

echo "== 4. agent-trace.zip (Claude Code session + subagent, email redacted)"
rm -rf agent-trace && mkdir -p agent-trace/claude-code
python3 - "$PROJ" "$SESSION" <<'PY'
import sys, pathlib, subprocess
proj, sid = pathlib.Path(sys.argv[1]), sys.argv[2]
out = pathlib.Path("agent-trace/claude-code")
srcs = [proj / f"{sid}.jsonl"] + sorted((proj / sid / "subagents").glob("*.jsonl"))
for src in srcs:
    rel = src.relative_to(proj)
    dst = out / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, "redact_trace.py", str(src), str(dst)], capture_output=True, text=True, check=True)
    print(f"staged {rel}: {r.stdout.strip()}")
PY
echo "== 4b. ChatGPT planning phase + hand-off records"
mkdir -p agent-trace/chatgpt/handoff/goals
python3 - <<'PY'
import re, pathlib, shutil
mail = re.compile(r"[A-Za-z0-9._%+-]+@gmail\.com")
f, out = pathlib.Path("foundation"), pathlib.Path("agent-trace/chatgpt")
docs = ["MY_UNDERSTANDING.md", "Orchestrate_December_2026_Knowledge_Transfer.md",
        "Orchestrate_December_2026_Execution_Addendum.md", "goals/resume-mission-01.md", "goals/resume-mission-02.md"]
for d in docs:
    if (f / d).exists():
        (out / "handoff" / d).write_text(mail.sub("[REDACTED_EMAIL]", (f / d).read_text(encoding="utf-8")), encoding="utf-8")
if (f / "my-initial-brainstorming-IMG_0692.jpeg").exists():
    shutil.copy2(f / "my-initial-brainstorming-IMG_0692.jpeg", out / "handoff" / "my-initial-brainstorming-IMG_0692.jpeg")
# Ship only extracted conversations: JSON files that carry an "_extract" block and their .md renderings, or a
# hand-made readable copy. A raw download (full branched history) in the same folder is never shipped.
import json as _j
allf = sorted((f / "chatgpt-export").glob("*")) if (f / "chatgpt-export").exists() else []
ext = [c for c in allf if c.suffix == ".json" and "_extract" in _j.loads(c.read_text(encoding="utf-8"))]
stems = {c.stem for c in ext}
conv = ext + [c for c in allf if c.suffix == ".md" and (c.stem in stems or not any(x.suffix == ".json" for x in allf))]
skipped = [c.name for c in allf if c not in conv]
if skipped:
    print("NOT shipped (not an extracted conversation):", ", ".join(skipped))
for c in conv:
    shutil.copy2(c, out / c.name)
kinds = sorted({c.suffix for c in conv})
fmt = ("ChatGPT conversation JSON in its original structure, limited to the challenge branch (source and cut per file below), "
       "with readable .md renderings"
       if ".json" in kinds else ("readable copy of the conversation only (no structured export available)" if conv
                                 else "NOT INCLUDED: no ChatGPT export was available at packaging time"))
readme = [
    "# ChatGPT: pre-execution planning",
    "",
    "Planning and problem analysis happened in ChatGPT before any code was written. No solution code came from it.",
    "Implementation, evaluation and packaging happened in Claude Code (see ../claude-code/).",
    "",
    f"- Conversation export: {fmt}. Files: {', '.join(c.name for c in conv) or 'none'}.",
]
import json
for c in conv:
    if c.suffix == ".json":
        x = json.loads(c.read_text(encoding="utf-8")).get("_extract") or {}
        if x:
            readme.append(f"  - {c.name}: from {x.get('source')}; kept from message {x.get('kept_from_message_index')} "
                          f"({x.get('kept_from_time')}); omitted {x.get('omitted_visible_messages_before_cut')} earlier visible "
                          f"message(s) inherited from the branched-from chat. {x.get('context_note') or ''}".rstrip())
readme += [
    "- handoff/: the records that carried context from ChatGPT into Claude Code: the knowledge-transfer record, "
    "the execution addendum, the participant's understanding note, the resume-mission goal files "
    "(mission 01 was superseded before it started; mission 02 was passed to Claude Code with /goal) and the "
    "participant's handwritten brainstorm. Gmail addresses are redacted.",
    "",
]
(out / "README.md").write_text("\n".join(readme), encoding="utf-8")
print(f"staged ChatGPT phase: {len(conv)} conversation file(s); format: {fmt}")
PY
rm -f agent-trace.zip
python3 -m zipfile -c agent-trace.zip agent-trace/
python3 -m zipfile -t agent-trace.zip >/dev/null && python3 -m zipfile -l agent-trace.zip

echo "== 5. chat_transcript.zip"
rm -f chat_transcript.zip
python3 -m zipfile -c chat_transcript.zip log.txt agent-trace.zip
python3 -m zipfile -l chat_transcript.zip
ls -la code.zip output.csv chat_transcript.zip
