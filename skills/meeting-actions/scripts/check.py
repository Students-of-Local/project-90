#!/usr/bin/env python3
"""Deterministic two-layer checker for the meeting-actions Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and candidate output (strict JSON
schema, non-empty actions, grounded non-vague owners, valid ISO dates >= Meeting Date,
valid priority, grounded blockers, and priority/date sort order).
Layer 2 (`grade`):   runs Layer 1 + hidden ground-truth assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

REQUIRED_ITEM_KEYS = {"owner", "action", "due_date", "priority", "blocker"}
ALLOWED_PRIORITIES = {"high", "medium", "low"}
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MEETING_DATE_RE = re.compile(r"Meeting\s+Date\s*:\s*(\d{4}-\d{2}-\d{2})", re.I)

VAGUE_OWNERS = {
    "team", "everyone", "all", "anyone", "someone", "somebody", "tbd", "unknown",
    "n/a", "na", "none", "null", "unassigned", "staff", "group", "eng",
    "engineering", "ops", "legal", "security", "marketing", "sales", "qa",
    "product", "design", "devops", "devsecops", "finance", "hr", "it",
    "support", "people", "company", "committee", "leadership", "both",
}

HONORIFICS = {"dr", "mr", "ms", "mrs", "miss", "prof", "jr", "sr"}

NULL_BLOCKER_STRINGS = {
    "", "none", "null", "nil", "n/a", "na", "no", "no blocker",
    "no blockers", "none stated", "-",
}
PAST_STATUS_ACTION_RE = re.compile(
    r"^(?:i\s+|we\s+)?(?:already|finished|completed|submitted|merged|closed|archived|rolled\s+back)\b|"
    r"\balready\s+(?:archived|closed|merged|submitted|completed|finished|sent|rotated|deployed|reconciled|resolved)\b|"
    r"\b(?:yesterday|earlier\s+today|completely\s+resolved|builds\s+are\s+green)\b",
    re.I,
)
IMPACT_NOT_BLOCKER_RE = re.compile(
    r"\b(?:can't\s+ship|cannot\s+ship|outage|is\s+broken|"
    r"whenever\s+i['’]?m\s+free|when\s+(?:i['’]?m\s+)?free|spare\s+hour|"
    r"no\s+(?:rush|deadline|set\s+deadline)|low[- ]priority)\b|"
    r"^\s*by\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|mon|tue|wed|thu|fri|sat|sun|eow|eod|tomorrow|today|\d)",
    re.I,
)
CHITCHAT_NON_ACTION_RE = re.compile(
    r"\b(?:none\s+assigned|not\s+assigned|ping\s+me\s+when|let\s+me\s+know\s+when)\b|none\?",
    re.I,
)
META_HEADER_LABELS = {
    "meeting date", "attendees", "participants", "channel", "date", "topic", "subject",
}
SPEAKER_LINE_RE = re.compile(
    r"^\s*(?:\[\d{1,2}:\d{2}\]\s*)?([A-Z][A-Za-z0-9'.-]+(?:\s+[A-Z][A-Za-z0-9'.-]+){0,3})\s*:\s*(.+)$"
)
URGENT_CUE_RE = re.compile(
    r"\b(?:urgent|asap|p-?0|p-?1|critical|emergency|outage|tonight|today|eod|"
    r"crashing|crash|can't\s+ship|cannot\s+ship|depends\s+on|blocking\s+launch|"
    r"launch\s+blocker|(?:launch|release|review|ship(?:ping)?)\s+is\s+blocked|blocked\s+until|"
    r"immediately|prod(?:uction)?\s+(?:down|outage)|expired|dropping|blocker|blocks|freeze)\b",
    re.I,
)
STRONG_HIGH_CUE_RE = re.compile(
    r"\b(?:urgent|asap|p-?0|p-?1|critical|emergency|"
    r"(?:frontend\s+)?freeze\s+depends\s+on|"
    r"(?:launch|release|review|ship(?:ping)?)\s+is\s+blocked\s+until|"
    r"blocks?\s+(?:the\s+)?(?:mobile\s+|prod(?:uction)?\s+)?launch)\b",
    re.I,
)
FUTURE_COMMIT_RE = re.compile(
    r"\bI(?:'ll|’ll|\s+will)\s+(?:still\s+|also\s+)?(?!let\s+you\s+know\b|ping\b)[a-z]+",
    re.I,
)
DECLINE_CUE_RE = re.compile(
    r"\b(?:sorry|can't|cannot|unavailable|ooo|out\s+of\s+office|buried|oh\s+wait|"
    r"tied\s+up|could\s+you\s+(?:own|take)|instead\s+of\s+me)\b",
    re.I,
)
ACTION_STOPWORDS = {
    "with", "from", "that", "this", "will", "have", "need", "your", "their",
    "before", "after", "into", "over", "about", "when", "then", "also",
    "still", "just", "only", "once", "until", "more", "some",
    "the", "and", "for", "but", "not", "you", "all", "are", "was", "has",
    "had", "can", "did", "out", "new", "old", "now", "use", "due",
}

BLOCKER_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "waiting", "blocked",
    "pending", "needs", "need", "until", "once", "before", "after", "upon",
    "still", "into", "over", "about", "being", "on", "by", "of", "to", "in",
    "at", "an", "a", "is", "are", "as", "or", "no", "if", "it", "be", "has",
    "have", "get", "getting", "due",
}


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ['FIX: Output is empty. Output one raw JSON object `{"actions": [...]}`.']
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences (```json / ```). Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must start with `{` and end with `}` with no prose before or after."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ['FIX: Top-level JSON value must be an object `{"actions": [...]}`.']
    return data, []


def _parse_meeting_date(input_text: str) -> date | None:
    m = MEETING_DATE_RE.search(input_text)
    if not m:
        return None
    try:
        y, mo, d = (int(p) for p in m.group(1).split("-"))
        return date(y, mo, d)
    except ValueError:
        return None


def _owner_tokens(name: str) -> list[str]:
    raw_toks = re.findall(r"[A-Za-z0-9'-]+", name.lower())
    out: list[str] = []
    for tok in raw_toks:
        clean = tok.strip("'-")
        if not clean or clean in HONORIFICS:
            continue
        if len(clean) >= 2:
            out.append(clean)
    return out


def _token_in_text(tok: str, input_text: str) -> bool:
    pat = rf"(?<![A-Za-z0-9]){re.escape(tok)}(?![A-Za-z0-9])"
    return re.search(pat, input_text, re.I) is not None


def _blocker_grounded(blocker: str, input_text: str) -> bool:
    input_low = input_text.lower()
    tokens = [
        t for t in re.findall(r"[a-z0-9]+", blocker.lower())
        if len(t) >= 2 and t not in BLOCKER_STOPWORDS
    ]
    if not tokens:
        return False
    for tok in tokens:
        if len(tok) <= 3:
            if _token_in_text(tok, input_text):
                return True
        else:
            if tok in input_low or (len(tok) >= 5 and tok.rstrip("s") in input_low):
                return True
    return False


def _extract_utterances(input_text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for line in input_text.splitlines():
        m = SPEAKER_LINE_RE.match(line)
        if not m:
            continue
        speaker = " ".join(m.group(1).strip().split())
        if speaker.lower() in META_HEADER_LABELS:
            continue
        out.append((speaker, m.group(2).strip()))
    return out


def _action_tokens(text: str) -> set[str]:
    return {
        t for t in re.findall(r"[a-z0-9]+", text.lower())
        if len(t) >= 3 and t not in ACTION_STOPWORDS
    }


def _owner_related_lines(owner: str, utterances: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    owner_toks = _owner_tokens(owner)
    spoken = [utt for spk, utt in utterances if _owner_matches(spk, owner)]
    related = list(spoken)
    for spk, utt in utterances:
        if _owner_matches(spk, owner):
            continue
        if any(_token_in_text(t, utt) for t in owner_toks):
            related.append(utt)
    return spoken, related


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    if set(data.keys()) != {"actions"}:
        missing = sorted({"actions"} - set(data.keys()))
        extra = sorted(set(data.keys()) - {"actions"})
        if missing:
            fixes.append(f"FIX: Missing required top-level key(s): {', '.join(missing)}.")
        if extra:
            fixes.append(f"FIX: Remove unexpected top-level key(s): {', '.join(extra)}.")
        return fixes

    actions = data["actions"]
    if not isinstance(actions, list):
        return ["FIX: `actions` must be a JSON array `[...]`."]
    if len(actions) == 0:
        return [
            "FIX: No action items extracted (`actions` is empty). Re-read the transcript for explicit "
            "future commitments assigned to a named person and include them."
        ]

    meeting_date = _parse_meeting_date(input_text)
    utterances = _extract_utterances(input_text)
    sort_keys: list[tuple[int, str]] = []
    can_check_sort = True
    valid_items: list[tuple[int, str, str, str, str | None]] = []

    for idx, item in enumerate(actions, start=1):
        if not isinstance(item, dict):
            fixes.append(f"FIX: actions[{idx}] must be a JSON object.")
            can_check_sort = False
            continue

        missing = sorted(REQUIRED_ITEM_KEYS - set(item.keys()))
        extra = sorted(set(item.keys()) - REQUIRED_ITEM_KEYS)
        if missing or extra:
            fixes.append(
                f"FIX: actions[{idx}] must have exact keys owner, action, due_date, priority, blocker "
                f"(missing={missing}, extra={extra})."
            )
            can_check_sort = False
            continue

        owner = item["owner"]
        if not isinstance(owner, str) or not owner.strip():
            fixes.append(f"FIX: actions[{idx}].owner must be a non-empty string.")
        else:
            owner_clean = " ".join(owner.strip().split())
            if owner_clean.lower() in VAGUE_OWNERS:
                fixes.append(
                    f"FIX: actions[{idx}].owner {owner_clean!r} is vague or a group name; "
                    "use the specific named person from the transcript."
                )
            else:
                toks = _owner_tokens(owner_clean)
                if not toks or any(not _token_in_text(t, input_text) for t in toks):
                    fixes.append(
                        f"FIX: actions[{idx}].owner {owner_clean!r} is not grounded in the transcript. "
                        "Use the exact name of an attendee or speaker from the transcript."
                    )

        action = item["action"]
        if not isinstance(action, str) or len(action.strip()) < 4:
            fixes.append(f"FIX: actions[{idx}].action must be a concise non-empty task description.")
        elif isinstance(owner, str) and action.strip().lower() == owner.strip().lower():
            fixes.append(f"FIX: actions[{idx}].action must describe the task, not repeat the owner name.")
        elif PAST_STATUS_ACTION_RE.search(action.strip()):
            fixes.append(
                f"FIX: actions[{idx}] ({action!r}) looks like a past completed status update, not a future commitment. Remove it."
            )
        elif CHITCHAT_NON_ACTION_RE.search(action.strip()):
            fixes.append(
                f"FIX: actions[{idx}] ({action!r}) looks like casual chatter rather than a committed action item. Remove it."
            )

        due = item["due_date"]
        if due is not None:
            if not isinstance(due, str) or not ISO_DATE_RE.match(due):
                fixes.append(
                    f"FIX: actions[{idx}].due_date must be strict ISO `YYYY-MM-DD` or `null`, got {due!r}."
                )
                can_check_sort = False
            else:
                try:
                    y, mo, d = (int(p) for p in due.split("-"))
                    parsed_due = date(y, mo, d)
                    if meeting_date is not None and parsed_due < meeting_date:
                        fixes.append(
                            f"FIX: actions[{idx}].due_date {due!r} is earlier than Meeting Date "
                            f"{meeting_date.isoformat()!r}. Check relative weekday/month resolution."
                        )
                except ValueError:
                    fixes.append(f"FIX: actions[{idx}].due_date {due!r} is not a real calendar date.")
                    can_check_sort = False

        prio = item["priority"]
        if not isinstance(prio, str) or prio not in ALLOWED_PRIORITIES:
            fixes.append(
                f"FIX: actions[{idx}].priority must be \"high\", \"medium\", or \"low\", got {prio!r}."
            )
            can_check_sort = False

        blocker = item["blocker"]
        if blocker is not None:
            if not isinstance(blocker, str):
                fixes.append(f"FIX: actions[{idx}].blocker must be a string or `null`.")
            else:
                b_clean = blocker.strip()
                if b_clean.lower() in NULL_BLOCKER_STRINGS:
                    fixes.append(
                        f"FIX: actions[{idx}].blocker is {blocker!r}; use JSON `null` when there is no blocker."
                    )
                elif IMPACT_NOT_BLOCKER_RE.search(b_clean):
                    fixes.append(
                        f"FIX: actions[{idx}].blocker {b_clean!r} describes why the task is urgent (impact), NOT an external waiting-on dependency. Set `blocker` to `null`."
                    )
                elif not _blocker_grounded(b_clean, input_text):
                    fixes.append(
                        f"FIX: actions[{idx}].blocker {b_clean!r} is not grounded in the transcript. "
                        "Only cite an explicit waiting-on dependency from the transcript, or set `null`."
                    )

        if can_check_sort and isinstance(prio, str) and prio in ALLOWED_PRIORITIES:
            sort_keys.append((PRIORITY_ORDER[prio], due if isinstance(due, str) else "9999-99-99"))

        if isinstance(owner, str) and owner.strip() and isinstance(action, str) and isinstance(prio, str):
            owner_clean_for_ctx = " ".join(owner.strip().split())
            due_str = due if isinstance(due, str) else None
            valid_items.append((idx, owner_clean_for_ctx, action.strip(), prio, due_str))
            if utterances and any(_owner_matches(spk, owner_clean_for_ctx) for spk, _ in utterances):
                spoken_lines, related_lines = _owner_related_lines(owner_clean_for_ctx, utterances)
                # Guard 1: Owner-utterance grounding check
                act_toks = _action_tokens(action)
                if len(utterances) >= 2 and act_toks:
                    joined_rel_raw = " ".join(related_lines)
                    joined_rel = joined_rel_raw.lower()
                    has_overlap = any(
                        (_token_in_text(tok, joined_rel_raw) if len(tok) == 3 else tok in joined_rel)
                        or (len(tok) >= 5 and tok[:5] in joined_rel)
                        for tok in act_toks
                    )
                    if not has_overlap:
                        fixes.append(
                            f"FIX: actions[{idx}] assigns {action!r} to {owner_clean_for_ctx}, but {owner_clean_for_ctx}'s lines in the transcript do not commit to that task — check which speaker actually said \"I'll ...\" for this task."
                        )
                # Check owner's own lines + lines addressing owner before any other "I'll" commitment
                prio_lines = list(spoken_lines)
                for utt in related_lines:
                    if utt not in prio_lines and not re.search(r"\bi['’]?ll\b", utt, re.I):
                        prio_lines.append(utt)
                sentences: list[str] = []
                for line in prio_lines:
                    sentences.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip())
                matched_sents = (
                    [s for s in sentences if act_toks & _action_tokens(s)]
                    if len(sentences) > 1 and act_toks
                    else sentences
                )
                if not matched_sents:
                    matched_sents = sentences
                # Guard 2: Priority isolation guard (high -> medium when owner lines lack urgent cue & not due today, OR matched sentence explicitly states medium/low priority)
                explicit_non_high = any(re.search(r"\b(?:low|medium)[- ]priority\b", s, re.I) for s in matched_sents)
                if prio == "high" and (
                    explicit_non_high
                    or (
                        (meeting_date is None or due_str != meeting_date.isoformat())
                        and prio_lines
                        and not any(URGENT_CUE_RE.search(line) for line in prio_lines)
                    )
                ):
                    fixes.append(
                        f"FIX: actions[{idx}] ({owner_clean_for_ctx}) has priority=\"high\" but {owner_clean_for_ctx}'s own lines have no urgent/P0/P1/critical/emergency/today/launch-blocker cue — set priority to \"medium\" (a normal \"waiting on / blocked by\" dependency does NOT make a task high priority)."
                    )
                if prio != "high" and matched_sents:
                    if any(
                        STRONG_HIGH_CUE_RE.search(s) and not re.search(r"\b(?:low|medium)[- ]priority\b", s, re.I)
                        for s in matched_sents
                    ):
                        fixes.append(
                            f"FIX: actions[{idx}] ({owner_clean_for_ctx}) cites an explicit urgency or launch/freeze-blocker cue in that sentence — set `priority` to \"high\"."
                        )
                if (
                    due_str is not None
                    and matched_sents
                    and any(re.search(r"\b(?:no\s+(?:firm\s+)?date|no\s+(?:set\s+)?deadline|when(?:ever)?\s+(?:i['’]?m\s+)?free)\b", s, re.I) for s in matched_sents)
                    and not any(re.search(r"\b(?:today|tonight|eod|tomorrow|eow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{4}-\d{2}-\d{2})\b", s, re.I) for s in matched_sents)
                ):
                    fixes.append(
                        f"FIX: actions[{idx}] ({owner_clean_for_ctx}) explicitly states no date / no deadline — set `due_date` to `null`."
                    )
                if (
                    blocker is not None
                    and isinstance(blocker, str)
                    and blocker.strip()
                    and blocker.strip().lower() not in NULL_BLOCKER_STRINGS
                    and related_lines
                    and _blocker_grounded(blocker.strip(), input_text)
                    and not _blocker_grounded(blocker.strip(), " ".join(related_lines))
                ):
                    fixes.append(
                        f"FIX: actions[{idx}] ({owner_clean_for_ctx}) blocker {blocker.strip()!r} is not in {owner_clean_for_ctx}'s lines — expected null unless {owner_clean_for_ctx} explicitly stated that waiting-on dependency."
                    )

    # Guard 3: Declined handoff check across pairs
    if utterances and len(valid_items) >= 2:
        for a_i in range(len(valid_items)):
            idx_a, own_a, act_a, _, _ = valid_items[a_i]
            toks_a = _action_tokens(act_a)
            for b_i in range(a_i + 1, len(valid_items)):
                idx_b, own_b, act_b, _, _ = valid_items[b_i]
                if _owner_matches(own_a, own_b):
                    continue
                toks_b = _action_tokens(act_b)
                if len(toks_a & toks_b) < 2:
                    continue
                spk_a, _ = _owner_related_lines(own_a, utterances)
                spk_b, _ = _owner_related_lines(own_b, utterances)
                decl_a = any(DECLINE_CUE_RE.search(line) for line in spk_a)
                decl_b = any(DECLINE_CUE_RE.search(line) for line in spk_b)
                if decl_a and not decl_b:
                    fixes.append(
                        f"FIX: {own_a} declined/handed off this task — remove actions[{idx_a}] ({own_a}) and keep only final owner {own_b}."
                    )
                elif decl_b and not decl_a:
                    fixes.append(
                        f"FIX: {own_b} declined/handed off this task — remove actions[{idx_b}] ({own_b}) and keep only final owner {own_a}."
                    )

    # Guard 4: Commitment-count conservation per speaker
    if utterances:
        expected_by_speaker: dict[str, int] = {}
        for spk, utt in utterances:
            spk_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", utt) if s.strip()]
            cnt = 0
            for sent in spk_sents:
                if DECLINE_CUE_RE.search(sent) or CHITCHAT_NON_ACTION_RE.search(sent):
                    continue
                if re.search(r"\bi\s+(?:already|finished|completed|merged|deployed|closed|sent)\b", sent, re.I):
                    continue
                if FUTURE_COMMIT_RE.search(sent):
                    cnt += 1
            if cnt > 0:
                matched_key = next((k for k in expected_by_speaker if _owner_matches(k, spk)), None)
                key = matched_key or spk
                expected_by_speaker[key] = expected_by_speaker.get(key, 0) + cnt
        total_expected_commits = sum(expected_by_speaker.values())
        if len(valid_items) < total_expected_commits:
            for spk_key, exp_cnt in expected_by_speaker.items():
                got_cnt = sum(1 for _, own_i, *_ in valid_items if _owner_matches(own_i, spk_key))
                if got_cnt < exp_cnt:
                    fixes.append(
                        f"FIX: Transcript has {exp_cnt} distinct future \"I'll ...\" commitment(s) by {spk_key}, but only {got_cnt} item(s) were extracted for {spk_key}. Include every distinct future commitment as its own action object."
                    )

    if can_check_sort and len(sort_keys) == len(actions) and sort_keys != sorted(sort_keys):
        fixes.append(
            "FIX: `actions` must be sorted by `priority` (\"high\", \"medium\", \"low\") "
            "then earliest `due_date` (`null` last)."
        )

    return fixes


def _owner_matches(got_owner: str, exp_owner: str) -> bool:
    got_toks = _owner_tokens(got_owner)
    exp_toks = _owner_tokens(exp_owner)
    if not got_toks or not exp_toks:
        return False
    if got_toks == exp_toks:
        return True
    if len(got_toks) == 1 and got_toks[0] == exp_toks[0]:
        return True
    if len(exp_toks) == 1 and exp_toks[0] == got_toks[0]:
        return True
    return False


def _kw_matches(text_lower: str, kw_spec: str) -> bool:
    return any(alt.strip().lower() in text_lower for alt in str(kw_spec).split("|"))


def _pair_errors(got: dict[str, Any], exp: dict[str, Any], exp_idx: int) -> list[str]:
    errs: list[str] = []
    if not _owner_matches(got["owner"], exp["owner"]):
        errs.append(f"expected[{exp_idx}] owner={got['owner']!r} expected {exp['owner']!r}")
    if got["due_date"] != exp["due_date"]:
        errs.append(f"expected[{exp_idx}] due_date={got['due_date']!r} expected {exp['due_date']!r}")
    if got["priority"] != exp["priority"]:
        errs.append(f"expected[{exp_idx}] priority={got['priority']!r} expected {exp['priority']!r}")

    exp_bk = exp.get("blocker_keywords")
    if not exp_bk:
        if got["blocker"] is not None:
            errs.append(f"expected[{exp_idx}] blocker={got['blocker']!r} expected null")
    else:
        if not got["blocker"]:
            errs.append(f"expected[{exp_idx}] blocker=null expected keywords {exp_bk}")
        else:
            b_low = got["blocker"].lower()
            missing_bk = [kw for kw in exp_bk if not _kw_matches(b_low, kw)]
            if missing_bk:
                errs.append(f"expected[{exp_idx}] blocker={got['blocker']!r} missing keywords {missing_bk}")

    a_low = got["action"].lower()
    missing_act = [kw for kw in exp.get("action_keywords", []) if not _kw_matches(a_low, kw)]
    if missing_act:
        errs.append(f"expected[{exp_idx}] action={got['action']!r} missing keywords {missing_act}")
    return errs


def _find_best_matching(got_actions: list[dict[str, Any]], exp_actions: list[dict[str, Any]]) -> list[str]:
    n = len(exp_actions)
    pair_cache: list[list[list[str]]] = [
        [_pair_errors(got_actions[gi], exp_actions[ei], ei + 1) for gi in range(n)]
        for ei in range(n)
    ]

    if n <= 7:
        used = [False] * n
        best_score = 10**9
        best_errors: list[str] = []

        def dfs(ei: int, score: int, cur_errs: list[str]) -> bool:
            nonlocal best_score, best_errors
            if score >= best_score:
                return False
            if ei == n:
                best_score = score
                best_errors = list(cur_errs)
                return score == 0
            for gi in range(n):
                if used[gi]:
                    continue
                errs = pair_cache[ei][gi]
                used[gi] = True
                if dfs(ei + 1, score + len(errs), cur_errs + errs):
                    used[gi] = False
                    return True
                used[gi] = False
            return False

        dfs(0, 0, [])
        return best_errors

    # Greedy fallback for unexpectedly large lists (> 7 items)
    used_g: set[int] = set()
    total_errs: list[str] = []
    for ei in range(n):
        candidates = [(len(pair_cache[ei][gi]), gi) for gi in range(n) if gi not in used_g]
        _cnt, best_gi = min(candidates)
        used_g.add(best_gi)
        total_errs.extend(pair_cache[ei][best_gi])
    return total_errs


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    got_actions = data["actions"]
    exp_actions = case["expected"]["actions"]

    if len(got_actions) != len(exp_actions):
        return [f"FAIL: extracted {len(got_actions)} action(s), expected {len(exp_actions)}"]

    match_errs = _find_best_matching(got_actions, exp_actions)
    return [f"FAIL: {e}" for e in match_errs]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(str(case["input"]), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
