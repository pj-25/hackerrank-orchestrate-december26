#!/usr/bin/env python3
"""Extract only the challenge thread from ChatGPT, cutting off history inherited from a branched-from chat.

Input: the full "Export data" zip, its conversations.json, or a single-conversation JSON saved from the
ChatGPT web app (same structure). Output, in foundation/chatgpt-export/:
  <id>.json  the original conversation object, with mapping limited to the kept subtree and an "_extract"
             block recording the source, the cut point and what was omitted
  <id>.md    a readable rendering of the kept visible thread
Gmail addresses are redacted.

  python3 extract_chatgpt_conversations.py SRC --list Orchestrate HackerRank   # find the conversation
  python3 extract_chatgpt_conversations.py SRC --show <id>                     # numbered thread, branch hints
  python3 extract_chatgpt_conversations.py SRC --ids <id> --from <N|auto> \\
      --context-note "Branched from my earlier <topic> chat; inherited messages omitted."
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
import zipfile

OUT = pathlib.Path(__file__).resolve().parent / "foundation" / "chatgpt-export"
MAIL = re.compile(r"[A-Za-z0-9._%+-]+@gmail\.com")


def load(src: pathlib.Path) -> tuple[list[dict], str]:
    if src.suffix == ".json":
        data = json.loads(src.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return [data], "single-conversation JSON saved from the ChatGPT web app (same structure as the data export)"
        return data, "ChatGPT data export (conversations.json)"
    convs = []
    with zipfile.ZipFile(src) as z:
        for name in sorted(z.namelist()):
            if re.search(r"(^|/)conversations(-\d+)?\.json$", name):
                convs.extend(json.loads(z.read(name).decode("utf-8")))
    if not convs:
        sys.exit("no conversations*.json found in the export")
    return convs, "ChatGPT data export (Settings → Data controls → Export data)"


def cid(c: dict) -> str:
    return c.get("conversation_id") or c.get("id") or "unknown"


def thread(c: dict) -> list[tuple[str, dict]]:
    """(node id, message) on the visible branch, oldest first, skipping empty and system nodes."""
    mapping, node, out = c.get("mapping") or {}, c.get("current_node"), []
    while node and node in mapping:
        m = mapping[node].get("message")
        if m and (m.get("content") or {}).get("parts") and (m.get("author") or {}).get("role") != "system":
            out.append((node, m))
        node = mapping[node].get("parent")
    return list(reversed(out))


def text_of(m: dict) -> str:
    parts = (m.get("content") or {}).get("parts") or []
    return "\n".join(p if isinstance(p, str) else f"[{p.get('content_type', 'attachment')}]" for p in parts).strip()


def epoch(ts) -> float | None:
    """Export files use epoch seconds; the web app may return ISO-8601 strings."""
    if ts in (None, ""):
        return None
    if isinstance(ts, (int, float)):
        return float(ts)
    return dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()


def when(ts) -> str:
    e = epoch(ts)
    return dt.datetime.fromtimestamp(e, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if e else "?"


def inherited(c: dict, m: dict) -> bool:
    """A message older than the conversation itself was most likely copied in when the chat was branched."""
    mt, ct = epoch(m.get("create_time")), epoch(c.get("create_time"))
    return bool(mt and ct and mt < ct - 1)


def auto_cut(c: dict) -> int:
    th = thread(c)
    for i, (_, m) in enumerate(th):
        if not inherited(c, m):
            return i
    return len(th)


def subtree(mapping: dict, root: str) -> set[str]:
    keep, stack = set(), [root]
    while stack:
        n = stack.pop()
        if n in mapping and n not in keep:
            keep.add(n)
            stack.extend(mapping[n].get("children") or [])
    return keep


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=pathlib.Path)
    ap.add_argument("--list", nargs="+", metavar="KEYWORD")
    ap.add_argument("--show", metavar="ID")
    ap.add_argument("--ids", nargs="+")
    ap.add_argument("--from", dest="cut", default="0", help="first message index to keep (see --show), or 'auto'")
    ap.add_argument("--context-note", default="", help="one-paragraph description of what the branched-from chat covered")
    ap.add_argument("--redact-string", action="append", default=[], metavar="TEXT",
                    help="replace every occurrence of TEXT in both outputs with [REDACTED]")
    ap.add_argument("--redact", action="append", default=[], metavar="I[-J]=REASON",
                    help="replace the content of visible message(s) I..J (absolute --show numbering) with a placeholder")
    a = ap.parse_args()
    convs, source = load(a.source)
    by_id = {cid(c): c for c in convs}

    if a.list:
        pat = re.compile("|".join(map(re.escape, a.list)), re.I)
        for c in convs:
            th = thread(c)
            if pat.search(c.get("title") or "") or any(pat.search(text_of(m)) for _, m in th):
                inh = sum(inherited(c, m) for _, m in th)
                print(f"{cid(c)}  created {when(c.get('create_time'))}  {len(th):4d} msgs  "
                      f"{inh:3d} older than the chat (inherited?)  {c.get('title')}")
        return

    if a.show:
        c = by_id.get(a.show) or sys.exit(f"{a.show} not found")
        print(f"{c.get('title')} · conversation created {when(c.get('create_time'))} · suggested --from {auto_cut(c)}")
        for i, (_, m) in enumerate(thread(c)):
            flag = "inherited?" if inherited(c, m) else "          "
            first = re.sub(r"\s+", " ", text_of(m))[:90]
            print(f"{i:4d}  {flag}  {when(m.get('create_time'))}  {(m.get('author') or {}).get('role', '?'):9s}  {first}")
        return

    if not a.ids:
        ap.error("use --list, then --show, then --ids with --from")
    OUT.mkdir(parents=True, exist_ok=True)
    for i_d in a.ids:
        c = by_id.get(i_d)
        if c is None:
            print(f"not found: {i_d}")
            continue
        th = thread(c)
        cut = auto_cut(c) if a.cut == "auto" else int(a.cut)
        if cut >= len(th):
            sys.exit(f"--from {cut} leaves nothing of {len(th)} messages")
        root = th[cut][0]
        mapping = c.get("mapping") or {}
        keep = subtree(mapping, root)
        out = dict(c)
        out["mapping"] = {k: dict(v) for k, v in mapping.items() if k in keep}
        out["mapping"][root]["parent"] = None
        # redactions: visible messages by index, plus any other kept node carrying identical content
        redacted, red_text = [], {}
        for spec in a.redact:
            rng, _, reason = spec.partition("=")
            lo, _, hi = rng.partition("-")
            for i in range(int(lo), int(hi or lo) + 1):
                node, m = th[i]
                red_text[text_of(m)] = (reason or "personal or unrelated content")
                redacted.append({"index": i, "node_id": node, "role": (m.get("author") or {}).get("role"),
                                 "reason": reason or "personal or unrelated content"})
        for k, v in out["mapping"].items():
            m = v.get("message")
            if m and text_of(m) in red_text:
                m = json.loads(json.dumps(m))
                m["content"] = {"content_type": "text", "parts": [f"[REDACTED by participant before submission: {red_text[text_of(m)]}]"]}
                md_ = m.get("metadata") or {}
                for key in list(md_):
                    if key not in ("message_type", "model_slug", "parent_id", "is_visually_hidden_from_conversation"):
                        md_.pop(key)
                v["message"] = m
        th = [(n, out["mapping"][n]["message"] if n in out["mapping"] else m_) for n, m_ in th]
        # conversation-wide fields describe the whole (unbranched) history: keep only what the kept part uses
        kept_blob = json.dumps(out["mapping"], ensure_ascii=False)
        for key in ("safe_urls", "blocked_urls"):
            if isinstance(out.get(key), list):
                out[key] = [u for u in out[key] if isinstance(u, str) and u in kept_blob]
        if out.get("owner"):
            out["owner"] = "[REDACTED]"
        out["_extract"] = {
            "source": source,
            "original_conversation_id": i_d,
            "original_title": c.get("title"),
            "kept_from_message_index": cut,
            "kept_from_message_id": root,
            "kept_from_time": when(th[cut][1].get("create_time")),
            "omitted_visible_messages_before_cut": cut,
            "omitted_nodes_total": len(mapping) - len(keep),
            "reason": "Messages before the cut belong to the earlier conversation this chat was branched from "
                      "(unrelated work) and are omitted. Everything after the cut, including edits and "
                      "regenerations, is kept unchanged.",
            "context_note": a.context_note,
            "redactions": "Gmail addresses replaced with [REDACTED_EMAIL]; redacted messages listed in redacted_messages",
            "redacted_messages": redacted,
        }
        def scrub(text: str) -> str:
            text = MAIL.sub("[REDACTED_EMAIL]", text)
            for r in a.redact_string:
                text = text.replace(r, "[REDACTED]").replace(json.dumps(r, ensure_ascii=False)[1:-1], "[REDACTED]")
            return text

        out["_extract"]["redacted_strings"] = len(a.redact_string)
        (OUT / f"{i_d}.json").write_text(scrub(json.dumps(out, ensure_ascii=False, indent=1)), encoding="utf-8")
        lines = [f"# {c.get('title')}", "",
                 f"ChatGPT conversation {i_d}, created {when(c.get('create_time'))}. Source: {source}.",
                 f"Kept from message {cut} ({when(th[cut][1].get('create_time'))}) onward; the {cut} earlier visible "
                 "message(s) were inherited from the chat this one was branched from and are omitted.", ""]
        if a.context_note:
            lines += [f"> Branch context: {a.context_note}", ""]
        for _, m in th[cut:]:
            lines += [f"## {(m.get('author') or {}).get('role', '?')} · {when(m.get('create_time'))}", "", text_of(m), ""]
        (OUT / f"{i_d}.md").write_text(scrub("\n".join(lines)), encoding="utf-8")
        print(f"extracted {i_d}: kept {len(th) - cut} visible messages from #{cut}; omitted {cut} visible "
              f"({len(mapping) - len(keep)} nodes) -> {OUT}")


if __name__ == "__main__":
    main()
