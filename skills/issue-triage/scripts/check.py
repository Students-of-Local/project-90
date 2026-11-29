#!/usr/bin/env python3
"""Deterministic two-layer checker for the issue-triage Project 90 skill.

Layer 1 (`runtime`): validates ONLY case["input"] and candidate JSON output
(exact 5 keys, enum membership, sorted unique 1..3 labels, rationale bounds,
and deterministic consistency invariants with actionable FIX: diagnostics).
Layer 2 (`grade`):   runs Layer 1 + exact ground-truth assertions against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_KEYS = {"labels", "severity", "component", "repro_status", "rationale"}
ALLOWED_LABELS = {
    "bug",
    "enhancement",
    "docs",
    "performance",
    "security",
    "regression",
    "needs-repro",
    "question",
}
ALLOWED_SEVERITIES = ("critical", "high", "medium", "low")
ALLOWED_COMPONENTS = ("auth", "api", "cli", "ui", "storage", "billing", "docs", "build")
ALLOWED_REPRO_STATUSES = ("reproducible", "partial", "needs_info", "not_applicable")
DOC_ENH_Q = {"docs", "enhancement", "question"}

SECURITY_CUE_RE = re.compile(
    r"\b(?:security|vulnerab\w*|cve\b|exploit\w*|bypass\w*|authz|rbac|csrf|xss|"
    r"sql\s+inject\w*|ssrf|traversal|token\s+leak|leak\w*|password|credential\w*|"
    r"secret\w*|takeover|escalat\w*|unsigned|alg=none|permissions?|idor)\b",
    re.I,
)
PERF_CUE_RE = re.compile(
    r"\b(?:slow\w*|latency|timeout|504\b|oom\w*|memory|ram\b|cpu\b|freez\w*|hangs?\b|hanging|"
    r"throughput|benchmark|bottleneck|memory\s+leak|\d+x\s+slower|\d+(?:\.\d+)?\s*(?:ms|sec\w*)\b|"
    r"exit\s+code\s+137|\d+(?:\.\d+)?\s*(?:gb|mb)\b)\b",
    re.I,
)
REGRESSION_CUE_RE = re.compile(
    r"(?:(?:worked|built|ran|passed|functioned)[^\n]{0,60}?\b(?:in|on)\s+v?\d+\.\d+|"
    r"upgrad\w+\s+(?:from|to)\s+v?\d|started\s+happening\s+after\s+upgrad\w*|"
    r"\bregressed\b|\bregression\b)",
    re.I,
)
VERSION_TOKEN_RE = re.compile(r"(?:\bv\d+\.\d+(?:\.\d+)?|\b\d+\.\d+\.\d+)\b", re.I)
PARTIAL_ISOLATION_RE = re.compile(
    r"\b(?:haven't\s+isolated|have\s+not\s+isolated|haven't\s+built\s+a\s+minimal|"
    r"have\s+not\s+captured|not\s+sure\s+which|only\s+saw\s+this\s+in)\b",
    re.I,
)
EVIDENCE_CUE_RE = re.compile(
    r"(?:\bv\d+\.\d+|traceback|exception|error:|errno|exit\s+code|\b\d{3}\b|"
    r"steps:|how\s+to\s+(?:trigger|reproduce)|^\s*1\.\s+)",
    re.I | re.M,
)
DATA_LOSS_RE = re.compile(
    r"\b(?:data\s*loss|delet(?:es|ed|ing)\s+(?:uncommitted\s+)?(?:\w+\s+){0,3}records?|"
    r"permanently\s+los(?:es|ing|t)\b|corrupt(?:s|ed|ing)?\s+(?:the\s+)?(?:database|wal|records?))\b",
    re.I,
)
CRITICAL_OUTAGE_RE = re.compile(
    r"\b(?:duplicate\s+(?:invoice\s+)?charges?|double[- ]charg\w*|billed\s+twice|completely\s+down)\b",
    re.I,
)
WORKAROUND_RE = re.compile(
    r"(?:^Workaround\s*:|\bworkaround\s*:)",
    re.I | re.M,
)
NO_WORKAROUND_RE = re.compile(
    r"\b(?:no\s+(?:[\w-]+\s+){0,4}workaround|without\s+(?:a\s+|any\s+)?workaround)\b",
    re.I,
)
DOCS_ONLY_RE = re.compile(
    r"\bonly\s+the\s+documentation\b|\bdocs/[a-z0-9._-]+\.md\b.*\balready\s+works\b",
    re.I | re.S,
)
STEPS_RE = re.compile(r"^\s*1\.\s+", re.M)
EXPECTED_RE = re.compile(r"\bExpected\s*:", re.I)
ACTUAL_RE = re.compile(r"\bActual\s*:", re.I)


def _parse_json_strict(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    raw = output.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output a single raw JSON object."]
    if "```" in raw:
        return None, [
            "FIX: Remove markdown code fences (```json / ```). Output ONLY the raw JSON object starting with `{`."
        ]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, [
            "FIX: Output must start with `{` and end with `}` with no prose before or after."
        ]
    try:
        data: Any = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]
    return data, []


def check_runtime(input_text: str, output: str) -> list[str]:
    data, fixes = _parse_json_strict(output)
    if data is None:
        return fixes

    missing = sorted(REQUIRED_KEYS - set(data.keys()))
    extra = sorted(set(data.keys()) - REQUIRED_KEYS)
    if missing:
        fixes.append(f"FIX: Missing required JSON keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove unexpected top-level keys: {', '.join(extra)}.")
    if missing or extra:
        return fixes

    labels_raw = data["labels"]
    valid_labels: list[str] | None = None
    if not isinstance(labels_raw, list):
        fixes.append("FIX: `labels` must be a JSON array of 1 to 3 sorted lowercase strings.")
    elif not all(isinstance(item, str) for item in labels_raw):
        fixes.append("FIX: Every entry in `labels` must be a string.")
    else:
        if len(labels_raw) < 1 or len(labels_raw) > 3:
            fixes.append(f"FIX: `labels` must contain 1 to 3 items (got {len(labels_raw)}).")
        cleaned = [item.strip().lower() for item in labels_raw]
        invalid = [item for item in cleaned if item not in ALLOWED_LABELS]
        if invalid:
            fixes.append(
                f"FIX: Invalid label(s) {invalid!r}. Allowed labels: {', '.join(sorted(ALLOWED_LABELS))}."
            )
        if any(item != item.strip().lower() for item in labels_raw):
            fixes.append("FIX: All `labels` entries must be trimmed lowercase strings.")
        if len(cleaned) != len(set(cleaned)):
            fixes.append("FIX: `labels` must not contain duplicates.")
        elif labels_raw != sorted(labels_raw):
            fixes.append(f"FIX: `labels` must be sorted alphabetically (expected {sorted(cleaned)!r}).")
        if not invalid and len(cleaned) == len(set(cleaned)):
            valid_labels = cleaned

    severity = data["severity"]
    if not isinstance(severity, str) or severity not in ALLOWED_SEVERITIES:
        fixes.append(
            f"FIX: `severity` must be one of {', '.join(ALLOWED_SEVERITIES)}, got {severity!r}."
        )

    component = data["component"]
    if not isinstance(component, str) or component not in ALLOWED_COMPONENTS:
        fixes.append(
            f"FIX: `component` must be one of {', '.join(ALLOWED_COMPONENTS)}, got {component!r}."
        )

    repro_status = data["repro_status"]
    if not isinstance(repro_status, str) or repro_status not in ALLOWED_REPRO_STATUSES:
        fixes.append(
            f"FIX: `repro_status` must be one of {', '.join(ALLOWED_REPRO_STATUSES)}, got {repro_status!r}."
        )

    rationale = data["rationale"]
    if not isinstance(rationale, str) or not rationale.strip():
        fixes.append("FIX: `rationale` must be a non-empty string (10 to 220 characters).")
    else:
        rlen = len(rationale.strip())
        if rlen < 10 or rlen > 220:
            fixes.append(
                f"FIX: `rationale` length must be 10 to 220 characters (got {rlen}). Write one concise sentence."
            )

    # Deterministic consistency invariants
    if valid_labels is not None:
        label_set = set(valid_labels)
        if "bug" in label_set and "enhancement" in label_set:
            fixes.append(
                'FIX: `labels` cannot include both "bug" and "enhancement". Choose one primary type.'
            )
        if "question" in label_set and "regression" in label_set:
            fixes.append(
                'FIX: `labels` cannot include both "question" and "regression".'
            )
        if isinstance(repro_status, str) and repro_status in ALLOWED_REPRO_STATUSES:
            if label_set and label_set <= DOC_ENH_Q and repro_status != "not_applicable":
                fixes.append(
                    f'FIX: Pure docs/enhancement/question issues require `repro_status` "not_applicable" (got {repro_status!r}).'
                )
            if ("bug" in label_set or "regression" in label_set) and repro_status == "not_applicable":
                fixes.append(
                    'FIX: Bug or regression issues cannot set `repro_status` to "not_applicable"; use "reproducible", "partial", or "needs_info".'
                )
            if "needs-repro" in label_set and repro_status != "needs_info":
                fixes.append(
                    f'FIX: Label "needs-repro" requires `repro_status` "needs_info" (got {repro_status!r}). '
                    'Either set `repro_status` to "needs_info" or remove "needs-repro".'
                )
        if isinstance(severity, str) and severity in ALLOWED_SEVERITIES:
            if "security" in label_set and severity == "low":
                fixes.append(
                    'FIX: Issues labeled "security" cannot have `severity` "low". Set `severity` to "critical", "high", or "medium".'
                )
            if label_set == {"docs"} and severity in {"critical", "high"}:
                fixes.append(
                    f'FIX: Pure "docs" issues cannot have `severity` {severity!r}. Set `severity` to "low" (or "medium").'
                )
            if "docs" in label_set and "bug" in label_set:
                fixes.append(
                    'FIX: Documentation-only issues use ONLY `labels: ["docs"]`, `severity: "low"`, `component: "docs"`, and `repro_status: "not_applicable"` — remove "bug".'
                )

        # Layer-1 input-grounded consistency diagnostics (zero ground-truth access)
        if component == "docs" and "docs" not in label_set:
            fixes.append(
                f'FIX: `component` cannot be "docs" when `labels` is {valid_labels!r} (no "docs" label). '
                'Pick the actual product component (auth, billing, storage, build, cli, api, ui).'
            )
        if label_set == {"docs"} and component != "docs":
            fixes.append(
                f'FIX: Pure `labels: ["docs"]` requires `component: "docs"`. For a {component} bug (even a minor UI/cosmetic glitch), use `labels: ["bug"]` or `["bug", "needs-repro"]` instead of `["docs"]`.'
            )
        if "security" in label_set and not SECURITY_CUE_RE.search(input_text):
            fixes.append(
                'FIX: Issue contains no security exploit, auth bypass, or data-leak evidence — remove "security" from `labels`.'
            )
        if "performance" in label_set and not PERF_CUE_RE.search(input_text):
            fixes.append(
                'FIX: Issue does not report latency, timeout, high RAM, or OOM performance degradation — remove "performance" from `labels`.'
            )
        if "performance" in label_set and "bug" not in label_set and "enhancement" not in label_set:
            fixes.append(
                'FIX: Performance defects also require "bug" in `labels` alongside "performance".'
            )
        distinct_versions = {v.lower() for v in VERSION_TOKEN_RE.findall(input_text)}
        has_regression_cue = bool(REGRESSION_CUE_RE.search(input_text))
        if "regression" in label_set and not (has_regression_cue or len(distinct_versions) >= 2):
            fixes.append(
                'FIX: Issue does not cite an older working version vs a newer broken version — remove "regression" from `labels`.'
            )
        if "regression" not in label_set and ("bug" in label_set) and has_regression_cue and len(distinct_versions) >= 2:
            fixes.append(
                'FIX: Issue explicitly compares an earlier working version against a newer broken version — add "regression" to `labels`.'
            )
        if "bug" in label_set and (DATA_LOSS_RE.search(input_text) or CRITICAL_OUTAGE_RE.search(input_text)) and severity != "critical":
            fixes.append(
                'FIX: Permanent data loss, production 100% 500 outages, or duplicate billing charges require `severity` "critical".'
            )
        if (
            WORKAROUND_RE.search(input_text)
            and not NO_WORKAROUND_RE.search(input_text)
            and not ({"security", "performance"} & label_set)
            and severity == "high"
        ):
            fixes.append(
                'FIX: Issue provides an explicit workaround — set `severity` to "medium" rather than "high".'
            )
        if DOCS_ONLY_RE.search(input_text) and (
            label_set != {"docs"} or component != "docs" or repro_status != "not_applicable"
        ):
            fixes.append(
                'FIX: Issue is strictly a documentation fix (`docs/*.md` while product behavior already works) — set `labels: ["docs"]`, `component: "docs"`, `severity: "low"`, and `repro_status: "not_applicable"`.'
            )
        if component != "docs" and "docs" not in label_set:
            if re.search(r"\b(?:dockerfile|makefile|buildx)\b", input_text, re.I) and component == "cli":
                fixes.append(
                    'FIX: Makefile/Dockerfile build configuration belongs in `component` "build", not "cli".'
                )
            if re.search(r"\b(?:s3\s+bucket|sqlite|postgres|wal\b)\b", input_text, re.I) and component == "build":
                fixes.append(
                    'FIX: S3/database/object storage belongs in `component` "storage", not "build".'
                )
            if re.search(r"\b(?:stripe|duplicate\s+(?:invoice\s+)?charges?|double[- ]charg\w*|billed\s+twice|proration)\b", input_text, re.I) and component == "api":
                fixes.append(
                    'FIX: Stripe checkout, invoice, proration, or billing charge issues belong in `component` "billing", not "api".'
                )
            if re.search(r"\b(?:oidc|saml|sso|oauth|jwt|rbac|okta)\b", input_text, re.I) and component == "ui":
                fixes.append('FIX: OIDC/SAML/SSO/OAuth/JWT/RBAC issues belong in `component` "auth", not "ui".')
        if isinstance(repro_status, str) and repro_status in ALLOWED_REPRO_STATUSES:
            has_partial_cue = bool(PARTIAL_ISOLATION_RE.search(input_text))
            has_full_steps = bool(
                STEPS_RE.search(input_text)
                and EXPECTED_RE.search(input_text)
                and ACTUAL_RE.search(input_text)
            )
            if has_partial_cue and ("bug" in label_set) and repro_status != "partial":
                fixes.append(
                    'FIX: Reporter explicitly notes missing trigger steps/isolation — set `repro_status` to "partial".'
                )
            elif has_full_steps and not has_partial_cue and ("bug" in label_set) and repro_status != "reproducible":
                fixes.append(
                    'FIX: Issue provides numbered repro steps with Expected/Actual results — set `repro_status` to "reproducible".'
                )
            if (
                repro_status in {"reproducible", "partial"}
                and ("bug" in label_set or "regression" in label_set)
                and not EVIDENCE_CUE_RE.search(input_text)
            ):
                fixes.append(
                    'FIX: Issue has no version, traceback/error log, or numbered repro steps — set `repro_status` to "needs_info" and include "needs-repro" in `labels`.'
                )
            if (
                "bug" in label_set
                and repro_status == "needs_info"
                and "security" not in label_set
                and severity == "high"
            ):
                fixes.append(
                    'FIX: Vague bug lacking repro info without security/outage should have `severity` "medium" (or "low" if cosmetic UI).'
                )

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    data = json.loads(output.strip())
    exp = case["expected"]

    if sorted(data["labels"]) != sorted(exp["labels"]):
        errors.append(f"FAIL: labels={sorted(data['labels'])!r} expected {sorted(exp['labels'])!r}")
    if data["severity"] != exp["severity"]:
        errors.append(f"FAIL: severity={data['severity']!r} expected {exp['severity']!r}")
    if data["component"] != exp["component"]:
        errors.append(f"FAIL: component={data['component']!r} expected {exp['component']!r}")
    if data["repro_status"] != exp["repro_status"]:
        errors.append(f"FAIL: repro_status={data['repro_status']!r} expected {exp['repro_status']!r}")

    return errors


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
