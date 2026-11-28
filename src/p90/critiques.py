"""Deterministic generator and validator for Project 90 critiques and objections docs.

Reads the single structured source (`docs/critiques.json`) and read-only X snapshot
(`docs/critiques/x-posts-snapshot-2026-11-28.json`) to render:
  - `docs/OBJECTIONS.md` (scholastic disputation in a scholarly register)
  - `docs/CRITIQUES.md` (raw critique log with Appendices A and B)

Pure Python stdlib (zero external dependencies).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from p90.clairvoyance import (
    clairvoyance_dir,
    compute_clairvoyance_stats,
    render_cards_classified_csv,
    render_limitations_paragraph_md,
    render_reclassification_log_md,
    render_summary_md,
    render_summary_tables_md,
    validate_clairvoyance_artifacts,
)

VALID_VERDICTS = frozenset({"valid", "partly_valid", "not_valid", "untested"})
VALID_STATUSES = frozenset(
    {
        "implemented_in_this_pr",
        "decided_pending",
        "rebutted_with_evidence",
        "untested",
        "open",
    }
)
NOTE_TOKEN_RE = re.compile(r"\{\{note:(\d+)\}\}")
HANDLE_RE = re.compile(r"(?<![A-Za-z0-9_])@[A-Za-z0-9_]+")
LONG_ID_RE = re.compile(r"\b\d{18,20}\b")
FN_REF_RE = re.compile(r"\[\^(\d+)\]")

VERDICT_LABELS = {
    "valid": "Valid",
    "partly_valid": "Partly valid",
    "not_valid": "Not valid",
    "untested": "Untested",
}

STATUS_LABELS = {
    "implemented_in_this_pr": "Implemented in this PR",
    "decided_pending": "Decided (pending)",
    "rebutted_with_evidence": "Rebutted with evidence",
    "untested": "Untested",
    "open": "Open",
}


def _eastern_tz():
    try:
        return ZoneInfo("America/New_York")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=-5))


def format_utc_and_et(utc_iso: str) -> tuple[str, str]:
    """Convert an ISO-8601 UTC string (e.g. '2026-11-28T13:04:25Z') to (UTC, ET) display strings."""
    raw = utc_iso.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt_utc = datetime.fromisoformat(raw).astimezone(timezone.utc)
    dt_et = dt_utc.astimezone(_eastern_tz())
    tz_abbr = dt_et.tzname() or "ET"
    # Normalize EST/EDT to ET when formatting human-readable Eastern time
    et_label = "ET" if tz_abbr in {"EST", "EDT"} else tz_abbr

    utc_str = dt_utc.strftime("%Y-%m-%d %H:%M:%S UTC")
    hour12 = dt_et.hour % 12 or 12
    ampm = "AM" if dt_et.hour < 12 else "PM"
    et_str = f"{dt_et.strftime('%Y-%m-%d')} {hour12}:{dt_et.strftime('%M:%S')} {ampm} {et_label}"
    return utc_str, et_str


def load_critiques_data(root: Path) -> tuple[dict[str, Any], dict[str, Any], dict[str, dict[str, Any]]]:
    """Load docs/critiques.json and its referenced X posts snapshot."""
    critiques_path = root / "docs" / "critiques.json"
    critiques = json.loads(critiques_path.read_text(encoding="utf-8"))
    snapshot_path = root / critiques["snapshot_path"]
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    posts_by_id = {str(p["id"]): p for p in snapshot.get("posts", [])}
    return critiques, snapshot, posts_by_id


def _verify_quote_substring(quote: str, post_text: str) -> bool:
    """Return True iff quote (or its '[…]'-separated segments) are contiguous ordered substrings of post_text."""
    parts = [part.strip() for part in quote.split("[…]")]
    if not parts or any(not p for p in parts):
        return False
    cursor = 0
    for part in parts:
        idx = post_text.find(part, cursor)
        if idx == -1:
            return False
        cursor = idx + len(part)
    return True


def _collect_note_order(critiques: dict[str, Any]) -> list[str]:
    """Assign deterministic footnote numbers in order of first appearance in OBJECTIONS.md."""
    order: list[str] = []
    seen: set[str] = set()

    def add(post_id: str) -> None:
        pid = str(post_id)
        if pid not in seen:
            seen.add(pid)
            order.append(pid)

    def scan_text(text: str) -> None:
        for pid in NOTE_TOKEN_RE.findall(text):
            add(pid)

    doc = critiques["document"]
    for pid in doc.get("method_post_ids", []):
        add(pid)
    scan_text(doc.get("method_paragraph", ""))

    for q in critiques.get("questions", []):
        for obj in q.get("objections", []):
            for qt in obj.get("quotes", []):
                add(qt["post_id"])
            scan_text(obj.get("argument", ""))
            scan_text(obj.get("internal_facts", ""))
        otc = q.get("on_the_contrary")
        if otc:
            scan_text(otc.get("text", ""))
            for qt in otc.get("quotes", []):
                add(qt["post_id"])
            for pid in otc.get("cited_post_ids", []):
                add(pid)
        iat = q.get("i_answer_that") or {}
        for para in iat.get("paragraphs", []):
            scan_text(para)
        for pid in iat.get("cited_post_ids", []):
            add(pid)
        for rep in q.get("replies", []):
            scan_text(rep.get("text", ""))
            for pid in rep.get("cited_post_ids", []):
                add(pid)

    return order


def _resolve_note_tokens(text: str, note_map: dict[str, int]) -> str:
    def _repl(match: re.Match[str]) -> str:
        pid = match.group(1)
        if pid not in note_map:
            raise KeyError(f"Unregistered source note post_id: {pid}")
        return f"[^{note_map[pid]}]"

    return NOTE_TOKEN_RE.sub(_repl, text)


def _escape_table_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _load_clairvoyance_context(root: Path) -> tuple[dict[str, Any] | None, list[dict[str, Any]] | None, dict[str, Any] | None]:
    cdir = clairvoyance_dir(root)
    cards_path = cdir / "cards.json"
    outcomes_path = cdir / "outcomes-classified.json"
    if not (cards_path.is_file() and outcomes_path.is_file()):
        return None, None, None
    cards = json.loads(cards_path.read_text(encoding="utf-8"))
    data = json.loads(outcomes_path.read_text(encoding="utf-8"))
    stats = compute_clairvoyance_stats(data, cards)
    return data, cards, stats


def _expand_dynamic_tokens(text: str, note_map: dict[str, int], clairvoyance_stats: dict[str, Any] | None) -> str:
    resolved = _resolve_note_tokens(text, note_map)
    if clairvoyance_stats is None:
        return resolved
    cc = clairvoyance_stats["class_counts"]
    n_out = clairvoyance_stats["total_outcomes"]
    prose_summary = (
        f"Across the {n_out} outcomes ({clairvoyance_stats['total_cards']} role cards): "
        f"**{clairvoyance_stats['checkable_count']}/{n_out} ({clairvoyance_stats['checkable_count'] / n_out * 100:.1f}%)** "
        f"formulated as checkable candidates (`checkable = true`), while **{cc['not_checkable']} ({cc['not_checkable'] / n_out * 100:.1f}%)** "
        f"were classified `not_checkable` (`judgment_or_relationship`: {clairvoyance_stats['not_checkable_reasons'].get('judgment_or_relationship', 0)}, "
        f"`physical_action`: {clairvoyance_stats['not_checkable_reasons'].get('physical_action', 0)}, "
        f"`subjective_quality`: {clairvoyance_stats['not_checkable_reasons'].get('subjective_quality', 0)}, "
        f"`no_ground_truth`: {clairvoyance_stats['not_checkable_reasons'].get('no_ground_truth', 0)}, "
        f"`requires_private_data`: {clairvoyance_stats['not_checkable_reasons'].get('requires_private_data', 0)}). "
        f"Of the {clairvoyance_stats['checkable_count']} checkable candidates, **{cc['no_llm_needed']} ({cc['no_llm_needed'] / n_out * 100:.1f}%)** "
        f"are backed by **direct-match** executed frozen stdlib `code_only` baselines ({clairvoyance_stats['distinct_baseline_scripts']} scripts, "
        f"dev {clairvoyance_stats['dev_total_failures']}/{clairvoyance_stats['dev_total_instances']} & fresh validation "
        f"{clairvoyance_stats['val_total_failures']}/{clairvoyance_stats['val_total_instances']} failures) and are excluded from the LLM claim as `no_llm_needed` "
        f"(replacing the earlier overstated {clairvoyance_stats['prior_no_llm_needed_count']}/{n_out} figure, which had credited {clairvoyance_stats['pattern_proxy_count']} pattern proxies). "
        f"The remaining checkable candidates comprise **{cc['small_model_skill_or_tool']} ({cc['small_model_skill_or_tool'] / n_out * 100:.1f}%)** "
        f"triaged as `small_model_skill_or_tool` ({clairvoyance_stats['small_model_non_scriptable_count']} non-scriptable messy-text/constrained-drafting candidates plus "
        f"{clairvoyance_stats['unmeasured_scriptable_count']} unmeasured scriptable candidates flagged `scriptable_candidate_unmeasured = true`, including the "
        f"{clairvoyance_stats['pattern_proxy_count']} pattern-proxy rows) and **{cc['needs_larger_model']} ({cc['needs_larger_model'] / n_out * 100:.1f}%)** "
        f"triaged as `needs_larger_model`. "
        f"In the O*NET 31.0 lexical mapping, **{clairvoyance_stats['mapped_cards_count']}/200** cards matched an O*NET occupation title "
        f"({clairvoyance_stats['unmapped_cards_count']}/200 left unmatched), with {clairvoyance_stats['cards_with_taxonomy_match']} cards intersecting Project 90's 686-kind DWA taxonomy "
        f"and {clairvoyance_stats['cards_with_p90_family_match']} linking via IWA prefix to existing P90 standards families."
    )
    reply_summary = (
        f"On this 600-outcome sample, {clairvoyance_stats['checkable_count']}/600 ({clairvoyance_stats['checkable_count'] / n_out * 100:.1f}%) "
        f"yielded checkable candidates: {cc['no_llm_needed']} direct-match measured `no_llm_needed` "
        f"(dev {clairvoyance_stats['dev_total_failures']}/{clairvoyance_stats['dev_total_instances']} & fresh validation "
        f"{clairvoyance_stats['val_total_failures']}/{clairvoyance_stats['val_total_instances']} failures across {clairvoyance_stats['distinct_baseline_scripts']} frozen scripts; "
        f"down from an earlier overstated {clairvoyance_stats['prior_no_llm_needed_count']}/600 after separating {clairvoyance_stats['pattern_proxy_count']} pattern proxies), "
        f"{cc['small_model_skill_or_tool']} hypothesized `small_model_skill_or_tool` ({clairvoyance_stats['small_model_non_scriptable_count']} non-scriptable + "
        f"{clairvoyance_stats['unmeasured_scriptable_count']} unmeasured scriptable candidates), "
        f"{cc['needs_larger_model']} hypothesized `needs_larger_model`, and {cc['not_checkable']} `not_checkable`. "
        f"O*NET 31.0 lexical mapping matched {clairvoyance_stats['mapped_cards_count']}/200 cards ({clairvoyance_stats['unmapped_cards_count']} unmatched)."
    )
    tables_md = render_summary_tables_md(clairvoyance_stats)
    limitations_md = render_limitations_paragraph_md(clairvoyance_stats)
    return (
        resolved.replace("{{clairvoyance_prose_summary}}", prose_summary)
        .replace("{{clairvoyance_reply_summary}}", reply_summary)
        .replace("{{clairvoyance_tables}}", tables_md)
        .replace("{{clairvoyance_limitations}}", limitations_md)
    )


def render_objections_md(
    critiques: dict[str, Any],
    posts_by_id: dict[str, dict[str, Any]],
    clairvoyance_stats: dict[str, Any] | None = None,
) -> str:
    """Render docs/OBJECTIONS.md deterministically from critiques.json and snapshot."""
    doc = critiques["document"]
    note_order = _collect_note_order(critiques)
    note_map = {pid: idx for idx, pid in enumerate(note_order, start=1)}

    lines: list[str] = [
        f"# {doc['title']}",
        "",
        f"**Status:** {doc['status_line']}",
        "",
        f"**Date:** {doc['date']}",
        "",
        _expand_dynamic_tokens(doc["method_paragraph"], note_map, clairvoyance_stats),
        "",
    ]

    for q in critiques["questions"]:
        q_num = q["number"]
        prop = q["proposition"].rstrip("?")
        if q_num == len(critiques["questions"]) and q.get("theme") == "Falsification and Replication":
            heading = f"## Question {q_num}. Falsification and Replication — {prop}?"
        else:
            heading = f"## Question {q_num}. {prop}?"
        lines.extend([heading, ""])

        for obj in q["objections"]:
            lines.extend([f"### Objection {obj['number']}.", ""])
            if obj["source_type"] == "internal":
                src = obj.get("internal_source", "Internal audit")
                lines.append(f"{obj['argument']} (*{src}*)")
                lines.append("")
                if obj.get("internal_facts"):
                    lines.append(_expand_dynamic_tokens(obj["internal_facts"], note_map, clairvoyance_stats))
                    lines.append("")
            else:
                lines.append(_expand_dynamic_tokens(obj["argument"], note_map, clairvoyance_stats))
                lines.append("")
                for qt in obj.get("quotes", []):
                    n = note_map[str(qt["post_id"])]
                    role_prefix = "Context: " if qt.get("role") == "context" else ""
                    lines.append(f"> {role_prefix}\"{qt['quote']}\" [^{n}]")
                    lines.append("")

        otc = q.get("on_the_contrary")
        if otc:
            lines.extend(["### On the contrary,", ""])
            lines.append(_expand_dynamic_tokens(otc["text"], note_map, clairvoyance_stats))
            lines.append("")

        lines.extend(["### I answer that,", ""])
        for para in q["i_answer_that"]["paragraphs"]:
            lines.append(_expand_dynamic_tokens(para, note_map, clairvoyance_stats))
            lines.append("")

        for rep in q["replies"]:
            verdict_lbl = VERDICT_LABELS[rep["verdict"]]
            status_lbl = STATUS_LABELS[rep["status"]]
            lines.extend(
                [
                    f"### Reply to Objection {rep['objection_number']}.",
                    "",
                    f"*Verdict: {verdict_lbl} (`{rep['verdict']}`) · Status: {status_lbl} (`{rep['status']}`)*",
                    "",
                    _expand_dynamic_tokens(rep["text"], note_map, clairvoyance_stats),
                    "",
                ]
            )

    source_note_quotes: dict[str, str] = {}
    for q in critiques.get("questions", []):
        otc = q.get("on_the_contrary") or {}
        otc_text = otc.get("text", "")
        for qt in otc.get("quotes", []):
            pid = str(qt["post_id"])
            if qt["quote"] not in otc_text and pid not in source_note_quotes:
                source_note_quotes[pid] = qt["quote"]

    lines.extend(["## Source notes", ""])
    for idx, pid in enumerate(note_order, start=1):
        post = posts_by_id[pid]
        utc_str, et_str = format_utc_and_et(post["created_utc"])
        quote_suffix = f' — "{source_note_quotes[pid]}"' if pid in source_note_quotes else ""
        lines.append(
            f"{idx}. `@{post['handle']}`, post `{post['id']}`, {utc_str} ({et_str}), "
            f"[{post['url']}]({post['url']}){quote_suffix}."
        )
    lines.append("")

    lines.extend(["## Open questions we cannot yet answer", ""])
    for idx, item in enumerate(critiques["open_questions"], start=1):
        lines.append(f"{idx}. **{item['title']}.** {item['statement']}")
    lines.append("")

    return "\n".join(lines)


def render_critiques_md(
    critiques: dict[str, Any],
    snapshot: dict[str, Any],
    posts_by_id: dict[str, dict[str, Any]],
    clairvoyance_stats: dict[str, Any] | None = None,
) -> str:
    """Render docs/CRITIQUES.md (raw critique log + Task-card exhibit section + Appendix A + Appendix B)."""
    doc = critiques["document"]
    retrieved_utc = snapshot.get("retrieved", "")
    # Parse YYYY-MM-DDTHH:MMZ if seconds omitted
    ret_norm = retrieved_utc
    if re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}Z$", ret_norm):
        ret_norm = ret_norm[:-1] + ":00Z"
    ret_utc_str, ret_et_str = format_utc_and_et(ret_norm)

    verdict_counts = {v: 0 for v in ("valid", "partly_valid", "not_valid", "untested")}
    status_counts = {
        s: 0
        for s in (
            "implemented_in_this_pr",
            "decided_pending",
            "rebutted_with_evidence",
            "untested",
            "open",
        )
    }
    total_obj = 0
    for q in critiques["questions"]:
        for rep in q["replies"]:
            verdict_counts[rep["verdict"]] += 1
            status_counts[rep["status"]] += 1
            total_obj += 1

    lines: list[str] = [
        "# Raw Critique Log",
        "",
        f"**Status:** {doc['status_line']}",
        "",
        f"**Date:** {doc['date']} · **Snapshot:** `{critiques['snapshot_path']}` (retrieved {ret_utc_str} / {ret_et_str}) · **Structured source:** `docs/critiques.json`",
        "",
        "This log records every external X post retrieved in the read-only snapshot alongside internal baseline-audit objections, mapped to its verdict, response, and implementation status. The scholarly disputation synthesized from the same structured source lives in [`docs/OBJECTIONS.md`](OBJECTIONS.md).",
        "",
        "## Summary Counts",
        "",
        "| Dimension | Breakdown |",
        "| --- | --- |",
        (
            f"| Verdicts ({total_obj} objections) | "
            + ", ".join(f"`{k}`: {verdict_counts[k]}" for k in ("valid", "partly_valid", "not_valid", "untested"))
            + " |"
        ),
        (
            f"| Statuses ({total_obj} objections) | "
            + ", ".join(
                f"`{k}`: {status_counts[k]}"
                for k in (
                    "implemented_in_this_pr",
                    "decided_pending",
                    "rebutted_with_evidence",
                    "untested",
                    "open",
                )
            )
            + " |"
        ),
        f"| Appendix A (non-critical posts) | {len(critiques['appendix_a'])} posts |",
        f"| Appendix B (open questions) | {len(critiques['open_questions'])} items |",
        "",
    ]

    for q in critiques["questions"]:
        lines.extend(
            [
                f"## Question {q['number']}: {q['theme']}",
                "",
                "| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |",
                "| --- | --- | --- | --- | --- | --- | --- | --- |",
            ]
        )
        replies_by_obj = {rep["objection_number"]: rep for rep in q["replies"]}
        for obj in q["objections"]:
            rep = replies_by_obj[obj["number"]]
            claim = _escape_table_cell(obj["argument"])
            resp = _escape_table_cell(rep["short_response"])
            verdict = f"`{rep['verdict']}`"
            status = f"`{rep['status']}`"
            if obj["source_type"] == "internal":
                src = _escape_table_cell(obj.get("internal_source", "Internal audit"))
                lines.append(
                    f"| {obj['number']} | internal | — | {src} | {claim} | {verdict} | {resp} | {status} |"
                )
            else:
                for qt in obj.get("quotes", []):
                    pid = str(qt["post_id"])
                    post = posts_by_id[pid]
                    role_tag = " *(context)*" if qt.get("role") == "context" else ""
                    q_cell = _escape_table_cell(f"\"{qt['quote']}\"") + role_tag
                    lines.append(
                        f"| {obj['number']} | `{pid}` | `@{post['handle']}` | {q_cell} | {claim} | {verdict} | {resp} | {status} |"
                    )
        lines.append("")

    if clairvoyance_stats is not None:
        lines.extend(
            [
                "## Task-card exhibit: classification",
                "",
                "Summary recomputed directly from [`docs/critiques/clairvoyance/outcomes-classified.json`](critiques/clairvoyance/outcomes-classified.json) and [`docs/critiques/clairvoyance/cards.json`](critiques/clairvoyance/cards.json) (Clairvoyance Artisan Cards exhibit by hatcher, `clairvoyanceai.com`, from a critic's examples; full narrative and baseline table in [`docs/critiques/clairvoyance/SUMMARY.md`](critiques/clairvoyance/SUMMARY.md); audit reclassification log in [`docs/critiques/clairvoyance/RECLASSIFICATION-LOG.md`](critiques/clairvoyance/RECLASSIFICATION-LOG.md)). Primary unit of analysis: 600 outcomes across 200 role cards; candidates are model-drafted and unreviewed; only direct-match `no_llm_needed` outcomes are empirically measured.",
                "",
                render_limitations_paragraph_md(clairvoyance_stats),
                "",
                render_summary_tables_md(clairvoyance_stats),
                "",
                f"- **O*NET 31.0 lexical mapping:** {clairvoyance_stats['mapped_cards_count']}/200 cards matched, {clairvoyance_stats['unmapped_cards_count']}/200 unmatched (lexical mapping only, not a validated crosswalk); {clairvoyance_stats['cards_with_taxonomy_match']} matched cards intersect `taxonomy-kinds.tsv` and {clairvoyance_stats['cards_with_p90_family_match']} link to P90 standards families.",
                "",
            ]
        )

    lines.extend(
        [
            "## Appendix A — Replies Reviewed and Judged Not Critical",
            "",
            "Every non-`@baney75` post in the snapshot that was not classified as a primary critique is listed below with its disposition reason (including supportive assertions and hardware proposals cross-referenced in Questions 2 and 8).",
            "",
            "| Post ID | Handle | Timestamp (UTC / ET) | Reason |",
            "| --- | --- | --- | --- |",
        ]
    )
    for item in critiques["appendix_a"]:
        pid = str(item["post_id"])
        post = posts_by_id[pid]
        utc_str, et_str = format_utc_and_et(post["created_utc"])
        reason = _escape_table_cell(item["reason"])
        lines.append(f"| `{pid}` | `@{post['handle']}` | {utc_str} / {et_str} | {reason} |")
    lines.append("")

    lines.extend(
        [
            "## Appendix B — Open Critiques We Cannot Yet Answer",
            "",
        ]
    )
    for idx, item in enumerate(critiques["open_questions"], start=1):
        lines.append(f"{idx}. **{item['title']}.** {item['statement']}")
    lines.append("")

    return "\n".join(lines)


def strip_source_notes_section(objections_md: str) -> str:
    """Return docs/OBJECTIONS.md with the '## Source notes' section removed."""
    lines = objections_md.splitlines()
    out: list[str] = []
    in_source_notes = False
    for line in lines:
        if line.strip() == "## Source notes":
            in_source_notes = True
            continue
        if in_source_notes and line.startswith("## "):
            in_source_notes = False
        if not in_source_notes:
            out.append(line)
    return "\n".join(out)


def validate_critiques_data(
    critiques: dict[str, Any],
    snapshot: dict[str, Any],
    posts_by_id: dict[str, dict[str, Any]],
    objections_md: str,
) -> list[str]:
    """Run all semantic, quote, privacy/citation, verdict/status, and coverage checks."""
    errors: list[str] = []
    objection_post_ids: set[str] = set()
    seen_obj_nums: set[int] = set()

    for q in critiques.get("questions", []):
        q_num = q.get("number")
        q_obj_nums: set[int] = set()

        for obj in q.get("objections", []):
            onum = obj["number"]
            if onum in seen_obj_nums:
                errors.append(f"Duplicate objection number {onum}")
            seen_obj_nums.add(onum)
            q_obj_nums.add(onum)

            if obj["source_type"] == "x_post":
                quotes = obj.get("quotes") or []
                if not quotes:
                    errors.append(f"Q{q_num} Objection {onum}: x_post objection has no quotes")
                for qt in quotes:
                    pid = str(qt["post_id"])
                    if pid not in posts_by_id:
                        errors.append(f"Q{q_num} Objection {onum}: unknown post_id {pid}")
                        continue
                    objection_post_ids.add(pid)
                    if not _verify_quote_substring(qt["quote"], posts_by_id[pid]["text"]):
                        errors.append(
                            f"Q{q_num} Objection {onum}: quote for post {pid} is not an exact contiguous substring "
                            f"(or '[…]'-joined substrings) of snapshot text"
                        )

        otc = q.get("on_the_contrary")
        if otc:
            for qt in otc.get("quotes", []):
                pid = str(qt["post_id"])
                if pid not in posts_by_id:
                    errors.append(f"Q{q_num} On the contrary: unknown post_id {pid}")
                elif not _verify_quote_substring(qt["quote"], posts_by_id[pid]["text"]):
                    errors.append(
                        f"Q{q_num} On the contrary: quote for post {pid} is not an exact contiguous substring"
                    )

        reply_obj_nums: set[int] = set()
        for rep in q.get("replies", []):
            ronum = rep["objection_number"]
            reply_obj_nums.add(ronum)
            verdict = rep.get("verdict")
            status = rep.get("status")
            if verdict not in VALID_VERDICTS:
                errors.append(f"Q{q_num} Reply {ronum}: invalid verdict {verdict!r}")
            if status not in VALID_STATUSES:
                errors.append(f"Q{q_num} Reply {ronum}: invalid status {status!r}")
            if status == "rebutted_with_evidence":
                ev_list = rep.get("evidence") or []
                has_valid_ev = any(
                    bool(ev.get("url")) or (bool(ev.get("path")) and bool(ev.get("sha")))
                    for ev in ev_list
                )
                if not has_valid_ev:
                    errors.append(
                        f"Q{q_num} Reply {ronum}: status 'rebutted_with_evidence' requires at least one evidence item "
                        "with 'url' or ('path' + 'sha')"
                    )
        if q_obj_nums != reply_obj_nums:
            errors.append(
                f"Q{q_num}: objection numbers {sorted(q_obj_nums)} do not match reply numbers {sorted(reply_obj_nums)}"
            )

    # Appendix A checks + complete non-@baney75 coverage
    appendix_a_ids: set[str] = set()
    for item in critiques.get("appendix_a", []):
        pid = str(item["post_id"])
        if pid in appendix_a_ids:
            errors.append(f"Appendix A: duplicate post_id {pid}")
        if pid not in posts_by_id:
            errors.append(f"Appendix A: unknown post_id {pid}")
            continue
        if posts_by_id[pid]["handle"].lower() == "baney75":
            errors.append(f"Appendix A: should not contain author post {pid} (@baney75)")
        appendix_a_ids.add(pid)

    non_author_ids = {
        str(p["id"]) for p in snapshot.get("posts", []) if p.get("handle", "").lower() != "baney75"
    }
    covered_ids = objection_post_ids | appendix_a_ids
    missing_ids = sorted(non_author_ids - covered_ids)
    if missing_ids:
        errors.append(
            f"Unclassified non-@baney75 snapshot post(s) missing from objections and Appendix A: {missing_ids}"
        )

    # Check rule (b): outside Source notes, OBJECTIONS.md contains no @handle and no post id
    body_outside_notes = strip_source_notes_section(objections_md)
    handles_found = HANDLE_RE.findall(body_outside_notes)
    if handles_found:
        errors.append(
            f"OBJECTIONS.md contains @handle token(s) outside Source notes: {sorted(set(handles_found))}"
        )
    ids_found = [pid for pid in posts_by_id if pid in body_outside_notes]
    if ids_found:
        errors.append(
            f"OBJECTIONS.md contains snapshot post id(s) outside Source notes: {sorted(ids_found)}"
        )
    long_ids_found = LONG_ID_RE.findall(body_outside_notes)
    if long_ids_found:
        errors.append(
            f"OBJECTIONS.md contains 18-20 digit id(s) outside Source notes: {sorted(set(long_ids_found))}"
        )

    # Verify footnote markers match Source notes entries
    note_order = _collect_note_order(critiques)
    expected_nums = {str(i) for i in range(1, len(note_order) + 1)}
    referenced_nums = set(FN_REF_RE.findall(body_outside_notes))
    if referenced_nums != expected_nums:
        errors.append(
            f"Footnote reference mismatch: referenced={sorted(referenced_nums)} vs notes={sorted(expected_nums)}"
        )

    return errors


def build_critiques_docs(root: Path) -> tuple[Path, Path]:
    """Validate structured source and write OBJECTIONS.md, CRITIQUES.md, and Clairvoyance derived docs."""
    critiques, snapshot, posts_by_id = load_critiques_data(root)
    cl_data, cl_cards, cl_stats = _load_clairvoyance_context(root)
    objections_md = render_objections_md(critiques, posts_by_id, clairvoyance_stats=cl_stats)
    critiques_md = render_critiques_md(critiques, snapshot, posts_by_id, clairvoyance_stats=cl_stats)

    errors = validate_critiques_data(critiques, snapshot, posts_by_id, objections_md)
    if errors:
        raise ValueError("Critiques validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

    if cl_data is not None and cl_cards is not None:
        cdir = clairvoyance_dir(root)
        (cdir / "cards-classified.csv").write_text(render_cards_classified_csv(cl_data, cl_cards), encoding="utf-8")
        (cdir / "SUMMARY.md").write_text(render_summary_md(cl_data, cl_cards), encoding="utf-8")
        (cdir / "RECLASSIFICATION-LOG.md").write_text(render_reclassification_log_md(cl_data), encoding="utf-8")
        cl_errors = validate_clairvoyance_artifacts(root)
        if cl_errors:
            raise ValueError("Clairvoyance validation failed:\n" + "\n".join(f"  - {e}" for e in cl_errors))

    obj_path = root / "docs" / "OBJECTIONS.md"
    cri_path = root / "docs" / "CRITIQUES.md"
    obj_path.write_text(objections_md, encoding="utf-8")
    cri_path.write_text(critiques_md, encoding="utf-8")
    return obj_path, cri_path


def check_critiques_docs(root: Path) -> list[str]:
    """Validate rules (a)-(e), Clairvoyance artifacts/baselines, snapshot coverage, and file sync."""
    critiques, snapshot, posts_by_id = load_critiques_data(root)
    _cl_data, _cl_cards, cl_stats = _load_clairvoyance_context(root)
    expected_obj = render_objections_md(critiques, posts_by_id, clairvoyance_stats=cl_stats)
    expected_cri = render_critiques_md(critiques, snapshot, posts_by_id, clairvoyance_stats=cl_stats)

    errors = validate_critiques_data(critiques, snapshot, posts_by_id, expected_obj)
    errors.extend(validate_clairvoyance_artifacts(root))

    obj_path = root / "docs" / "OBJECTIONS.md"
    cri_path = root / "docs" / "CRITIQUES.md"

    if not obj_path.is_file():
        errors.append("Missing generated file: docs/OBJECTIONS.md")
    elif obj_path.read_text(encoding="utf-8") != expected_obj:
        errors.append("docs/OBJECTIONS.md is out of sync with docs/critiques.json (run `python -m p90 critiques build`)")

    if not cri_path.is_file():
        errors.append("Missing generated file: docs/CRITIQUES.md")
    elif cri_path.read_text(encoding="utf-8") != expected_cri:
        errors.append("docs/CRITIQUES.md is out of sync with docs/critiques.json (run `python -m p90 critiques build`)")

    return errors
