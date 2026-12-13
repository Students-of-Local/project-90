#!/usr/bin/env python3
"""Deterministic two-layer checker for the hr-resume-rubric-score Project 90 skill.

Layer 1 (`runtime`): reads ONLY the case input (posting, rubric, resume, application) and the
candidate record. It re-derives every number, checks the rubric was copied faithfully, and
enforces that each evidence phrase is a verbatim substring of the case input.
Layer 2 (`grade`):   Layer 1 plus a strict comparison of every extracted fact, every rubric
decision, every score, and the final recommendation against case["expected"].
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

CARD_KEYS = (
    "candidate_name",
    "years_experience",
    "required_skills_found",
    "certifications_found",
    "work_auth",
    "rubric_scores",
)
DERIVED_KEYS = (
    "score",
    "max_score",
    "percentage",
    "mandatory_gate_passed",
    "recommendation",
)
OUTPUT_KEYS = CARD_KEYS + DERIVED_KEYS

CRITERION_RE = re.compile(
    r"^(C\d+)\s*\|\s*weight=(\d+)\s*\|\s*mandatory=(yes|no)\s*\|", re.M
)
MIN_YEARS_RE = re.compile(r"^Minimum years of experience:\s*(\d+)\s*$", re.M)
REQUIRED_SKILLS_RE = re.compile(r"^Required skills:\s*(.+)$", re.M)
PREFERRED_CERTS_RE = re.compile(r"^Preferred certifications:\s*(.+)$", re.M)
RESUME_SPLIT_RE = re.compile(r"^RESUME\s*$", re.M)
APPLICATION_SPLIT_RE = re.compile(r"^APPLICATION\s*$", re.M)
APPLIED_YEARS_RE = re.compile(r"^Total years of experience:\s*(\d+)\s*$", re.M)
AUTH_LINE_RE = re.compile(r"^Work authorization:\s*(.+?)\s*$", re.M)
AUTHORIZED_TEXT = "Authorized without sponsorship"
CENT = Decimal("0.01")
HOLD_BELOW = Decimal("70")
REJECT_BELOW = Decimal("50")


def _flat(text: str) -> str:
    """Whitespace-normalized text: the grounding and evidence comparison space."""
    return " ".join(text.split())


def _parse_record(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, [
            "FIX: Output is empty. Output one raw JSON record with the extracted facts and the scored rubric."
        ]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences. Output ONLY the raw JSON record starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must start with `{` and end with `}` with no prose or headings around it."
        ]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    missing = [key for key in OUTPUT_KEYS if key not in data]
    if missing:
        return None, [f"FIX: Missing required JSON keys: {', '.join(missing)}."]
    extra = sorted(key for key in data if key not in OUTPUT_KEYS)
    if extra:
        return None, [f"FIX: Remove unexpected top-level keys: {', '.join(extra)}."]
    return data, []


def _split_lists(value: str) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()]


def parse_case_input(input_text: str) -> dict[str, Any]:
    """The mechanical parts of the case input: rubric lines, posting facts, and the two blocks."""
    rubric = [
        {"criterion_id": cid, "weight": int(weight), "mandatory": flag == "yes"}
        for cid, weight, flag in CRITERION_RE.findall(input_text)
    ]
    min_years = MIN_YEARS_RE.search(input_text)
    skills = REQUIRED_SKILLS_RE.search(input_text)
    certs = PREFERRED_CERTS_RE.search(input_text)
    name_block = RESUME_SPLIT_RE.split(input_text)
    resume_text = name_block[1] if len(name_block) > 1 else input_text
    application = APPLICATION_SPLIT_RE.split(resume_text)
    resume_body = application[0]
    application_text = application[1] if len(application) > 1 else ""
    applied_years = APPLIED_YEARS_RE.search(application_text)
    auth_line = AUTH_LINE_RE.search(application_text)
    return {
        "rubric": rubric,
        "min_years": int(min_years.group(1)) if min_years else None,
        "required_skills": _split_lists(skills.group(1)) if skills else [],
        "preferred_certs": _split_lists(certs.group(1)) if certs else [],
        "resume_body": resume_body,
        "applied_years": int(applied_years.group(1)) if applied_years else None,
        "authorized": None
        if auth_line is None
        else auth_line.group(1) == AUTHORIZED_TEXT,
    }


def _recompute(scores: dict[str, dict]) -> dict[str, Any]:
    max_score = sum(item["weight"] for item in scores.values())
    score = sum(item["weight"] for item in scores.values() if item["met"])
    gate = all(item["met"] for item in scores.values() if item["mandatory"])
    percentage = (
        (Decimal(score) * 100 / Decimal(max_score)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if max_score
        else Decimal("0.00")
    )
    if not gate or percentage < REJECT_BELOW:
        recommendation = "reject"
    elif percentage < HOLD_BELOW:
        recommendation = "hold"
    else:
        recommendation = "advance"
    return {
        "score": score,
        "max_score": max_score,
        "percentage": percentage,
        "mandatory_gate_passed": gate,
        "recommendation": recommendation,
    }


def _same_percentage(value: Any, expected: Any) -> bool:
    try:
        return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP) == Decimal(
            str(expected)
        ).quantize(CENT, rounding=ROUND_HALF_UP)
    except Exception:
        return False


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_record(output)
    if data is None:
        return fixes

    parsed = parse_case_input(input_text)
    if not parsed["rubric"]:
        return [
            "FIX: The rubric block could not be read; every rubric line needs `C1 | weight=30 | mandatory=yes | <rule>`."
        ]

    name = data["candidate_name"]
    if not isinstance(name, str) or not _flat(name):
        fixes.append(
            "FIX: `candidate_name` must be a non-empty string copied from the name line of the resume."
        )
    elif _flat(name).lower() not in _flat(input_text).lower():
        fixes.append(
            "FIX: `candidate_name` is not the name written at the top of the resume."
        )

    years = data["years_experience"]
    if isinstance(years, bool) or not isinstance(years, int) or years < 0:
        fixes.append(
            "FIX: `years_experience` must be a whole number of years, for example 6."
        )
    elif not re.search(rf"(?<![\d.]){years}(?![\d.])", input_text):
        fixes.append(
            "FIX: `years_experience` is not the number printed on the application line."
        )

    flat_input = _flat(input_text)
    skills = data["required_skills_found"]
    if not isinstance(skills, list) or any(
        not isinstance(item, str) for item in skills
    ):
        fixes.append(
            "FIX: `required_skills_found` must be a JSON list of skill strings."
        )
    else:
        wanted = {item.lower() for item in parsed["required_skills"]}
        for item in skills:
            if item.strip().lower() not in wanted:
                fixes.append(
                    f"FIX: `required_skills_found` contains a skill that the posting does not list as required: {item!r}."
                )
            elif item.strip().lower() not in _flat(parsed["resume_body"]).lower():
                fixes.append(
                    f"FIX: `required_skills_found` lists a skill that the resume text does not show: {item!r}."
                )

    certs = data["certifications_found"]
    if not isinstance(certs, list) or any(not isinstance(item, str) for item in certs):
        fixes.append(
            "FIX: `certifications_found` must be a JSON list of certification strings."
        )
    else:
        wanted = {item.lower() for item in parsed["preferred_certs"]}
        for item in certs:
            if item.strip().lower() not in wanted:
                fixes.append(
                    f"FIX: `certifications_found` contains a certification the posting does not list: {item!r}."
                )
            elif item.strip().lower() not in _flat(parsed["resume_body"]).lower():
                fixes.append(
                    f"FIX: `certifications_found` lists a certification the resume does not show: {item!r}."
                )

    if not isinstance(data["work_auth"], bool):
        fixes.append("FIX: `work_auth` must be a JSON boolean, true or false.")
    elif parsed["authorized"] is not None and data["work_auth"] != parsed["authorized"]:
        fixes.append(
            "FIX: `work_auth` does not match the `Work authorization:` line of the application."
        )

    raw_scores = data["rubric_scores"]
    if not isinstance(raw_scores, dict) or not raw_scores:
        fixes.append(
            "FIX: `rubric_scores` must be an object with one entry per rubric line, keyed by criterion id."
        )
        return fixes

    expected_ids = [item["criterion_id"] for item in parsed["rubric"]]
    missing = [cid for cid in expected_ids if cid not in raw_scores]
    unknown = sorted(cid for cid in raw_scores if cid not in expected_ids)
    if missing:
        fixes.append(f"FIX: `rubric_scores` is missing criteria: {', '.join(missing)}.")
    if unknown:
        fixes.append(
            f"FIX: `rubric_scores` has criteria the rubric does not contain: {', '.join(unknown)}."
        )

    scores: dict[str, dict] = {}
    for line in parsed["rubric"]:
        cid = line["criterion_id"]
        entry = raw_scores.get(cid)
        if not isinstance(entry, dict):
            if cid not in missing:
                fixes.append(
                    f"FIX: `rubric_scores.{cid}` must be an object with weight, mandatory, met, and evidence."
                )
            continue
        absent = [
            key
            for key in ("weight", "mandatory", "met", "evidence")
            if key not in entry
        ]
        if absent:
            fixes.append(
                f"FIX: `rubric_scores.{cid}` is missing fields: {', '.join(absent)}."
            )
            continue
        if entry["weight"] != line["weight"]:
            fixes.append(
                f"FIX: `rubric_scores.{cid}.weight` does not match the weight printed on the {cid} rubric line."
            )
        if entry["mandatory"] is not line["mandatory"]:
            fixes.append(
                f"FIX: `rubric_scores.{cid}.mandatory` does not match the yes/no printed on the {cid} rubric line."
            )
        if not isinstance(entry["met"], bool):
            fixes.append(f"FIX: `rubric_scores.{cid}.met` must be a JSON boolean.")
            continue
        scores[cid] = {
            "weight": line["weight"],
            "mandatory": line["mandatory"],
            "met": entry["met"],
        }
        evidence = entry["evidence"]
        if not isinstance(evidence, str):
            fixes.append(
                f"FIX: `rubric_scores.{cid}.evidence` must be a string copied from the case text."
            )
            continue
        flat_evidence = _flat(evidence)
        if entry["met"] and not flat_evidence:
            fixes.append(
                f"FIX: `rubric_scores.{cid}.evidence` is empty; a met criterion needs the exact words from the case text."
            )
        elif flat_evidence and flat_evidence not in flat_input:
            fixes.append(
                f"FIX: `rubric_scores.{cid}.evidence` is not a verbatim substring of the case text."
            )

    if fixes:
        return fixes

    derived = _recompute(scores)
    if data["score"] != derived["score"]:
        fixes.append(
            "FIX: `score` is not the exact weighted total of the met criteria."
        )
    if data["max_score"] != derived["max_score"]:
        fixes.append("FIX: `max_score` is not the sum of every rubric weight.")
    if not _same_percentage(data["percentage"], derived["percentage"]):
        fixes.append(
            "FIX: `percentage` is not score divided by max_score times one hundred, rounded to two decimals."
        )
    if data["mandatory_gate_passed"] is not derived["mandatory_gate_passed"]:
        fixes.append(
            "FIX: `mandatory_gate_passed` must be true only when every mandatory criterion is met."
        )
    if data["recommendation"] != derived["recommendation"]:
        fixes.append(
            "FIX: `recommendation` does not follow the gate and percentage thresholds."
        )
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    for key in (
        "candidate_name",
        "years_experience",
        "work_auth",
        "score",
        "max_score",
        "mandatory_gate_passed",
        "recommendation",
    ):
        if data[key] != exp[key]:
            errors.append(f"FAIL: {key}={data[key]!r} expected {exp[key]!r}")

    for key in ("required_skills_found", "certifications_found"):
        got = {str(item).strip().lower() for item in data[key]}
        want = {str(item).strip().lower() for item in exp[key]}
        if got != want:
            errors.append(f"FAIL: {key}={sorted(got)} expected {sorted(want)}")

    for cid, want in sorted(exp["rubric_scores"].items()):
        entry = data["rubric_scores"].get(cid, {})
        if not isinstance(entry, dict) or bool(entry.get("met")) != bool(want["met"]):
            errors.append(
                f"FAIL: rubric_scores.{cid}.met={entry.get('met')!r} expected {want['met']!r}"
            )

    if not _same_percentage(data["percentage"], exp["percentage"]):
        errors.append(
            f"FAIL: percentage={data['percentage']!r} expected {exp['percentage']!r}"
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
