#!/usr/bin/env python3
"""Deterministic two-layer checker for the doc-template-generate Project 90 skill.

Layer 1 (`runtime`): validates the rendered markdown structure and every field it
can prove from the brief itself (document type, title, date, owner, status).
Layer 2 (`grade`):   runs Layer 1, then compares the rendered semantic fields and
sections against case["expected"].
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

TYPE_ORDER = (
    "release_note",
    "incident_report",
    "exec_memo",
    "sop",
    "meeting_minutes",
    "vendor_notice",
)
TYPE_LABELS = {
    "release_note": "Release Note",
    "incident_report": "Incident Report",
    "exec_memo": "Executive Memo",
    "sop": "Standard Operating Procedure",
    "meeting_minutes": "Meeting Minutes",
    "vendor_notice": "Vendor Notice",
}
TYPE_SECTIONS = {
    "release_note": "What Changed",
    "incident_report": "Impact",
    "exec_memo": "Key Points",
    "sop": "Procedure",
    "meeting_minutes": "Discussion",
    "vendor_notice": "Notice Details",
}
LABEL_TO_TYPE = {label.casefold(): name for name, label in TYPE_LABELS.items()}
STATUS_LABELS = {"draft": "Draft", "review": "In Review", "final": "Final"}
LABEL_TO_STATUS = {label.casefold(): name for name, label in STATUS_LABELS.items()}
STATUS_ALIASES = {
    "draft": {"draft", "drafting", "wip", "in_progress"},
    "review": {"review", "in_review", "under_review", "underreview", "inreview"},
    "final": {
        "final",
        "finalized",
        "complete",
        "completed",
        "published",
        "approved",
        "done",
    },
}
TYPE_PHRASES = (
    ("standard operating procedure", "sop"),
    ("sop", "sop"),
    ("runbook", "sop"),
    ("meeting minutes", "meeting_minutes"),
    ("minutes", "meeting_minutes"),
    ("incident", "incident_report"),
    ("postmortem", "incident_report"),
    ("executive memo", "exec_memo"),
    ("exec memo", "exec_memo"),
    ("memo", "exec_memo"),
    ("vendor notice", "vendor_notice"),
    ("supplier notice", "vendor_notice"),
    ("release note", "release_note"),
    ("changelog", "release_note"),
)
META_RE = re.compile(r"^- \*\*(Document|Date|Owner|Status):\*\* (.+)$")
TABLE_HEAD = "| # | Owner | Task | Due |"
TABLE_RULE = "| --- | --- | --- | --- |"
TABLE_ROW_RE = re.compile(
    r"^\| (\d+) \| ([^|]+?) \| ([^|]+?) \| (\d{4}-\d{2}-\d{2}) \|$"
)
NUMBERED_RE = re.compile(r"^(\d+)\. (.+)$")
DASH_RE = re.compile(r"^- (.+)$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SPACE_RE = re.compile(r"\s+")
CONTENT_HEADING_RE = re.compile(r"^## (.+)$")


def _tokens(text: str) -> list[str]:
    return [t for t in re.sub(r"[^a-z0-9]+", " ", str(text).casefold()).split(" ") if t]


def _loose(text: str) -> str:
    return " ".join(_tokens(text))


def _word_count(text: str) -> int:
    return len([w for w in SPACE_RE.split(str(text).strip()) if w])


def _iso_date(value: object) -> str | None:
    text = str(value).strip()
    if not ISO_DATE_RE.match(text):
        return None
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return None
    return text


def _status_key(text: str) -> str | None:
    key = re.sub(r"[^a-z0-9]+", "_", str(text).casefold()).strip("_")
    for name in ("draft", "review", "final"):
        if key in STATUS_ALIASES[name]:
            return name
    return None


def _type_from_phrase(text: str) -> str | None:
    blob = " " + re.sub(r"[^a-z0-9]+", " ", str(text).casefold()).strip() + " "
    for phrase, name in TYPE_PHRASES:
        if " " + phrase + " " in blob:
            return name
    return None


def parse_document(text: str) -> tuple[dict[str, Any] | None, list[str]]:
    """Strictly parse the rendered document; return its fields and FIX lines."""
    fixes: list[str] = []
    if not text.strip():
        return None, ["FIX: The rendered document is empty."]
    if "```" in text:
        fixes.append(
            "FIX: Remove markdown code fences. The document is plain markdown with no fences."
        )
    if not text.endswith("\n"):
        fixes.append("FIX: End the document with exactly one newline.")
    if text.endswith("\n\n"):
        fixes.append("FIX: Remove the extra blank line at the end of the document.")
    if "\n\n\n" in text:
        fixes.append("FIX: Use exactly one blank line between blocks, never two.")
    if "\t" in text:
        fixes.append("FIX: Replace tab characters with spaces.")
    for lineno, line in enumerate(text.splitlines(), start=1):
        if line != line.rstrip():
            fixes.append(f"FIX: Remove trailing whitespace on line {lineno}.")
            break

    blocks = text.strip("\n").split("\n\n")
    if len(blocks) != 8:
        fixes.append(
            "FIX: The document must have exactly eight blocks in order: title, metadata, "
            "## Summary, summary paragraph, type section heading, bullets, ## Action Items, table. "
            f"Found {len(blocks)}."
        )
        return None, fixes

    if "\n" in blocks[0]:
        fixes.append("FIX: The title block must be one `# ` line.")
        return None, fixes
    if not blocks[0].startswith("# ") or _word_count(blocks[0][2:]) == 0:
        fixes.append("FIX: Block 1 must be the title line `# <title>`.")
        return None, fixes
    title = blocks[0][2:].strip()

    meta_lines = blocks[1].split("\n")
    if len(meta_lines) != 4:
        fixes.append(
            "FIX: The metadata block must hold exactly four lines: Document, Date, Owner, Status."
        )
        return None, fixes
    meta: dict[str, str] = {}
    for idx, line in enumerate(meta_lines):
        m = META_RE.match(line)
        if not m:
            fixes.append(
                "FIX: Metadata lines must look like `- **Date:** YYYY-MM-DD` "
                "(label in bold, then a colon and one space)."
            )
            return None, fixes
        meta[m.group(1)] = m.group(2).strip()
    if list(meta.keys()) != ["Document", "Date", "Owner", "Status"]:
        fixes.append("FIX: Metadata order must be Document, Date, Owner, Status.")
        return None, fixes

    doc_type = LABEL_TO_TYPE.get(meta["Document"].casefold())
    if doc_type is None:
        fixes.append(
            "FIX: The Document line must name the document family that matches the brief's "
            "Document type line."
        )
        return None, fixes
    date = _iso_date(meta["Date"])
    if date is None:
        fixes.append(
            "FIX: The Date line must be a real calendar date in YYYY-MM-DD form."
        )
    owner = meta["Owner"]
    if not owner:
        fixes.append("FIX: The Owner line must not be empty.")
    status = LABEL_TO_STATUS.get(meta["Status"].casefold())
    if status is None:
        fixes.append(
            "FIX: The Status line must be one of the three allowed status words."
        )

    if blocks[2] != "## Summary":
        fixes.append("FIX: Block 3 must be the heading `## Summary`.")
        return None, fixes
    summary = blocks[3].strip()
    if not summary or "\n" in summary:
        fixes.append("FIX: Block 4 must be the one-paragraph summary on a single line.")
        return None, fixes
    if not 3 <= _word_count(summary) <= 60:
        fixes.append("FIX: The summary must be one sentence of 3 to 60 words.")
    if summary[-1] not in ".?!":
        fixes.append("FIX: The summary must end with a period.")

    expected_heading = "## " + TYPE_SECTIONS[doc_type]
    if blocks[4] != expected_heading:
        fixes.append(
            "FIX: The type section heading after the summary is wrong for this document family. "
            "Use the heading that belongs to the family named on the Document line."
        )
        return None, fixes

    bullets: list[str] = []
    numbered = doc_type == "sop"
    bullet_lines = blocks[5].split("\n")
    if not 3 <= len(bullet_lines) <= 5:
        fixes.append(
            "FIX: The facts section must hold 3 to 5 bullets, one per fact line in the brief."
        )
    for idx, line in enumerate(bullet_lines, start=1):
        if numbered:
            m = NUMBERED_RE.match(line)
            if not m or int(m.group(1)) != idx:
                fixes.append(
                    "FIX: A Standard Operating Procedure lists its steps as a numbered list "
                    "starting at 1, one step per line."
                )
                return None, fixes
            body = m.group(2).strip()
        else:
            m = DASH_RE.match(line)
            if not m:
                fixes.append(
                    "FIX: Each fact bullet must start with `- ` on its own line."
                )
                return None, fixes
            body = m.group(1).strip()
        if not body or "|" in body:
            fixes.append(f"FIX: Bullet {idx} is empty or contains a table pipe `|`.")
            continue
        if _word_count(body) > 30:
            fixes.append(f"FIX: Bullet {idx} is too long. Keep it under 30 words.")
        bullets.append(body)
    if len({b.casefold() for b in bullets}) != len(bullets):
        fixes.append(
            "FIX: Remove duplicate bullets. Each bullet must state a different fact."
        )

    if blocks[6] != "## Action Items":
        fixes.append("FIX: Block 7 must be the heading `## Action Items`.")
        return None, fixes

    table_lines = blocks[7].split("\n")
    if len(table_lines) < 2 or table_lines[0] != TABLE_HEAD:
        fixes.append(f"FIX: The action table header must be exactly `{TABLE_HEAD}`.")
        return None, fixes
    if table_lines[1] != TABLE_RULE:
        fixes.append(f"FIX: The action table separator must be exactly `{TABLE_RULE}`.")
        return None, fixes
    action_items: list[dict[str, str]] = []
    for idx, line in enumerate(table_lines[2:], start=1):
        m = TABLE_ROW_RE.match(line)
        if not m:
            fixes.append(
                "FIX: Each action row must be `| n | owner | task | YYYY-MM-DD |` "
                "with no pipes inside the owner or task."
            )
            return None, fixes
        if int(m.group(1)) != idx:
            fixes.append("FIX: Number the action rows 1, 2, 3 in order with no gaps.")
            return None, fixes
        row_owner = m.group(2).strip()
        row_task = m.group(3).strip()
        row_due = m.group(4)
        if not row_owner or not row_task:
            fixes.append(f"FIX: Action row {idx} needs both an owner and a task.")
        if _iso_date(row_due) is None:
            fixes.append(
                f"FIX: Action row {idx} due date must be a real YYYY-MM-DD date."
            )
        if _word_count(row_task) > 20:
            fixes.append(
                f"FIX: Action row {idx} task is too long. Keep it under 20 words."
            )
        action_items.append({"owner": row_owner, "task": row_task, "due": row_due})
    if not 2 <= len(action_items) <= 4:
        fixes.append(
            "FIX: The action table must hold 2 to 4 rows, one per Action items line in the brief."
        )

    doc = {
        "title": title,
        "doc_type": doc_type,
        "date": date or meta["Date"],
        "owner": owner,
        "status": status or meta["Status"].casefold(),
        "summary": summary,
        "bullets": bullets,
        "action_items": action_items,
    }
    return doc, fixes


def _brief_labels(text: str) -> dict[str, str]:
    labels: dict[str, str] = {}
    for line in str(text).splitlines():
        m = re.match(
            r"^(Document type|Title|Date|Owner|Status):\s*(.+?)\s*$",
            line,
            re.IGNORECASE,
        )
        if m:
            labels.setdefault(m.group(1).casefold(), m.group(2))
    return labels


def check_runtime(brief_text: str, output: str) -> list[str]:
    doc, fixes = parse_document(output)
    labels = _brief_labels(brief_text)
    if doc is None:
        return fixes

    if "document type" in labels:
        wanted = _type_from_phrase(labels["document type"])
        if wanted is not None and doc["doc_type"] != wanted:
            fixes.append(
                'FIX: "doc_type" does not match the Document type line in the brief. '
                "Map that phrase to the matching document type."
            )
    if "title" in labels and _loose(doc["title"]) != _loose(labels["title"]):
        fixes.append(
            'FIX: Copy the Title line word for word into "title" (same words, same order).'
        )
    if "date" in labels:
        wanted = _iso_date(labels["date"])
        if wanted is not None and doc["date"] != wanted:
            fixes.append(
                'FIX: "date" does not match the brief. Copy the Date line exactly as YYYY-MM-DD.'
            )
    if "owner" in labels and _loose(doc["owner"]) != _loose(labels["owner"]):
        fixes.append('FIX: Copy the Owner line word for word into "owner".')
    if "status" in labels:
        wanted = _status_key(labels["status"])
        if wanted is not None and doc["status"] != wanted:
            fixes.append(
                'FIX: "status" does not match the brief. Copy the Status line exactly, in lowercase.'
            )
    return fixes


def _missing(hits: Any, text: str) -> list[str]:
    """Return the expected match keys that are absent from the rendered text.

    Expected keyword entries carry a `kw:` prefix (for example `kw:retri`) so that a
    diagnostic line can never be mistaken for a leaked answer; the prefix is stripped
    before the prefix match on the rendered tokens.
    """
    if not isinstance(hits, list):
        return []
    tokens = _tokens(text)
    missing: list[str] = []
    for key in hits:
        k = str(key).casefold()
        if k.startswith("kw:"):
            k = k[3:]
        if not any(tok.startswith(k) for tok in tokens):
            missing.append(str(key))
    return missing


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    doc, _ = parse_document(output)
    if doc is None:
        return errors

    exp = case["expected"]
    if "doc_type" in exp and doc["doc_type"] != exp["doc_type"]:
        errors.append(
            f"FAIL: doc_type={doc['doc_type']!r} expected {exp['doc_type']!r}"
        )
    if "title" in exp and _loose(doc["title"]) != _loose(exp["title"]):
        errors.append(f"FAIL: title={doc['title']!r} expected {exp['title']!r}")
    if "date" in exp and doc["date"] != exp["date"]:
        errors.append(f"FAIL: date={doc['date']!r} expected {exp['date']!r}")
    if "owner" in exp and _loose(doc["owner"]) != _loose(exp["owner"]):
        errors.append(f"FAIL: owner={doc['owner']!r} expected {exp['owner']!r}")
    if "status" in exp and doc["status"] != exp["status"]:
        errors.append(f"FAIL: status={doc['status']!r} expected {exp['status']!r}")

    missing = _missing(exp.get("summary_keywords"), doc["summary"])
    if missing:
        errors.append(f"FAIL: summary is missing expected fact word(s) {missing}")

    wanted_bullets = exp.get("bullets") or []
    if len(doc["bullets"]) != len(wanted_bullets):
        errors.append(
            f"FAIL: rendered {len(doc['bullets'])} bullets, expected {len(wanted_bullets)}"
        )
    for idx, wanted in enumerate(wanted_bullets):
        if idx >= len(doc["bullets"]):
            break
        missing = _missing(wanted, doc["bullets"][idx])
        if missing:
            errors.append(
                f"FAIL: bullet {idx + 1} is missing expected fact word(s) {missing}"
            )

    wanted_items = exp.get("action_items") or []
    if len(doc["action_items"]) != len(wanted_items):
        errors.append(
            f"FAIL: rendered {len(doc['action_items'])} action items, expected {len(wanted_items)}"
        )
    for idx, wanted in enumerate(wanted_items):
        if idx >= len(doc["action_items"]):
            break
        row = doc["action_items"][idx]
        if _loose(row["owner"]) != _loose(str(wanted.get("owner", ""))):
            errors.append(
                f"FAIL: action {idx + 1} owner={row['owner']!r} expected {wanted.get('owner')!r}"
            )
        if row["due"] != wanted.get("due"):
            errors.append(
                f"FAIL: action {idx + 1} due={row['due']!r} expected {wanted.get('due')!r}"
            )
        missing = _missing(wanted.get("task_keywords"), row["task"])
        if missing:
            errors.append(
                f"FAIL: action {idx + 1} task is missing expected fact word(s) {missing}"
            )

    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
