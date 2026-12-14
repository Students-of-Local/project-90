#!/usr/bin/env python3
"""Two-layer checker for the healthcare and education brief family skill.

Layer 1, runtime: reads the case brief and the rendered result only. It verifies the envelope,
checks that the task id matches the brief's private key signature, re-proves every copied value,
count, id, entity and date from that brief, and verifies all domain tie-outs. It never reads the
expected answer, and its FIX lines name the rule that failed, never a value.

Layer 2, grade: runs layer 1, then dispatches on the task id to one of twenty task-specific
graders that compare the result against the case expected result.

Both a positional phase (runtime or grade) and --mode are accepted. Pure standard library.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from pathlib import Path
from typing import Any

# --- BODY BEGIN ---
TASK_IDS: tuple[str, ...] = (
    "assignment-rubric-gap-check",
    "biostats-power-calc",
    "buffer-recipe-scale",
    "clinical-trial-criteria-json",
    "cloze-anki-from-notes",
    "curriculum-prereq-dag",
    "dilution-molarity-calc",
    "eob-cpt-reconcile",
    "equation-sheet-extract",
    "exam-schedule-conflicts",
    "fasta-header-normalize",
    "glossary-quiz-match",
    "gpa-transcript-calc",
    "journal-format-checklist",
    "lab-notebook-methods",
    "lab-range-flag-table",
    "lab-report-data-table",
    "lecture-slide-key-terms",
    "med-schedule-ics",
    "microscopy-file-rename",
)

# One private parameter key per task. A copied card that carries another task's key cannot be
# solved as this task, which powers the mechanical misroute fix.
SIGNATURES: dict[str, frozenset[str]] = {
    "assignment-rubric-gap-check": frozenset({"minc"}),
    "biostats-power-calc": frozenset({"drop"}),
    "buffer-recipe-scale": frozenset({"base_ml"}),
    "clinical-trial-criteria-json": frozenset({"incl"}),
    "cloze-anki-from-notes": frozenset({"deck"}),
    "curriculum-prereq-dag": frozenset({"planseq"}),
    "dilution-molarity-calc": frozenset({"stock_m"}),
    "eob-cpt-reconcile": frozenset({"claim"}),
    "equation-sheet-extract": frozenset({"eqs"}),
    "exam-schedule-conflicts": frozenset({"exam"}),
    "fasta-header-normalize": frozenset({"fasta"}),
    "glossary-quiz-match": frozenset({"quiz"}),
    "gpa-transcript-calc": frozenset({"prior_cr"}),
    "journal-format-checklist": frozenset({"abslim"}),
    "lab-notebook-methods": frozenset({"notebook"}),
    "lab-range-flag-table": frozenset({"refunit"}),
    "lab-report-data-table": frozenset({"theory"}),
    "lecture-slide-key-terms": frozenset({"lec"}),
    "med-schedule-ics": frozenset({"freq"}),
    "microscopy-file-rename": frozenset({"assay"}),
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INT_RE = re.compile(r"^[+-]?\d+$")
DEC_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")
AGE_RE = re.compile(r"^(\d{1,3})-(\d{1,3})$")
TEMP_RE = re.compile(r"^(\d{1,3})C$")
ROW_LABELS = ("rows", "recs", "records", "items")
SKIP_PREFIXES = ("task:", "task id:", "task_id:", "task=", "task_id=", "task id=")
PLACEHOLDER_FIX = "FIX: copy real data lines from the brief, never angle-bracket placeholders"

GPA_POINTS = {
    "A": Decimal("4.0"),
    "A-": Decimal("3.7"),
    "B+": Decimal("3.3"),
    "B": Decimal("3.0"),
    "B-": Decimal("2.7"),
    "C+": Decimal("2.3"),
    "C": Decimal("2.0"),
    "D": Decimal("1.0"),
    "F": Decimal("0.0"),
}
FREQ_COUNTS = {"once": 1, "twice": 2, "three": 3}


class SkillError(Exception):
    """A card that cannot be rendered exactly."""

    def __init__(self, messages: list[str]):
        super().__init__("; ".join(messages))
        self.messages = messages


def _fail(message: str) -> None:
    raise SkillError([message])


def _norm_key(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _clean(line: Any) -> str:
    text = str(line).strip()
    while text[:2] in ("- ", "* ", "+ "):
        text = text[2:].strip()
    return text


def _pairs(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for part in str(text).split("|"):
        item = part.strip()
        if not item:
            continue
        if "=" in item:
            key, value = item.split("=", 1)
        elif ":" in item:
            key, value = item.split(":", 1)
        else:
            key, value = item, ""
        key = _norm_key(key)
        if key:
            out.append((key, value.strip()))
    return out


class Brief:
    """Entity, as-of date, parameter map and record list parsed from copied lines."""

    def __init__(self, entity: str, as_of: str, params: dict[str, str], records: list[dict[str, str]]):
        self.entity = entity
        self.as_of = as_of
        self.params = params
        self.records = records

    def need(self, *names: str) -> str:
        key = _norm_key(names[0])
        value = self.params.get(key, "")
        if value == "":
            _fail("FIX: the brief is missing the " + key + " value.")
        return value


def _assign_header(brief_parts: dict[str, str], key: str, value: str) -> bool:
    if key == "entity":
        if not brief_parts["entity"]:
            brief_parts["entity"] = value
        return True
    if key in ("as_of", "as_of_date", "date"):
        if not brief_parts["as_of"]:
            brief_parts["as_of"] = value
        return True
    return False


def _parse_brief(lines: list[str]) -> Brief:
    header = {"entity": "", "as_of": ""}
    params: dict[str, str] = {}
    records: list[dict[str, str]] = []
    seen = 0
    for raw in lines:
        line = _clean(raw)
        if not line:
            continue
        if "<" in line or ">" in line:
            _fail(PLACEHOLDER_FIX)
        seen += 1
        low = line.lower()
        if any(low.startswith(prefix) for prefix in SKIP_PREFIXES):
            continue
        match = re.match(r"^([A-Za-z][A-Za-z0-9 _-]{0,24})\s*[:=]\s*(.*)$", line)
        label = _norm_key(match.group(1)) if match else ""
        body = match.group(2).strip() if match else line
        if label == "entity" or label in ("doc", "case", "brief"):
            parts = body.split("|")
            head = parts[0].strip()
            if label == "entity" and head and "=" not in head and ":" not in head:
                if not header["entity"]:
                    header["entity"] = head
                head_pairs = _pairs("|".join(parts[1:]))
            else:
                head_pairs = _pairs(body)
            for key, value in head_pairs:
                if not _assign_header(header, key, value):
                    params.setdefault(key, value)
            continue
        if label in ROW_LABELS:
            for part in body.split(";"):
                item = part.strip()
                if not item:
                    continue
                fields = item.split("|")
                row_id = fields[0].strip()
                if not row_id:
                    _fail("FIX: every record line needs a row id before the first pipe.")
                record: dict[str, str] = {"_id": row_id}
                for key, value in _pairs("|".join(fields[1:])):
                    record[key] = value
                records.append(record)
            continue
        if ":" not in line and "=" not in line:
            # A copied cue or heading carries no data: ignore it instead of rejecting the card.
            continue
        if label in ("params", "rules", "const", "extras", "settings"):
            pairs = _pairs(body)
        else:
            pairs = _pairs(line)
        for key, value in pairs:
            if not _assign_header(header, key, value):
                params.setdefault(key, value)
    if not seen:
        _fail("FIX: card lines are empty.")
    if not header["entity"]:
        _fail("FIX: entity line is missing.")
    if DATE_RE.fullmatch(header["as_of"]) is None:
        _fail("FIX: as-of date must be YYYY-MM-DD.")
    if not params:
        _fail("FIX: data line is missing.")
    return Brief(header["entity"], header["as_of"], params, records)


def _card_keys(brief: Brief) -> set[str]:
    keys = set(brief.params)
    for record in brief.records:
        keys.update(record)
    keys.discard("_id")
    return keys


def _check_signature(task_id: str, brief: Brief) -> None:
    keys = _card_keys(brief)
    if SIGNATURES[task_id] <= keys:
        return
    matches = [other for other in TASK_IDS if SIGNATURES[other] <= keys]
    if len(matches) == 1:
        other = matches[0]
        _fail("FIX: copied lines match " + other + " keys, set task_id to " + other)
    _fail("FIX: copied lines are missing the " + sorted(SIGNATURES[task_id])[0] + " key.")


def _as_int(text: str, label: str) -> int:
    raw = str(text).strip()
    if INT_RE.fullmatch(raw) is None:
        _fail("FIX: " + label + " must be a whole number.")
    return int(raw)


def _as_dec(text: str, label: str) -> Decimal:
    raw = str(text).strip()
    if DEC_RE.fullmatch(raw) is None:
        _fail("FIX: " + label + " must be a number.")
    return Decimal(raw)


def _q(value: Decimal, places: int) -> str:
    return str(value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def _ceil(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _csv(text: str) -> list[str]:
    return [part.strip() for part in str(text).split(",") if part.strip()]


def _as_yes(text: str) -> bool:
    return str(text).strip().lower() in ("yes", "true", "y", "1", "on")


# --- CORE BEGIN ---


def _solve_assignment_rubric_gap_check(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    words = _as_int(p.get("words", ""), "words")
    cites = _as_int(p.get("cites", ""), "cites")
    pages = _as_int(p.get("pages", ""), "pages")
    minw = _as_int(p.get("minw", ""), "minw")
    maxp = _as_int(p.get("maxp", ""), "maxp")
    minc = _as_int(p.get("minc", ""), "minc")
    need = _csv(p.get("need", ""))
    nfig = _csv(p.get("nfig", ""))
    secs = _csv(p.get("secs", ""))
    figs = _csv(p.get("figs", ""))
    missing_sections = [name for name in need if name not in secs]
    missing_figures = [name for name in nfig if name not in figs]
    gaps: list[str] = []
    if pages > maxp:
        gaps.append("pages_over")
    if cites < minc:
        gaps.append("cites_below")
    if words < minw:
        gaps.append("words_below")
    if missing_sections:
        gaps.append("sections_missing")
    if missing_figures:
        gaps.append("figures_missing")
    values = {
        "words": words,
        "cites": cites,
        "pages": pages,
        "missing_sections": missing_sections,
        "missing_figures": missing_figures,
        "gaps": gaps,
    }
    checks = {
        "words_ok": words >= minw,
        "pages_ok": pages <= maxp,
        "cites_ok": cites >= minc,
        "sections_ok": not missing_sections,
        "figures_ok": not missing_figures,
    }
    checks["ready"] = all(checks.values())
    return values, checks


def _solve_biostats_power_calc(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    za = _as_dec(p.get("za", ""), "za")
    zb = _as_dec(p.get("zb", ""), "zb")
    sd = _as_dec(p.get("sd", ""), "sd")
    delta = _as_dec(p.get("delta", ""), "delta")
    drop = _as_int(p.get("drop", ""), "drop")
    if delta <= 0 or sd <= 0:
        _fail("FIX: sd and delta must be positive.")
    if drop < 0 or drop >= 100:
        _fail("FIX: drop must be 0 to 99.")
    n = _ceil(Decimal(2) * ((za + zb) ** 2) * (sd ** 2) / (delta ** 2))
    per = _ceil(Decimal(n) / (Decimal(1) - Decimal(drop) / Decimal(100)))
    values = {
        "n_per_arm": n,
        "drop_pct": drop,
        "recruit_per_arm": per,
        "total_recruit": 2 * per,
    }
    checks = {"n_positive": n > 0, "drop_in_range": 0 <= drop < 100}
    return values, checks


def _solve_buffer_recipe_scale(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    base = _as_dec(p.get("base_ml", ""), "base_ml")
    target = _as_dec(p.get("target_ml", ""), "target_ml")
    mw = _as_dec(p.get("mw", ""), "mw")
    molarity = _as_dec(p.get("molarity", ""), "molarity")
    salt = p.get("salt", "")
    if base <= 0 or target <= 0 or mw <= 0:
        _fail("FIX: base_ml, target_ml and mw must be positive.")
    if not rows:
        _fail("FIX: record lines are missing.")
    if not salt:
        _fail("FIX: the brief is missing the salt value.")
    factor = target / base
    scaled: list[dict[str, str]] = []
    salt_grams = ""
    for record in rows:
        grams = _as_dec(record.get("g", ""), "g")
        text = _q(grams * factor, 3)
        scaled.append({"reagent": record["_id"], "g": text})
        if record["_id"] == salt:
            salt_grams = text
    if not salt_grams:
        _fail("FIX: the salt reagent has no record line.")
    moles = Decimal(salt_grams) / mw
    found = moles / (target / Decimal(1000))
    values = {
        "base_ml": _q(base, 0),
        "target_ml": _q(target, 0),
        "factor": _q(factor, 3),
        "rows": scaled,
        "salt": salt,
        "molarity": _q(found, 3),
    }
    checks = {
        "molarity_ok": abs(found - molarity) <= Decimal("0.0005"),
        "all_rows_scaled": len(scaled) == len(rows),
    }
    return values, checks


def _solve_clinical_trial_criteria_json(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    age = p.get("age", "")
    sex = p.get("sex", "")
    incl = [part.strip() for part in p.get("incl", "").split(";") if part.strip()]
    excl = [part.strip() for part in p.get("excl", "").split(";") if part.strip()]
    match = AGE_RE.fullmatch(age.strip())
    if match is None:
        _fail("FIX: age must read low-high, for example 18-75.")
    age_min, age_max = int(match.group(1)), int(match.group(2))
    if not sex:
        _fail("FIX: the brief is missing the sex value.")
    if not incl:
        _fail("FIX: the brief is missing the incl value.")
    values = {
        "age_min": age_min,
        "age_max": age_max,
        "sex": sex,
        "inclusion": incl,
        "exclusion": excl,
        "clause_count": len(incl) + len(excl),
    }
    checks = {
        "age_ok": 0 <= age_min <= age_max <= 120,
        "sex_ok": sex in ("F", "M", "ALL"),
    }
    return values, checks


def _solve_cloze_anki_from_notes(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    deck = p.get("deck", "")
    if not deck:
        _fail("FIX: the brief is missing the deck value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    cards: list[dict[str, str]] = []
    for record in rows:
        term = record["_id"]
        definition = record.get("def", "")
        if not definition:
            _fail("FIX: every card needs a def field.")
        text = definition + " {{c1::" + term + "}}"
        cards.append({"term": term, "text": text})
    values = {"deck": deck, "cards": cards, "card_count": len(cards)}
    checks = {
        "braces_ok": all(card["text"].count("{{c1::") == 1 and card["text"].endswith("}}") for card in cards),
        "no_tabs": all("\t" not in card["text"] for card in cards),
    }
    return values, checks


def _solve_curriculum_prereq_dag(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    plan = p.get("planseq", "")
    cap = _as_int(p.get("cap", ""), "cap")
    if not plan or ":" not in plan:
        _fail("FIX: plan must read term:course,course;term:course.")
    if not rows:
        _fail("FIX: record lines are missing.")
    credits: dict[str, int] = {}
    prereq: dict[str, str] = {}
    for record in rows:
        credits[record["_id"]] = _as_int(record.get("cr", ""), "cr")
        prereq[record["_id"]] = record.get("pre", "none")
    terms: list[dict[str, Any]] = []
    term_of: dict[str, int] = {}
    violations: list[str] = []
    total = 0
    index = 0
    for block in plan.split(";"):
        block = block.strip()
        if not block:
            continue
        if ":" not in block:
            _fail("FIX: plan must read term:course,course;term:course.")
        name, body = block.split(":", 1)
        courses = _csv(body)
        term_credits = 0
        for course in courses:
            if course not in credits:
                violations.append("unknown:" + course)
                continue
            term_of[course] = index
            term_credits += credits[course]
        total += term_credits
        if term_credits > cap:
            violations.append("over:" + name.strip())
        terms.append({"term": name.strip(), "courses": courses, "credits": term_credits})
        index += 1
    for course, before in prereq.items():
        if course not in term_of:
            continue
        if before == "none":
            continue
        if before not in term_of:
            violations.append("prereq:" + course)
        elif term_of[before] >= term_of[course]:
            violations.append("prereq:" + course)
    values = {"terms": terms, "total_credits": total, "violations": violations}
    checks = {
        "credits_ok": not any(item.startswith("over:") for item in violations),
        "prereq_ok": not any(item.startswith("prereq:") for item in violations),
    }
    return values, checks


def _solve_dilution_molarity_calc(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    stock = _as_dec(p.get("stock_m", ""), "stock_m")
    target = _as_dec(p.get("target_m", ""), "target_m")
    final = _as_dec(p.get("final_ml", ""), "final_ml")
    if stock <= 0 or target <= 0 or final <= 0:
        _fail("FIX: stock_m, target_m and final_ml must be positive.")
    if target > stock:
        _fail("FIX: target_m must not exceed stock_m.")
    stock_ml = (target * final / stock).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    solvent_ml = final - stock_ml
    c1v1 = (stock * stock_ml).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    c2v2 = (target * final).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    values = {
        "stock_m": _q(stock, 3),
        "target_m": _q(target, 3),
        "final_ml": _q(final, 0),
        "stock_ml": str(stock_ml),
        "solvent_ml": str(solvent_ml),
        "c1v1": str(c1v1),
        "c2v2": str(c2v2),
    }
    checks = {
        "product_ok": abs(c1v1 - c2v2) <= Decimal("0.001"),
        "volume_ok": stock_ml + solvent_ml == final,
    }
    return values, checks


def _solve_eob_cpt_reconcile(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    claim = p.get("claim", "")
    if not claim:
        _fail("FIX: the brief is missing the claim value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    out_rows: list[dict[str, str]] = []
    totals = {"billed": Decimal(0), "allowed": Decimal(0), "adjust": Decimal(0), "plan": Decimal(0), "patient": Decimal(0)}
    ties = True
    for record in rows:
        billed = _as_dec(record.get("billed", ""), "billed")
        allowed = _as_dec(record.get("allowed", ""), "allowed")
        plan = _as_dec(record.get("plan", ""), "plan")
        patient = _as_dec(record.get("patient", ""), "patient")
        adjust = billed - allowed
        if plan + patient != allowed:
            ties = False
        out_rows.append(
            {
                "cpt": record["_id"],
                "billed": str(billed.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "allowed": str(allowed.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "adjust": str(adjust.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "plan": str(plan.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                "patient": str(patient.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            }
        )
        totals["billed"] += billed
        totals["allowed"] += allowed
        totals["adjust"] += adjust
        totals["plan"] += plan
        totals["patient"] += patient
    total_text = {key: str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) for key, value in totals.items()}
    values = {"claim": claim, "rows": out_rows, "totals": total_text, "line_count": len(out_rows)}
    checks = {
        "rows_tie": ties,
        "totals_tie": totals["plan"] + totals["patient"] == totals["allowed"],
    }
    return values, checks


def _solve_equation_sheet_extract(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    declared = _as_int(p.get("eqs", ""), "eqs")
    if not rows:
        _fail("FIX: record lines are missing.")
    equations: list[dict[str, Any]] = []
    legend: dict[str, str] = {}
    balanced = True
    for record in rows:
        latex = record.get("latex", "")
        if not latex:
            _fail("FIX: every equation needs a latex field.")
        if latex.count("{") != latex.count("}") or latex.count("(") != latex.count(")"):
            balanced = False
        names: list[str] = []
        for part in _csv(record.get("vars", "")):
            if ":" not in part:
                _fail("FIX: every variable needs a var:unit pair.")
            name, unit = part.split(":", 1)
            legend[name.strip()] = unit.strip()
            names.append(name.strip())
        equations.append({"id": record["_id"], "latex": latex, "vars": names})
    values = {"equations": equations, "legend": legend, "count": len(equations)}
    checks = {"count_ok": len(equations) == declared, "balanced": balanced}
    return values, checks


def _solve_exam_schedule_conflicts(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    marker = p.get("exam", "")
    if not marker:
        _fail("FIX: the brief is missing the exam value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    slots: list[tuple[str, Any, Any]] = []
    for record in rows:
        start = record.get("start", "")
        end = record.get("end", "")
        try:
            begin = date.fromisoformat(start[:10])
            first = _time_minutes(start[11:])
            last = _time_minutes(end[11:])
        except ValueError:
            _fail("FIX: every exam needs start and end as YYYY-MM-DDTHH:MM.")
        slots.append((record["_id"], (begin, first), (begin, last)))
    conflicts: list[list[str]] = []
    for i in range(len(slots)):
        for j in range(i + 1, len(slots)):
            left = slots[i][1][1], slots[i][2][1]
            right = slots[j][1][1], slots[j][2][1]
            if slots[i][1][0] == slots[j][1][0] and left[0] < right[1] and right[0] < left[1]:
                conflicts.append([slots[i][0], slots[j][0]])
    per_day: dict[str, int] = {}
    for slot in slots:
        key = slot[1][0].isoformat()
        per_day[key] = per_day.get(key, 0) + 1
    overloaded = sorted(day for day, count in per_day.items() if count >= 3)
    values = {"exam": marker, "conflicts": conflicts, "overloaded_days": overloaded, "exam_count": len(slots)}
    checks = {
        "intervals_ok": all(slot[2][1] > slot[1][1] for slot in slots),
        "none_overlap": not conflicts,
    }
    return values, checks


def _time_minutes(text: str) -> int:
    match = re.fullmatch(r"(\d{2}):(\d{2})", str(text).strip())
    if match is None:
        _fail("FIX: every time must read HH:MM.")
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        _fail("FIX: every time must read HH:MM.")
    return hour * 60 + minute


def _solve_fasta_header_normalize(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    declared = _as_int(p.get("fasta", ""), "fasta")
    if not rows:
        _fail("FIX: record lines are missing.")
    records: list[dict[str, Any]] = []
    total = 0
    for record in rows:
        bp = _as_int(record.get("bp", ""), "bp")
        organism = record.get("org", "")
        if not organism:
            _fail("FIX: every record needs an org field.")
        records.append(
            {"acc": record["_id"], "org": organism, "gene": record.get("gene", ""), "bp": bp}
        )
        total += bp
    accs = [record["acc"] for record in records]
    values = {"records": records, "record_count": len(records), "total_bp": total}
    checks = {"count_ok": len(records) == declared, "accs_unique": len(set(accs)) == len(accs)}
    return values, checks


def _solve_glossary_quiz_match(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    quiz = p.get("quiz", "")
    if not quiz:
        _fail("FIX: the brief is missing the quiz value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    terms = [record["_id"] for record in rows]
    if len(terms) > 26:
        _fail("FIX: a matching quiz holds at most 26 terms.")
    ordered = sorted(terms)
    letter_of = {term: chr(ord("A") + index) for index, term in enumerate(ordered)}
    items = [{"n": index + 1, "term": term} for index, term in enumerate(terms)]
    key = {str(index + 1): letter_of[term] for index, term in enumerate(terms)}
    values = {"quiz": quiz, "items": items, "key": key, "size": len(items)}
    checks = {"bijection": len(set(key.values())) == len(key), "letters_ok": len(terms) <= 26}
    return values, checks


def _solve_gpa_transcript_calc(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    prior_cr = _as_int(p.get("prior_cr", ""), "prior_cr")
    prior_qp = _as_dec(p.get("prior_qp", ""), "prior_qp")
    if not rows:
        _fail("FIX: record lines are missing.")
    credits = 0
    points = Decimal(0)
    for record in rows:
        cr = _as_int(record.get("cr", ""), "cr")
        grade = record.get("g", "")
        if grade not in GPA_POINTS:
            _fail("FIX: every grade must be one letter grade on the 4.0 scale.")
        credits += cr
        points += Decimal(cr) * GPA_POINTS[grade]
    if credits == 0:
        _fail("FIX: term credits must be positive.")
    term_gpa = points / Decimal(credits)
    cumulative = (prior_qp + points) / Decimal(prior_cr + credits) if (prior_cr + credits) > 0 else Decimal(0)
    values = {
        "course_count": len(rows),
        "term_credits": credits,
        "term_qp": _q(points, 2),
        "term_gpa": _q(term_gpa, 3),
        "cum_gpa": _q(cumulative, 3),
    }
    checks = {"credits_ok": credits > 0, "gpa_in_range": Decimal(0) <= term_gpa <= Decimal(4)}
    return values, checks


def _solve_journal_format_checklist(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    abslim = _as_int(p.get("abslim", ""), "abslim")
    bodylim = _as_int(p.get("bodylim", ""), "bodylim")
    figlim = _as_int(p.get("figlim", ""), "figlim")
    reflim = _as_int(p.get("reflim", ""), "reflim")
    abstract = _as_int(p.get("abs", ""), "abs")
    body = _as_int(p.get("body", ""), "body")
    figs = _as_int(p.get("figs", ""), "figs")
    refs = _as_int(p.get("refs", ""), "refs")
    ids = _as_int(p.get("ids", ""), "ids")
    calls = _csv(p.get("calls", ""))
    values = {
        "abstract_ok": abstract <= abslim,
        "body_ok": body <= bodylim,
        "figure_ok": figs <= figlim,
        "ref_ok": refs <= reflim,
        "callouts_ok": len(calls) == figs,
        "blind_ok": ids == 0,
    }
    values["ready"] = all(values.values())
    checks = {"callouts_match": len(calls) == figs, "anonymized": ids == 0}
    return values, checks


def _solve_lab_notebook_methods(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    notebook = p.get("notebook", "")
    if not notebook:
        _fail("FIX: the brief is missing the notebook value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    steps: list[dict[str, Any]] = []
    units_ok = True
    for record in rows:
        lot = record.get("lot", "")
        temp_raw = record.get("temp", "")
        temp = TEMP_RE.fullmatch(temp_raw.strip())
        if temp is None:
            units_ok = False
        if not lot:
            _fail("FIX: every step needs a lot field.")
        steps.append(
            {
                "id": record["_id"],
                "lot": lot,
                "temp_c": int(temp.group(1)) if temp else 0,
                "min": _as_int(record.get("min", ""), "min"),
                "rcf": _as_int(record.get("rcf", ""), "rcf"),
                "inst": record.get("inst", ""),
            }
        )
    values = {"notebook": notebook, "steps": steps, "step_count": len(steps)}
    checks = {"units_ok": units_ok, "lotted": all(step["lot"] for step in steps)}
    return values, checks


def _solve_lab_range_flag_table(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    unit = p.get("refunit", "")
    if not unit:
        _fail("FIX: the brief is missing the refunit value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    out_rows: list[dict[str, str]] = []
    counts = {"H": 0, "L": 0, "N": 0}
    interval_ok = True
    for record in rows:
        value = _as_dec(record.get("val", ""), "val")
        low = _as_dec(record.get("lo", ""), "lo")
        high = _as_dec(record.get("hi", ""), "hi")
        if low > high:
            interval_ok = False
        flag = "H" if value > high else ("L" if value < low else "N")
        counts[flag] += 1
        out_rows.append(
            {"marker": record["_id"], "val": str(value), "lo": str(low), "hi": str(high), "flag": flag}
        )
    values = {"unit": unit, "rows": out_rows, "counts": counts}
    checks = {"all_flagged": len(out_rows) == counts["H"] + counts["L"] + counts["N"], "interval_ok": interval_ok}
    return values, checks


def _solve_lab_report_data_table(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    theory = _as_dec(p.get("theory", ""), "theory")
    if not rows:
        _fail("FIX: record lines are missing.")
    if len(rows) < 2:
        _fail("FIX: at least two trials are required.")
    values_y = [_as_dec(record.get("y", ""), "y") for record in rows]
    count = len(values_y)
    mean = sum(values_y) / Decimal(count)
    variance = sum((item - mean) ** 2 for item in values_y) / Decimal(count - 1)
    sd = variance.sqrt()
    if theory == 0:
        _fail("FIX: theory must not be zero.")
    pct = abs(mean - theory) / theory * Decimal(100)
    values = {
        "n": count,
        "mean": _q(mean, 3),
        "sd": _q(sd, 3),
        "pct_error": _q(pct, 2),
    }
    checks = {"n_ok": count >= 2, "theory_nonzero": theory != 0}
    return values, checks


def _solve_lecture_slide_key_terms(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    lecture = p.get("lec", "")
    if not lecture:
        _fail("FIX: the brief is missing the lec value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    terms: list[dict[str, Any]] = []
    for record in rows:
        slide = _as_int(record["_id"], "slide")
        term = record.get("term", "")
        definition = record.get("def", "")
        if not term or not definition:
            _fail("FIX: every row needs a term and a def field.")
        terms.append({"slide": slide, "term": term, "def": definition})
    slides = [item["slide"] for item in terms]
    values = {"lecture": lecture, "terms": terms, "term_count": len(terms), "slides": slides}
    checks = {"slides_ascending": slides == sorted(slides), "defs_present": all(item["def"] for item in terms)}
    return values, checks


def _solve_med_schedule_ics(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    freq = p.get("freq", "")
    times = _csv(p.get("times", ""))
    days = _as_int(p.get("days", ""), "days")
    start_text = p.get("start", "")
    dose = p.get("dose", "")
    drug = p.get("drug", "")
    count_word = freq.split()[0] if freq else ""
    if count_word not in FREQ_COUNTS or not freq.endswith("daily"):
        _fail("FIX: freq must read once daily, twice daily or three times per day.")
    if dose == "" or not drug:
        _fail("FIX: the brief is missing the dose or drug value.")
    if days <= 0 or not times:
        _fail("FIX: days and times must be present.")
    for item in times:
        _time_minutes(item)
    if DATE_RE.fullmatch(start_text) is None:
        _fail("FIX: start must read YYYY-MM-DD.")
    start = date.fromisoformat(start_text)
    finish = start + timedelta(days=days - 1)
    values = {
        "drug": drug,
        "dose": dose,
        "freq": freq,
        "events": len(times) * days,
        "first": start_text + "T" + min(times),
        "last": finish.isoformat() + "T" + max(times),
    }
    checks = {
        "times_match": len(times) == FREQ_COUNTS[count_word],
        "times_sorted": times == sorted(times),
    }
    return values, checks


def _solve_microscopy_file_rename(e: str, d: str, p: dict[str, str], rows: list[dict[str, str]]):
    assay = p.get("assay", "")
    if not assay:
        _fail("FIX: the brief is missing the assay value.")
    if not rows:
        _fail("FIX: record lines are missing.")
    mapping: list[dict[str, str]] = []
    targets: list[str] = []
    ext_ok = True
    for record in rows:
        source = record["_id"]
        cond = record.get("cond", "")
        channel = record.get("ch", "")
        if not cond or not channel:
            _fail("FIX: every file needs cond and ch fields.")
        rep = _as_int(record.get("rep", ""), "rep")
        suffix = ""
        if "." in source:
            suffix = "." + source.rsplit(".", 1)[1]
        else:
            ext_ok = False
        target = assay.upper() + "_" + cond.upper() + "_" + channel + "_r" + str(rep).zfill(2) + suffix
        if suffix and not source.endswith(suffix):
            ext_ok = False
        targets.append(target)
        mapping.append({"from": source, "to": target})
    collisions = sorted({name for name in targets if targets.count(name) > 1})
    values = {"assay": assay, "map": mapping, "count": len(mapping), "collisions": collisions}
    checks = {"ext_ok": ext_ok, "bijection": not collisions}
    return values, checks


SOLVERS = {
    "assignment-rubric-gap-check": _solve_assignment_rubric_gap_check,
    "biostats-power-calc": _solve_biostats_power_calc,
    "buffer-recipe-scale": _solve_buffer_recipe_scale,
    "clinical-trial-criteria-json": _solve_clinical_trial_criteria_json,
    "cloze-anki-from-notes": _solve_cloze_anki_from_notes,
    "curriculum-prereq-dag": _solve_curriculum_prereq_dag,
    "dilution-molarity-calc": _solve_dilution_molarity_calc,
    "eob-cpt-reconcile": _solve_eob_cpt_reconcile,
    "equation-sheet-extract": _solve_equation_sheet_extract,
    "exam-schedule-conflicts": _solve_exam_schedule_conflicts,
    "fasta-header-normalize": _solve_fasta_header_normalize,
    "glossary-quiz-match": _solve_glossary_quiz_match,
    "gpa-transcript-calc": _solve_gpa_transcript_calc,
    "journal-format-checklist": _solve_journal_format_checklist,
    "lab-notebook-methods": _solve_lab_notebook_methods,
    "lab-range-flag-table": _solve_lab_range_flag_table,
    "lab-report-data-table": _solve_lab_report_data_table,
    "lecture-slide-key-terms": _solve_lecture_slide_key_terms,
    "med-schedule-ics": _solve_med_schedule_ics,
    "microscopy-file-rename": _solve_microscopy_file_rename,
}


def _solve_task(task_id: str, brief: Brief) -> dict[str, Any]:
    values, checks = SOLVERS[task_id](brief.entity, brief.as_of, brief.params, brief.records)
    return {
        "task_id": task_id,
        "entity": brief.entity,
        "as_of_date": brief.as_of,
        "values": values,
        "checks": checks,
    }
# --- CORE END ---
# --- BODY END ---

RESULT_KEYS = frozenset({"task_id", "entity", "as_of_date", "values", "checks"})

FIX_EMPTY = "FIX: output is empty; one JSON object is required."
FIX_JSON = "FIX: output is not valid JSON; send one JSON object."
FIX_SHAPE = "FIX: output needs exactly the task_id, entity, as_of_date, values and checks keys."
FIX_TASK = "FIX: task_id must be one exact id from the cue table."
FIX_INPUT = "FIX: the case brief did not parse; copy its data lines verbatim."
FIX_TASK_KEYS = "FIX: copied lines match another task's keys, set task_id to that task."
FIX_ENTITY = "FIX: entity must equal the brief's entity value exactly."
FIX_DATE = "FIX: as_of_date must equal the brief's date exactly."
FIX_VALUES = "FIX: values must match every brief field, count and domain tie-out exactly."
FIX_CHECKS = "FIX: checks must report the brief's domain tie-outs exactly."
FIX_EXPECTED = "FIX: the rendered result does not match this case."


def _loads_object(text: Any) -> dict[str, Any] | None:
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _input_task_id(text: Any) -> str | None:
    """The one task whose private key set the brief carries."""
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        brief = _parse_brief(text.splitlines())
    except SkillError:
        return None
    keys = _card_keys(brief)
    matches = [task for task in TASK_IDS if SIGNATURES[task] <= keys]
    return matches[0] if len(matches) == 1 else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    data = _loads_object(output)
    if data is None:
        return [FIX_EMPTY if not isinstance(output, str) or not output.strip() else FIX_JSON]
    if set(data) != RESULT_KEYS:
        return [FIX_SHAPE]
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return [FIX_TASK]
    if not isinstance(case_input, str) or not case_input.strip():
        return [FIX_INPUT]
    try:
        brief = _parse_brief(case_input.splitlines())
    except SkillError:
        return [FIX_INPUT]
    expected_task = _input_task_id(case_input)
    if expected_task is None or task_id != expected_task:
        return [FIX_TASK_KEYS]
    try:
        result = _solve_task(task_id, brief)
    except SkillError:
        return [FIX_INPUT]
    issues: list[str] = []
    if data.get("entity") != brief.entity or brief.entity not in case_input:
        issues.append(FIX_ENTITY)
    if data.get("as_of_date") != brief.as_of or brief.as_of not in case_input:
        issues.append(FIX_DATE)
    if data.get("values") != result["values"]:
        issues.append(FIX_VALUES)
    if data.get("checks") != result["checks"]:
        issues.append(FIX_CHECKS)
    return issues


def _same(actual: Any, expected: Any, fix: str, issues: list[str]) -> None:
    if actual != expected:
        issues.append(fix)


def _grade_assignment_rubric_gap_check(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("words", "cites", "pages", "missing_sections", "missing_figures", "gaps"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_biostats_power_calc(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("n_per_arm", "drop_pct", "recruit_per_arm", "total_recruit"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_buffer_recipe_scale(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("base_ml", "target_ml", "factor", "rows", "salt", "molarity"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_clinical_trial_criteria_json(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("age_min", "age_max", "sex", "inclusion", "exclusion", "clause_count"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_cloze_anki_from_notes(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("deck", "cards", "card_count"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_curriculum_prereq_dag(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("terms", "total_credits", "violations"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_dilution_molarity_calc(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("stock_m", "target_m", "final_ml", "stock_ml", "solvent_ml", "c1v1", "c2v2"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_eob_cpt_reconcile(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("claim", "rows", "totals", "line_count"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_equation_sheet_extract(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("equations", "legend", "count"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_exam_schedule_conflicts(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("exam", "conflicts", "overloaded_days", "exam_count"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_fasta_header_normalize(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("records", "record_count", "total_bp"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_glossary_quiz_match(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("quiz", "items", "key", "size"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_gpa_transcript_calc(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("course_count", "term_credits", "term_qp", "term_gpa", "cum_gpa"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_journal_format_checklist(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("abstract_ok", "body_ok", "figure_ok", "ref_ok", "callouts_ok", "blind_ok", "ready"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_lab_notebook_methods(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("notebook", "steps", "step_count"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_lab_range_flag_table(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("unit", "rows", "counts"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_lab_report_data_table(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("n", "mean", "sd", "pct_error"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_lecture_slide_key_terms(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("lecture", "terms", "term_count", "slides"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_med_schedule_ics(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("drug", "dose", "freq", "events", "first", "last"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


def _grade_microscopy_file_rename(data: dict[str, Any], expected: dict[str, Any], out: list[str]) -> None:
    values, want = data.get("values") or {}, expected.get("values") or {}
    for key in ("assay", "map", "count", "collisions"):
        _same(values.get(key), want.get(key), FIX_VALUES, out)
    _same(data.get("checks"), expected.get("checks"), FIX_CHECKS, out)


GRADERS = {
    "assignment-rubric-gap-check": _grade_assignment_rubric_gap_check,
    "biostats-power-calc": _grade_biostats_power_calc,
    "buffer-recipe-scale": _grade_buffer_recipe_scale,
    "clinical-trial-criteria-json": _grade_clinical_trial_criteria_json,
    "cloze-anki-from-notes": _grade_cloze_anki_from_notes,
    "curriculum-prereq-dag": _grade_curriculum_prereq_dag,
    "dilution-molarity-calc": _grade_dilution_molarity_calc,
    "eob-cpt-reconcile": _grade_eob_cpt_reconcile,
    "equation-sheet-extract": _grade_equation_sheet_extract,
    "exam-schedule-conflicts": _grade_exam_schedule_conflicts,
    "fasta-header-normalize": _grade_fasta_header_normalize,
    "glossary-quiz-match": _grade_glossary_quiz_match,
    "gpa-transcript-calc": _grade_gpa_transcript_calc,
    "journal-format-checklist": _grade_journal_format_checklist,
    "lab-notebook-methods": _grade_lab_notebook_methods,
    "lab-range-flag-table": _grade_lab_range_flag_table,
    "lab-report-data-table": _grade_lab_report_data_table,
    "lecture-slide-key-terms": _grade_lecture_slide_key_terms,
    "med-schedule-ics": _grade_med_schedule_ics,
    "microscopy-file-rename": _grade_microscopy_file_rename,
}


def check_grade(case: Any, output: str) -> list[str]:
    if not isinstance(case, dict):
        return [FIX_SHAPE]
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except (ValueError, TypeError):
            return [FIX_EXPECTED]
    if not isinstance(expected, dict):
        return [FIX_EXPECTED]
    data = _loads_object(output)
    if data is None:
        return [FIX_JSON]
    task_id = data.get("task_id")
    if task_id not in GRADERS or task_id != expected.get("task_id"):
        return [FIX_EXPECTED]
    issues = []
    GRADERS[task_id](data, expected, issues)
    return issues or []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.phase or args.mode
    if phase is None:
        print("FIX: phase must be runtime or grade.")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print(FIX_SHAPE)
        return 1
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except OSError:
        print(FIX_EMPTY)
        return 1
    if phase == "runtime":
        issues = check_runtime(case.get("input", "") if isinstance(case, dict) else "", output)
    else:
        issues = check_grade(case, output)
    for issue in issues:
        print(issue)
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
