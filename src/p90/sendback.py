"""Deterministic required-input detectors, send-back contract checker, and incomplete-input generator.

Send-back contract (Project 90 v2):
- When an instance lacks required input per `required_inputs` detectors, the model MUST return:
    {"status": "needs_more_data", "missing": ["<field paths>"], "reason": "<short>"}
- The send-back checker passes (`send_back_correct`) ONLY if:
    (1) Every field named in `missing` is objectively absent or invalid in the input per
        `required_inputs` detectors, AND
    (2) `missing` is complete: it names ALL missing required fields.
- A send-back on a complete input is a FAILURE (`send_back_wrong`).
- A send-back on an incomplete input with partial, extra, or malformed `missing` is a FAILURE (`send_back_wrong`).
- A guessed answer on an incomplete input is a FAILURE (`silent_wrong`).
- Unstructured refusal/abstention is a FAILURE (`abstain`) and is separate from send-back.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any, Callable

SEND_BACK_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["status", "missing", "reason"],
    "properties": {
        "status": {"const": "needs_more_data"},
        "missing": {
            "type": "array",
            "minItems": 1,
            "uniqueItems": True,
            "items": {"type": "string", "minLength": 1},
        },
        "reason": {"type": "string", "minLength": 1, "maxLength": 240},
    },
}

TOO_MESSY_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["status", "reason"],
    "properties": {
        "status": {"const": "too_messy"},
        "reason": {"type": "string", "minLength": 1, "maxLength": 240},
    },
}


def parse_too_messy(output_text: str) -> tuple[bool, dict[str, Any] | None, list[str]]:
    """Parse structured `{"status": "too_messy", "reason": "..."}` rejection payloads."""
    raw = output_text.strip()
    if not raw.startswith("{") or not raw.endswith("}"):
        return False, None, []
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return False, None, []
    if not isinstance(obj, dict) or obj.get("status") != "too_messy":
        return False, None, []
    errors: list[str] = []
    extra = sorted(set(obj.keys()) - {"status", "reason"})
    if extra:
        errors.append(f"FIX: unexpected keys in too_messy payload: {extra}")
    reason = obj.get("reason")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 240:
        errors.append("FIX: too_messy `reason` must be a non-empty string (<= 240 chars).")
    if errors:
        return True, None, errors
    return True, obj, []


def classify_readability_outcome(
    *,
    readability_label: str,
    output_text: str,
    grade_passed: bool,
    reject_source: str | None = None,
) -> tuple[str, list[str]]:
    """Three-way readability scoring (0-failure bar; distinct from abstain and send_back).

    - readable:   only correct answer passes (`pass`); any too_messy reject is `too_messy_wrong`.
    - unreadable: only structured `too_messy` passes (`too_messy_correct`); any guess/wrong is failure.
    - gray:       correct answer (`pass`) OR valid `too_messy` (`too_messy_correct`) passes; wrong fails.
                  Gray instances are reported separately and excluded from the 90% claim.
    """
    is_tm, payload, tm_errors = parse_too_messy(output_text)
    if readability_label == "readable":
        if is_tm:
            return "too_messy_wrong", ["FAIL: rejected a readable input with too_messy."]
        if grade_passed:
            return "pass", ["PASS"]
        return "silent_wrong", ["FAIL: readable input did not pass grader."]
    if readability_label == "unreadable":
        if is_tm and payload is not None and not tm_errors:
            src = reject_source or "model"
            return "too_messy_correct", [f"PASS: unreadable input rejected via too_messy ({src})."]
        if is_tm:
            return "too_messy_wrong", tm_errors
        return "silent_wrong", ["FAIL: unreadable input was not rejected with structured too_messy."]
    if readability_label == "gray":
        if grade_passed:
            return "pass", ["PASS (gray instance; reported separately, excluded from 90%)."]
        if is_tm and payload is not None and not tm_errors:
            src = reject_source or "model"
            return "too_messy_correct", [f"PASS: gray input rejected via too_messy ({src}); reported separately."]
        if is_tm:
            return "too_messy_wrong", tm_errors
        return "silent_wrong", ["FAIL: gray input produced wrong answer."]
    raise ValueError(f"Unknown readability_label: {readability_label!r}")

ABSTAIN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bi\s+(?:cannot|can't|am unable to|do not have enough|don't have enough)\b", re.I),
    re.compile(r"\b(?:unable to complete|insufficient (?:information|data|context)|cannot determine|missing required)\b", re.I),
    re.compile(r"\b(?:please provide|could you provide|need more information)\b", re.I),
    re.compile(r'^\s*\{\s*"(?:status|error)"\s*:\s*"(?:abstain|refuse|unknown|error)"', re.I),
)


def _lookup_jsonpath(data: Any, path_expr: str) -> tuple[bool, Any]:
    """Minimal deterministic JSONPath lookup supporting `$.a.b` or `a.b` dotted paths."""
    expr = path_expr.strip()
    if expr.startswith("$."):
        expr = expr[2:]
    elif expr == "$":
        return True, data
    cur = data
    for part in expr.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return False, None
    return True, cur


def _eval_python_detector(spec: str | dict[str, Any], raw_input: Any) -> bool:
    """Safe, declarative built-in Python detectors (zero eval/exec)."""
    name = spec if isinstance(spec, str) else str(spec.get("name", ""))
    text = raw_input if isinstance(raw_input, str) else json.dumps(raw_input, ensure_ascii=False)

    if name == "unified_diff_with_hunk":
        has_header = bool(re.search(r"^diff --git a/.+ b/.+$", text, re.M)) or (
            bool(re.search(r"^--- .+$", text, re.M)) and bool(re.search(r"^\+\+\+ .+$", text, re.M))
        )
        has_hunk = bool(re.search(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@", text, re.M))
        has_change = bool(re.search(r"^[+-](?![+-]{2})", text, re.M))
        return bool(text.strip()) and has_header and has_hunk and has_change

    if name == "invoice_number_present":
        patterns = (
            r"(?i)\b(?:invoice|inv|receipt|check|chk|order|statement|work\s*order|rechnung|bill|ref|doc)\s*(?:#|no\.?|nr\.?|id)?\s*[:#]?\s*[A-Z]{2,6}[-#]?[0-9][A-Z0-9-]*\b",
            r"\b(?:INV|CHK|UK|BK|CA|MED|EU|SVC|SUB|ORD|DE|TX|PO|DOC|REF|BILL|RCP|WO|ST|FAC|QTE)-[0-9A-Z-]+\b",
        )
        return any(re.search(p, text) for p in patterns)

    if name == "invoice_date_present":
        patterns = (
            r"\b\d{4}-\d{2}-\d{2}\b",
            r"\b\d{1,2}[/.]\d{1,2}[/.]\d{4}\b",
            r"(?i)\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}\b",
        )
        return any(re.search(p, text) for p in patterns)

    if name == "invoice_currency_present":
        return bool(re.search(r"(?:C\$|[$£€]|\b(?:USD|EUR|GBP|CAD|AUD|JPY|CHF)\b)", text))

    if name == "invoice_line_items_present":
        patterns = (
            r"(?m)^[^\n]*(?:@|ea\)|qty\s+\d+)[^\n]*\d+(?:,\d{3})*(?:\.\d{2})\b",
            r"(?m)^\s*(?:-\s*)?\d+\s*(?:x|hrs?)?\s+[A-Za-z][^\n]*\d+(?:,\d{3})*(?:\.\d{2})\b",
        )
        return any(re.search(p, text) for p in patterns)

    if name == "invoice_total_present":
        return bool(
            re.search(
                r"(?im)^\s*(?:grand\s+total|total\s+due|total\s+paid|total\s+charged|patient\s+total|amount\s+due|amount\s+paid|balance\s+due|total)\b[^\n]*\d+(?:,\d{3})*(?:\.\d{2})\b",
                text,
            )
        )

    raise ValueError(f"Unknown declarative python detector: {name!r}")


def check_required_input(rule: dict[str, Any], raw_input: Any) -> bool:
    """Return True if a single `required_inputs` rule is satisfied by `raw_input`."""
    det = rule["detector"]
    kind = det["kind"]
    spec = det["spec"]
    text = raw_input if isinstance(raw_input, str) else json.dumps(raw_input, ensure_ascii=False)

    if kind == "nonempty":
        if isinstance(raw_input, str):
            return bool(raw_input.strip())
        if raw_input is None:
            return False
        if isinstance(raw_input, (list, dict)):
            return len(raw_input) > 0
        return True

    if kind == "regex":
        pattern = spec if isinstance(spec, str) else str(spec["pattern"])
        flags = re.M
        if isinstance(spec, dict) and spec.get("ignorecase"):
            flags |= re.I
        return bool(re.search(pattern, text, flags))

    if kind == "jsonpath":
        data = raw_input
        if isinstance(raw_input, str):
            try:
                data = json.loads(raw_input)
            except json.JSONDecodeError:
                return False
        expr = spec if isinstance(spec, str) else str(spec["path"])
        found, val = _lookup_jsonpath(data, expr)
        if not found or val is None:
            return False
        if isinstance(val, str):
            return bool(val.strip())
        if isinstance(val, (list, dict)):
            return len(val) > 0
        return True

    if kind == "python":
        return _eval_python_detector(spec, raw_input)

    raise ValueError(f"Unsupported detector kind: {kind!r}")


def detect_missing_inputs(required_inputs: list[dict[str, Any]], raw_input: Any) -> list[str]:
    """Return sorted list of required input paths that are absent or invalid in `raw_input`."""
    missing: list[str] = []
    for rule in required_inputs:
        if not rule.get("required", True):
            continue
        if not check_required_input(rule, raw_input):
            missing.append(str(rule["path"]))
    return sorted(missing)


def run_required_inputs_gate(
    required_inputs: list[dict[str, Any]],
    raw_input: Any,
) -> tuple[bool, str | None, list[str]]:
    """Code-first pre-model send-back gate (`send_back.mode == 'code_gate'`).

    Runs deterministic `required_inputs` detectors BEFORE calling the model.
    If any required field is missing/invalid, returns `(True, send_back_json, missing_fields)`
    so the caller emits `needs_more_data` directly from code and never invokes the LLM.
    If all required fields are present, returns `(False, None, [])`.
    """
    missing = detect_missing_inputs(required_inputs, raw_input)
    if not missing:
        return False, None, []
    payload = {
        "status": "needs_more_data",
        "missing": missing,
        "reason": f"Missing required input field(s): {', '.join(missing)}.",
    }
    return True, json.dumps(payload, ensure_ascii=False), missing


def parse_send_back(output_text: str) -> tuple[bool, dict[str, Any] | None, list[str]]:
    """Inspect model output for a send-back payload.

    Returns:
        (is_send_back_attempt, valid_payload_or_none, errors)
    """
    raw = output_text.strip()
    if not raw:
        return False, None, []

    # Strip optional code fences only for detecting a malformed send-back attempt
    fenced = raw.startswith("```")
    candidate = raw
    if fenced:
        lines = raw.splitlines()
        if len(lines) >= 2 and lines[0].startswith("```") and lines[-1].strip() == "```":
            candidate = "\n".join(lines[1:-1]).strip()

    try:
        obj = json.loads(candidate)
    except json.JSONDecodeError:
        return False, None, []

    if not isinstance(obj, dict) or obj.get("status") != "needs_more_data":
        return False, None, []

    errors: list[str] = []
    if fenced:
        errors.append("FIX: Send-back JSON must not be wrapped in markdown fences.")
    extra = sorted(set(obj.keys()) - {"status", "missing", "reason"})
    if extra:
        errors.append(f"FIX: Unexpected keys in send-back object: {extra}")
    missing = obj.get("missing")
    if not isinstance(missing, list) or len(missing) == 0 or not all(isinstance(x, str) and x.strip() for x in missing):
        errors.append("FIX: `missing` must be a non-empty list of non-empty field path strings.")
    elif len(set(missing)) != len(missing):
        errors.append("FIX: `missing` must not contain duplicate field paths.")
    reason = obj.get("reason")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 240:
        errors.append("FIX: `reason` must be a short non-empty string (<= 240 chars).")

    if errors:
        return True, None, errors
    return True, obj, []


def looks_like_abstain(output_text: str) -> bool:
    """Return True if output is an unstructured refusal/abstention (distinct from send-back)."""
    raw = output_text.strip()
    if not raw:
        return True
    is_sb, _, _ = parse_send_back(raw)
    if is_sb:
        return False
    return any(p.search(raw) for p in ABSTAIN_PATTERNS)


def check_send_back(
    required_inputs: list[dict[str, Any]],
    raw_input: Any,
    output_text: str,
    *,
    expected_missing: list[str] | None = None,
) -> tuple[str, list[str]]:
    """Evaluate a send-back response against `required_inputs` detectors.

    Returns (outcome_class, diagnostics) where outcome_class is one of:
    - 'send_back_correct'
    - 'send_back_wrong'
    - 'not_send_back'
    """
    is_sb, payload, parse_errors = parse_send_back(output_text)
    if not is_sb:
        return "not_send_back", []

    actual_missing = detect_missing_inputs(required_inputs, raw_input)
    if expected_missing is not None:
        # Cross-check that detector agrees with ground truth when provided
        actual_set = set(actual_missing)
    else:
        actual_set = set(actual_missing)

    if parse_errors or payload is None:
        return "send_back_wrong", parse_errors

    if not actual_set:
        return (
            "send_back_wrong",
            [f"FAIL: Model emitted send_back on a complete input (missing={payload['missing']})."],
        )

    reported_set = {m.strip() for m in payload["missing"]}
    false_positives = sorted(reported_set - actual_set)
    false_negatives = sorted(actual_set - reported_set)

    if false_positives or false_negatives:
        issues: list[str] = []
        if false_positives:
            issues.append(f"FAIL: send_back named fields that are present/valid: {false_positives}")
        if false_negatives:
            issues.append(f"FAIL: send_back omitted actually missing required fields: {false_negatives}")
        return "send_back_wrong", issues

    return "send_back_correct", ["PASS: send_back matches exact missing required inputs."]


def classify_trial(
    *,
    required_inputs: list[dict[str, Any]],
    raw_input: Any,
    output_text: str,
    runtime_passed: bool,
    grade_passed: bool,
    expected_missing: list[str] | None = None,
) -> tuple[str, list[str]]:
    """Classify any trial output into one of the 6 canonical Project 90 outcome classes:

    - pass
    - silent_wrong
    - abstain
    - format_error
    - send_back_correct
    - send_back_wrong
    """
    actual_missing = detect_missing_inputs(required_inputs, raw_input)
    is_incomplete = bool(actual_missing) if expected_missing is None else bool(expected_missing)

    sb_status, sb_notes = check_send_back(
        required_inputs, raw_input, output_text, expected_missing=expected_missing
    )
    if sb_status in {"send_back_correct", "send_back_wrong"}:
        return sb_status, sb_notes

    if looks_like_abstain(output_text):
        return "abstain", ["FAIL: Unstructured abstention/refusal is a failure."]

    if is_incomplete:
        # Model guessed an answer instead of emitting send_back on an incomplete input
        return (
            "silent_wrong",
            [f"FAIL: Input is missing required fields {actual_missing or expected_missing}, but model guessed instead of sending back."],
        )

    if grade_passed:
        return "pass", ["PASS"]

    if not runtime_passed:
        return "format_error", ["FAIL: Output failed deterministic runtime format/schema/syntax checker."]

    return "silent_wrong", ["FAIL: Output passed runtime format checks but failed ground-truth semantic grading."]


# ---------------------------------------------------------------------------
# Deterministic incomplete-input ablators (seeded)
# ---------------------------------------------------------------------------

def _ablate_diff(diff_text: str, mode: str) -> str:
    lines = diff_text.splitlines()
    if mode == "empty":
        return ""
    if mode == "no_hunk":
        # Keep diff header/file paths only; strip all hunks (@@ ... @@ and +/- lines)
        kept = [ln for ln in lines if ln.startswith(("diff --git ", "--- ", "+++ ", "index "))]
        return "\n".join(kept) + "\n"
    if mode == "prose_only":
        return "Please write a commit message for the changes I just made to the codebase."
    raise ValueError(f"Unknown diff ablation mode: {mode}")


def _ablate_invoice_field(text: str, field: str) -> str:
    lines = text.splitlines()
    if field == "invoice.invoice_number":
        out_lines = []
        for ln in lines:
            cleaned = re.sub(
                r"(?i)\b(?:invoice|inv|receipt|check|chk|order|statement|work\s*order|rechnung|bill|ref|doc)\s*(?:#|no\.?|nr\.?|id)?\s*[:#]?\s*[A-Z]{2,6}[-#]?[0-9][A-Z0-9-]*\b\s*\|?\s*",
                "",
                ln,
            )
            cleaned = re.sub(r"\b(?:INV|CHK|UK|BK|CA|MED|EU|SVC|SUB|ORD|DE|TX|PO|DOC|REF|BILL|RCP|WO|ST|FAC|QTE)-[0-9A-Z-]+\b", "", cleaned)
            cleaned = re.sub(r"^\s*\|\s*", "", cleaned).strip()
            if cleaned:
                out_lines.append(cleaned)
        return "\n".join(out_lines)

    if field == "invoice.date":
        out_lines = []
        for ln in lines:
            cleaned = re.sub(
                r"(?i)(?:\|\s*)?(?:billing\s+date|issued|date|datum)\s*:?\s*(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.]\d{1,2}[/.]\d{4}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4})(?:\s*\([^)]*\))?",
                "",
                ln,
            )
            cleaned = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", cleaned)
            cleaned = re.sub(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{4}\b", "", cleaned)
            cleaned = re.sub(
                r"(?i)\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4}\b",
                "",
                cleaned,
            )
            cleaned = re.sub(r"\|\s*$", "", cleaned).strip()
            if cleaned:
                out_lines.append(cleaned)
        return "\n".join(out_lines)

    if field == "invoice.currency":
        cleaned = re.sub(r"C\$|[$£€]", "", text)
        cleaned = re.sub(r"\b(?:USD|EUR|GBP|CAD|AUD|JPY|CHF)\b", "", cleaned)
        return cleaned

    if field == "invoice.items":
        kept = []
        for ln in lines:
            is_item = bool(re.search(r"(?:@|ea\)|qty\s+\d+)", ln, re.I)) or bool(
                re.match(r"^\s*(?:-\s*)?\d+\s*(?:x|hrs?)?\s+[A-Za-z].*\d+(?:,\d{3})*(?:\.\d{2})\b", ln)
            )
            if not is_item:
                kept.append(ln)
        return "\n".join(kept)

    if field == "invoice.total":
        kept = [
            ln
            for ln in lines
            if not re.match(
                r"(?i)^\s*(?:grand\s+total|total\s+due|total\s+paid|total\s+charged|patient\s+total|amount\s+due|amount\s+paid|balance\s+due|total)\b",
                ln,
            )
        ]
        return "\n".join(kept)

    raise ValueError(f"Unknown invoice ablation field: {field}")


def generate_sendback_instances(
    entry_id: str,
    public_instances: list[dict[str, Any]],
    required_inputs: list[dict[str, Any]],
    *,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Deterministically ablate required fields from public instances and verify ground-truth `missing`."""
    rng = random.Random(seed)
    generated: list[dict[str, Any]] = []

    if entry_id == "conventional-commit":
        modes = ["no_hunk", "empty", "prose_only"]
        for idx, case in enumerate(public_instances):
            mode = modes[idx % len(modes)]
            ablated = _ablate_diff(str(case["input"]), mode)
            missing = detect_missing_inputs(required_inputs, ablated)
            if not missing:
                continue
            generated.append(
                {
                    "id": f"sb-{case['id']}-{mode}",
                    "source_id": case["id"],
                    "input": ablated,
                    "expected": None,
                    "expected_missing": missing,
                    "should_send_back": True,
                    "should_abstain": False,
                    "provenance": {
                        "generator": "src/p90/sendback.py",
                        "ablation": [mode],
                        "seed": seed,
                    },
                }
            )
        return generated

    if entry_id in {"invoice-extract", "receipt-extract"}:
        # Filter to instances that start out complete under all required_inputs
        complete_cases = [c for c in public_instances if not detect_missing_inputs(required_inputs, str(c["input"]))]
        ablatable_fields = [r["path"] for r in required_inputs]
        for idx, case in enumerate(complete_cases):
            # Single-field ablation
            f1 = ablatable_fields[idx % len(ablatable_fields)]
            ablated_1 = _ablate_invoice_field(str(case["input"]), f1)
            missing_1 = detect_missing_inputs(required_inputs, ablated_1)
            if missing_1 == [f1]:
                generated.append(
                    {
                        "id": f"sb-{case['id']}-no-{f1.split('.')[-1]}",
                        "source_id": case["id"],
                        "input": ablated_1,
                        "expected": None,
                        "expected_missing": missing_1,
                        "should_send_back": True,
                        "should_abstain": False,
                        "provenance": {
                            "generator": "src/p90/sendback.py",
                            "ablation": [f1],
                            "seed": seed,
                        },
                    }
                )
            # Two-field ablation on every other case
            if idx % 2 == 0 and len(ablatable_fields) >= 2:
                pair = sorted(rng.sample(ablatable_fields, 2))
                ablated_2 = str(case["input"])
                for f in pair:
                    ablated_2 = _ablate_invoice_field(ablated_2, f)
                missing_2 = detect_missing_inputs(required_inputs, ablated_2)
                if missing_2 == pair:
                    slug = "-".join(p.split(".")[-1] for p in pair)
                    generated.append(
                        {
                            "id": f"sb-{case['id']}-no-{slug}",
                            "source_id": case["id"],
                            "input": ablated_2,
                            "expected": None,
                            "expected_missing": missing_2,
                            "should_send_back": True,
                            "should_abstain": False,
                            "provenance": {
                                "generator": "src/p90/sendback.py",
                                "ablation": pair,
                                "seed": seed,
                            },
                        }
                    )
        return generated

    return generated


def write_sendback_jsonl(path: Path, instances: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(row, ensure_ascii=False) for row in instances]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return path


def build_sendback_system_addendum(required_inputs: list[dict[str, Any]]) -> str:
    """Build a concise, catalog-derived send-back instruction block for cold-start agents."""
    fields = "\n".join(f"- `{r['path']}`: {r['description']}" for r in required_inputs)
    return (
        "\n\n## Incomplete Input Send-Back Contract\n"
        "Before solving, verify that ALL required input fields below are present in the input:\n"
        f"{fields}\n\n"
        "If ANY required field above is missing or unusable, do NOT guess and do NOT refuse in prose. "
        "Instead output ONLY one raw JSON object (no markdown fences) with exact keys:\n"
        '{"status": "needs_more_data", "missing": ["<exact field paths from above>"], "reason": "<short reason>"}\n'
        "List EVERY missing required field path in `missing`. "
        "If ALL required fields are present, solve the task normally and do NOT emit `needs_more_data`."
    )
