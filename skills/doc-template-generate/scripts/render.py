#!/usr/bin/env python3
"""Deterministic renderer for the doc-template-generate Project 90 skill.

The <=3B student reads one document brief and emits one bounded JSON card
(doc_type, title, date, owner, summary, bullets, action_items, status). This
script owns every markdown decision: the metadata block, the section headings
for each document type, the list style, the ordered action-item table, and the
whitespace. The student never writes markdown, so the rendered document cannot
drift.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

REQUIRED_KEYS = (
    "doc_type",
    "title",
    "date",
    "owner",
    "summary",
    "bullets",
    "action_items",
    "status",
)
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
TYPE_ALIASES = {
    "release_note": {
        "release",
        "release_note",
        "releasenote",
        "release_notes",
        "releases",
        "changelog",
        "change_log",
    },
    "incident_report": {
        "incident",
        "incident_report",
        "incidentreport",
        "incidents",
        "postmortem",
        "post_mortem",
        "outage_report",
    },
    "exec_memo": {
        "memo",
        "exec_memo",
        "execmemo",
        "executive_memo",
        "executivememo",
        "leadership_memo",
    },
    "sop": {
        "sop",
        "runbook",
        "procedure",
        "standard_operating_procedure",
        "standardoperatingprocedure",
    },
    "meeting_minutes": {
        "meeting",
        "meeting_minutes",
        "meetingminutes",
        "minutes",
        "minuted",
    },
    "vendor_notice": {
        "vendor_notice",
        "vendornotice",
        "supplier_notice",
        "vendor_notification",
        "vendor_communication",
    },
}
STATUS_LABELS = {"draft": "Draft", "review": "In Review", "final": "Final"}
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
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LIST_PREFIX_RE = re.compile(r"^(?:[-*\u2022]|\d+[.)])\s+")
LEADING_MARKER_RE = re.compile(r"^[#>*|]")
SPACE_RE = re.compile(r"\s+")
BAD_CHARS = ("|", "`", "\n", "\r", "\t")
MAX_TITLE_WORDS = 20
MAX_SUMMARY_WORDS = 60
MAX_BULLET_WORDS = 30
MAX_TASK_WORDS = 20


def _key(text: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).casefold()).strip("_")


def _squash(text: object) -> str:
    return SPACE_RE.sub(" ", str(text)).strip()


def _word_count(text: str) -> int:
    return len([w for w in re.split(r"\s+", text.strip()) if w])


def _bad_markup(label: str, text: str) -> list[str]:
    fixes: list[str] = []
    for ch in BAD_CHARS:
        if ch in text:
            fixes.append(
                f'FIX: "{label}" must be plain text without bullet dashes, tables or markdown. '
                f"Remove the character {ch!r}."
            )
            return fixes
    if LEADING_MARKER_RE.match(text):
        fixes.append(
            f'FIX: "{label}" must not start with a markdown marker (#, >, *, |).'
        )
    return fixes


def _strip_terminal(text: str) -> str:
    return text.rstrip().rstrip(".;:").strip()


def _canon_type(raw: object) -> str | None:
    key = _key(raw)
    for name in TYPE_ORDER:
        if key in TYPE_ALIASES[name]:
            return name
    return None


def _canon_status(raw: object) -> str | None:
    key = _key(raw)
    for name in ("draft", "review", "final"):
        if key in STATUS_ALIASES[name]:
            return name
    return None


def _iso_date(raw: object) -> str | None:
    text = str(raw).strip()
    if not ISO_DATE_RE.match(text):
        return None
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return None
    return text


def _text_field(data: dict, name: str, max_words: int, fixes: list[str]) -> str:
    value = data.get(name)
    if not isinstance(value, str):
        fixes.append(f'FIX: "{name}" must be a JSON string.')
        return ""
    text = _squash(value)
    if not text:
        fixes.append(f'FIX: "{name}" must not be empty.')
        return ""
    if _word_count(text) > max_words:
        fixes.append(f'FIX: "{name}" is too long. Keep it under {max_words} words.')
    fixes.extend(_bad_markup(name, text))
    return text


def validate_card(raw_text: str) -> tuple[dict | None, list[str]]:
    """Parse and normalize the student's JSON card; return the card and FIX lines."""
    raw = raw_text.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON object with the eight card keys."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown fences. Output ONLY one raw JSON object starting with { and ending with }."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must be a single raw JSON object starting with { and ending with }."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The top-level JSON value must be an object {...}."]

    fixes: list[str] = []
    missing = [k for k in REQUIRED_KEYS if k not in data]
    if missing:
        fixes.append(
            f"FIX: Missing required key(s): {', '.join(missing)}. Use exactly these eight keys."
        )
        return None, fixes
    extra = [k for k in data if k not in REQUIRED_KEYS]
    if extra:
        fixes.append(
            f"FIX: Remove extra key(s): {', '.join(extra)}. Use exactly these eight keys."
        )
        return None, fixes

    doc_type = _canon_type(data["doc_type"])
    if doc_type is None:
        fixes.append(
            'FIX: "doc_type" must be one of: release_note, incident_report, exec_memo, '
            "sop, meeting_minutes, vendor_notice."
        )

    title = _text_field(data, "title", MAX_TITLE_WORDS, fixes)
    owner = _text_field(data, "owner", MAX_TITLE_WORDS, fixes)
    summary = _text_field(data, "summary", MAX_SUMMARY_WORDS, fixes)
    if summary and summary[-1] not in ".?!":
        summary = summary + "."

    date = _iso_date(data["date"])
    if date is None:
        fixes.append(
            'FIX: "date" must be a real calendar date in YYYY-MM-DD form, copied from the Date line.'
        )

    status = _canon_status(data["status"])
    if status is None:
        fixes.append('FIX: "status" must be one of: draft, review, final.')

    bullets_raw = data["bullets"]
    bullets: list[str] = []
    if not isinstance(bullets_raw, list):
        fixes.append('FIX: "bullets" must be a JSON array of strings.')
    else:
        if not 3 <= len(bullets_raw) <= 5:
            fixes.append(
                'FIX: "bullets" must hold 3 to 5 items, one per fact line in the brief.'
            )
        for idx, item in enumerate(bullets_raw, start=1):
            if not isinstance(item, str):
                fixes.append(f"FIX: bullet {idx} must be a string.")
                continue
            text = LIST_PREFIX_RE.sub("", _squash(item))
            text = _strip_terminal(text)
            if not text:
                fixes.append(f"FIX: bullet {idx} is empty.")
                continue
            if _word_count(text) > MAX_BULLET_WORDS:
                fixes.append(
                    f"FIX: bullet {idx} is too long. Keep it under {MAX_BULLET_WORDS} words."
                )
            fixes.extend(_bad_markup(f"bullet {idx}", text))
            bullets.append(text)
    if len({b.casefold() for b in bullets}) != len(bullets):
        fixes.append(
            "FIX: Remove duplicate bullets. Each bullet must state a different fact."
        )

    items_raw = data["action_items"]
    items: list[dict[str, str]] = []
    if not isinstance(items_raw, list):
        fixes.append('FIX: "action_items" must be a JSON array of objects.')
    else:
        if not 2 <= len(items_raw) <= 4:
            fixes.append(
                'FIX: "action_items" must hold 2 to 4 items, one per Action items line in the brief.'
            )
        for idx, item in enumerate(items_raw, start=1):
            if not isinstance(item, dict):
                fixes.append(
                    f"FIX: action item {idx} must be an object with owner, task, due."
                )
                continue
            keys = set(item.keys())
            if keys != {"owner", "task", "due"}:
                fixes.append(
                    f"FIX: action item {idx} must have exactly the keys owner, task, due."
                )
                continue
            item_owner = _squash(item["owner"])
            item_task = _strip_terminal(_squash(item["task"]))
            item_due = _iso_date(item["due"])
            if not item_owner:
                fixes.append(f"FIX: action item {idx} needs an owner name.")
            if not item_task:
                fixes.append(f"FIX: action item {idx} needs a task.")
            elif _word_count(item_task) > MAX_TASK_WORDS:
                fixes.append(
                    f"FIX: action item {idx} task is too long. Keep it under {MAX_TASK_WORDS} words."
                )
            fixes.extend(_bad_markup(f"action item {idx} owner", item_owner))
            fixes.extend(_bad_markup(f"action item {idx} task", item_task))
            if item_due is None:
                fixes.append(
                    f'FIX: action item {idx} "due" must be a real date in YYYY-MM-DD form.'
                )
            items.append(
                {"owner": item_owner, "task": item_task, "due": item_due or ""}
            )

    if fixes:
        return None, fixes
    card = {
        "doc_type": doc_type,
        "title": title,
        "date": date,
        "owner": owner,
        "summary": summary,
        "bullets": bullets,
        "action_items": items,
        "status": status,
    }
    return card, []


def _cell(text: str) -> str:
    return text.replace("|", "/")


def render_document(card: dict) -> str:
    """Render the normalized card as a clean publication-grade markdown document."""
    doc_type = card["doc_type"]
    blocks: list[str] = ["# " + _cell(card["title"])]
    blocks.append(
        "\n".join(
            (
                "- **Document:** " + TYPE_LABELS[doc_type],
                "- **Date:** " + card["date"],
                "- **Owner:** " + _cell(card["owner"]),
                "- **Status:** " + STATUS_LABELS[card["status"]],
            )
        )
    )
    blocks.append("## Summary")
    blocks.append(_cell(card["summary"]))
    blocks.append("## " + TYPE_SECTIONS[doc_type])
    if doc_type == "sop":
        blocks.append(
            "\n".join(
                f"{i}. {_cell(b)}" for i, b in enumerate(card["bullets"], start=1)
            )
        )
    else:
        blocks.append("\n".join("- " + _cell(b) for b in card["bullets"]))
    blocks.append("## Action Items")
    rows = ["| # | Owner | Task | Due |", "| --- | --- | --- | --- |"]
    for i, item in enumerate(card["action_items"], start=1):
        rows.append(
            f"| {i} | {_cell(item['owner'])} | {_cell(item['task'])} | {item['due']} |"
        )
    blocks.append("\n".join(rows))
    return "\n\n".join(blocks) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    card, fixes = validate_card(raw)
    if card is None:
        for line in fixes:
            print(line)
        return 1
    print(render_document(card), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
