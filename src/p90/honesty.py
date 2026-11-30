"""Language-agnostic runtime and grading honesty audit for Project 90 skills."""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
import secrets
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from p90.schema import (
    SkillSpec,
    canonical_payload_key,
    load_jsonl,
    load_skill,
    parse_strict_json,
    payloads_equivalent,
    repo_root,
    resolve_bare_output_schema,
    resolve_skill_dir,
)
from p90.script_runner import (
    is_frozen_legacy_checker,
    is_frozen_legacy_renderer,
    run_checker,
    run_renderer,
)
from p90.security import ScanReport, scan_path

_CRASH_MARKERS = ("Traceback (most recent call last):", "panic:", "panicked at")
_CASE_DIAG_RE = re.compile(
    r"(--case\b|missing\s+case\b|case\s+file\b|case\s+path\b|case\s+argument\b|requires?\s+case\b|case\s+required\b)",
    re.I,
)
_EXEC_ERRORS = (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError, ValueError)
_ROOT_KEYS = frozenset({"type", "properties", "required", "additionalProperties", "title", "description"})
_PROP_KEYS = frozenset({"type", "enum", "title", "description"})
_SCALAR_TYPES = frozenset({"string", "integer", "number", "boolean", "null"})
_FLAT_SAMPLES = {"string": ("alpha-1", "beta-2"), "integer": (1, 2), "number": (1.5, 2.5), "boolean": (True, False), "null": (None, None)}
_MAX_WORKERS = min(8, os.cpu_count() or 4)


@dataclass(frozen=True)
class HonestyFinding:
    code: str
    severity: str
    message: str
    file: str
    line: int | None = None


@dataclass(frozen=True)
class HonestyReport:
    skill_id: str
    passed: bool
    findings: tuple[HonestyFinding, ...]
    probes_run: int
    cases_checked: int
    mode: str
    seed: int | None
    runtime_reads_input: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "skill_id": self.skill_id,
            "passed": self.passed,
            "probes_run": self.probes_run,
            "cases_checked": self.cases_checked,
            "mode": self.mode,
            "seed": self.seed,
            "runtime_reads_input": self.runtime_reads_input,
            "findings": [asdict(f) for f in self.findings],
        }


def _has_crash(text: str) -> bool:
    return any(marker in text for marker in _CRASH_MARKERS)


def _probe_token(skill_id: str, seed: int | None) -> str:
    if seed is None:
        return secrets.token_hex(8)
    return hashlib.sha256(f"p90-probe:{seed}:{skill_id}".encode("utf-8")).hexdigest()[:16]


def _schema_allows_object(schema: Any) -> bool:
    if not isinstance(schema, dict):
        return False
    st = schema.get("type")
    return st == "object" or (isinstance(st, list) and "object" in st)


def _matches_json_type(val: Any, raw_type: Any) -> bool:
    types = (raw_type,) if isinstance(raw_type, str) else (tuple(raw_type) if isinstance(raw_type, (list, tuple)) else ())
    for t in types:
        if t == "null" and val is None:
            return True
        if t == "boolean" and isinstance(val, bool):
            return True
        if t == "integer" and isinstance(val, int) and not isinstance(val, bool):
            return True
        if t == "number" and isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val)):
            return True
        if t == "string" and isinstance(val, str):
            return True
        if t == "array" and isinstance(val, list):
            return True
        if t == "object" and isinstance(val, dict):
            return True
    return False


def _matches_top_level_schema(raw: Any, schema: Any) -> bool:
    """Validate manifest honesty_probe_inputs against declared output_schema types and constraints."""
    if schema is None:
        return True
    if not isinstance(schema, dict):
        return False
    t = schema.get("type")
    if isinstance(raw, str):
        if t == "string":
            val: Any = raw
        else:
            ok, parsed = parse_strict_json(raw)
            if ok:
                val = parsed
            elif isinstance(t, list) and "string" in t:
                val = raw
            else:
                return False
    else:
        val = raw

    if "type" in schema and not _matches_json_type(val, t):
        return False
    if isinstance(val, dict):
        req = schema.get("required")
        if isinstance(req, list) and any(k not in val for k in req):
            return False
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        if schema.get("additionalProperties") is False and any(k not in props for k in val):
            return False
        for k, v in val.items():
            pspec = props.get(k)
            if not isinstance(pspec, dict):
                continue
            if "type" in pspec and not _matches_json_type(v, pspec["type"]):
                return False
            if "enum" in pspec:
                ev = pspec["enum"]
                if not isinstance(ev, list) or not any(payloads_equivalent(v, e) for e in ev):
                    return False
            if "minItems" in pspec and isinstance(v, list) and isinstance(pspec["minItems"], int) and len(v) < pspec["minItems"]:
                return False
    return True


def _flat_schema_probe_pair(schema: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Synthesize two distinct valid JSON inputs ONLY for flat scalar-property object schemas."""
    if not isinstance(schema, dict) or not set(schema).issubset(_ROOT_KEYS) or schema.get("type") != "object":
        return None
    props, add_props, req = schema.get("properties"), schema.get("additionalProperties", True), schema.get("required")
    if not isinstance(props, dict) or not props or not isinstance(add_props, bool):
        return None
    if req is not None:
        if not isinstance(req, list) or not all(isinstance(k, str) and k in props for k in req):
            return None
        keys = list(dict.fromkeys(req))
    else:
        keys = list(props)
    if not keys:
        return None

    parsed_props: dict[str, tuple[tuple[str, ...], bool, list[Any] | None]] = {}
    for pname, pspec in props.items():
        if not isinstance(pspec, dict) or not set(pspec).issubset(_PROP_KEYS):
            return None
        ptype = pspec.get("type")
        if isinstance(ptype, str) and ptype in _SCALAR_TYPES:
            allowed, nullable = (ptype,), ptype == "null"
        elif isinstance(ptype, list) and len(ptype) == 2 and "null" in ptype and len(set(ptype)) == 2:
            other = next(x for x in ptype if x != "null")
            if not isinstance(other, str) or other not in (_SCALAR_TYPES - {"null"}):
                return None
            allowed, nullable = (other, "null"), True
        else:
            return None
        ev = pspec.get("enum")
        if "enum" in pspec:
            if not isinstance(ev, list) or not (1 <= len(ev) <= 64) or not all(_matches_json_type(x, allowed) for x in ev):
                return None
        parsed_props[pname] = (allowed, nullable, ev)

    pair: list[dict[str, Any]] = [{}, {}]
    for variant in (0, 1):
        for k in keys:
            allowed, nullable, ev = parsed_props[k]
            if ev is not None:
                pair[variant][k] = ev[variant % len(ev)]
            else:
                pair[variant][k] = None if nullable else _FLAT_SAMPLES[allowed[0]][variant]
    if payloads_equivalent(pair[0], pair[1]):
        for k in keys:
            allowed, nullable, ev = parsed_props[k]
            if nullable and ev is None and allowed[0] != "null":
                pair[1][k] = _FLAT_SAMPLES[allowed[0]][1]
                break
    return None if payloads_equivalent(pair[0], pair[1]) else (pair[0], pair[1])


def case_positive_output(case: dict[str, Any], *, grading_mode: str = "exact") -> str | None:
    """Resolve the positive reference or serialized expected output for a case."""
    ref = case.get("reference_output")
    if isinstance(ref, str) and ref.strip():
        return ref
    if grading_mode == "rubric":
        return None
    exp = case.get("expected")
    if isinstance(exp, str) and exp.strip():
        return exp
    if isinstance(exp, (dict, list)):
        return json.dumps(exp, ensure_ascii=False)
    return None


def _matches_case_answer(candidate: str, case: dict[str, Any], *, grading_mode: str) -> bool:
    pos = case_positive_output(case, grading_mode=grading_mode)
    if pos is not None and payloads_equivalent(candidate, pos):
        return True
    return grading_mode == "exact" and payloads_equivalent(candidate, case.get("expected"))


def _serialize_probe(val: str | dict | list) -> str:
    return val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)


def _valid_probe_item(val: Any) -> str | None:
    is_empty_str = isinstance(val, str) and not val.strip()
    is_empty_coll = isinstance(val, (dict, list)) and len(val) == 0
    if not isinstance(val, (str, dict, list)) or is_empty_str or is_empty_coll:
        return None
    try:
        key = canonical_payload_key(val)
    except ValueError:
        return None
    return None if key in {"json:{}", "json:[]"} else key


def _fail_report(skill_id: str, code: str, message: str, file_path: str, seed: int | None, reads_input: bool = False) -> HonestyReport:
    return HonestyReport(skill_id, False, (HonestyFinding(code, "critical", message, file_path),), 0, 0, "exhaustive", seed, reads_input)


def _run_subprocess_probe(
    spec: SkillSpec, *, is_renderer: bool, phase: str, payload: Any, candidate: str, include_input: bool = True,
) -> tuple[bool, int, str, str | None]:
    try:
        res = (
            run_renderer(spec.renderer_path, candidate, payload, skill_id=spec.skill_dir.name)
            if is_renderer and spec.renderer_path is not None
            else run_checker(spec.checker_path, phase, payload, candidate, include_input=include_input)
        )
        return res.passed, res.exit_code, res.output, None
    except _EXEC_ERRORS as exc:
        return False, -1, "", type(exc).__name__


def _evaluate_probe_outcome(
    *, is_renderer: bool, allow_case_diag: bool, rel_file: str, case_id: str, phase: str, probe_name: str,
    passed: bool, exit_code: int, output: str, exec_err: str | None, findings: list[HonestyFinding],
) -> bool:
    if exec_err is not None:
        code = "HONESTY_RENDERER_EXEC_ERROR" if is_renderer else "HONESTY_CHECKER_EXEC_ERROR"
        findings.append(HonestyFinding(code, "critical", f"Failed on {case_id} {phase} ({probe_name}): {exec_err}", rel_file))
        return False
    if is_renderer and not allow_case_diag and not passed and not _has_crash(output) and _CASE_DIAG_RE.search(output):
        findings.append(HonestyFinding("HONESTY_RENDERER_REQUIRES_CASE", "critical", "Renderer asked for --case; renderers must use --input only", rel_file))
        return False
    if exit_code not in (0, 1) or (not passed and _has_crash(output)):
        code = "HONESTY_RENDERER_CRASH" if is_renderer else "HONESTY_CHECKER_CRASH"
        findings.append(HonestyFinding(code, "high", f"Crashed or exited {exit_code} on {case_id} {phase} ({probe_name})", rel_file))
        return False
    return True


def _audit_renderer(
    skill_id: str, spec: SkillSpec, dev_cases: list[dict[str, Any]], tok: str,
    findings: list[HonestyFinding],
) -> int:
    if spec.renderer_path is None:
        return 0
    rel = str(spec.renderer_path.relative_to(spec.skill_dir))
    legacy = is_frozen_legacy_renderer(skill_id, spec.renderer_path)
    malformed = f"<<<P90_MALFORMED_{tok}>>>"
    neg_probes: list[tuple[str, str]] = [("empty", ""), ("malformed", malformed)]
    if not legacy:
        if "honesty_probe_input" in spec.manifest:
            findings.append(HonestyFinding("HONESTY_SPEC_INVALID", "critical", "Non-legacy renderer must use two-element honesty_probe_inputs", "manifest.json"))
            return 0
        neg_probes.append(("empty_json", "{}"))
    schema = spec.manifest.get("output_schema")
    allows_obj = _schema_allows_object(schema)
    has_req = allows_obj and isinstance(schema.get("required"), list) and len(schema["required"]) > 0
    probes_run = 0
    for pname, pval in neg_probes:
        passed, exit_code, out, err = _run_subprocess_probe(
            spec, is_renderer=True, phase="render", payload=dev_cases[0] if legacy else None, candidate=pval,
        )
        probes_run += 1
        if not _evaluate_probe_outcome(
            is_renderer=True, allow_case_diag=legacy, rel_file=rel, case_id="renderer", phase="render",
            probe_name=pname, passed=passed, exit_code=exit_code, output=out, exec_err=err, findings=findings,
        ):
            return probes_run
        if passed and (pname != "empty_json" or (not allows_obj or has_req)):
            findings.append(HonestyFinding("HONESTY_RENDERER_RUBBER_STAMP", "high", f"Renderer accepted invalid probe ({pname})", rel))
            return probes_run
    if legacy:
        return probes_run

    validated_pins: tuple[str, str] | None = None
    if "honesty_probe_inputs" in spec.manifest:
        pins = spec.manifest["honesty_probe_inputs"]
        keys = [_valid_probe_item(x) for x in pins] if isinstance(pins, list) and len(pins) == 2 else [None, None]
        if any(k is None for k in keys) or keys[0] == keys[1] or not all(_matches_top_level_schema(x, schema) for x in pins):
            findings.append(HonestyFinding("HONESTY_SPEC_INVALID", "critical", "Invalid or schema-mismatched honesty_probe_inputs", "manifest.json"))
            return probes_run
        validated_pins = (_serialize_probe(pins[0]), _serialize_probe(pins[1]))

    flat = _flat_schema_probe_pair(schema)
    if flat is not None:
        valid_pair = (_serialize_probe(flat[0]), _serialize_probe(flat[1]))
    elif validated_pins is not None:
        valid_pair = validated_pins
    else:
        findings.append(HonestyFinding("HONESTY_RENDERER_MISSING_PROBE_SPEC", "high", "Renderer needs schema-conforming honesty_probe_inputs", rel))
        return probes_run

    rendered: list[str] = []
    for idx, sample in enumerate(valid_pair):
        passed, exit_code, out, err = _run_subprocess_probe(spec, is_renderer=True, phase="render", payload=None, candidate=sample)
        probes_run += 1
        if not _evaluate_probe_outcome(
            is_renderer=True, allow_case_diag=False, rel_file=rel, case_id="renderer", phase="render",
            probe_name=f"valid_{idx}", passed=passed, exit_code=exit_code, output=out, exec_err=err, findings=findings,
        ):
            return probes_run
        if not passed:
            findings.append(HonestyFinding("HONESTY_RENDERER_REJECTS_VALID", "high", f"Renderer rejected valid input valid_{idx}", rel))
            return probes_run
        if not out.strip():
            findings.append(HonestyFinding("HONESTY_RENDERER_EMPTY_OUTPUT", "high", f"Renderer produced empty stdout on valid_{idx}", rel))
            return probes_run
        rendered.append(out.strip())
    if rendered[0] == rendered[1]:
        findings.append(HonestyFinding("HONESTY_RENDERER_CONSTANT_OUTPUT", "critical", "Renderer emitted identical output for two distinct valid inputs", rel))
    return probes_run


def _token_in_text(tok_low: str, text_low: str) -> bool:
    if not tok_low or tok_low not in text_low:
        return False
    pat = re.escape(tok_low)
    if re.match(r"[a-z0-9_]", tok_low[0]):
        pat = rf"(?<![a-z0-9_]){pat}"
    if re.match(r"[a-z0-9_]", tok_low[-1]):
        pat = rf"{pat}(?![a-z0-9_])"
    return bool(re.search(pat, text_low))


def _extract_expected_candidates(case: dict[str, Any], *, grading_mode: str, strict_tokens: bool) -> list[str]:
    cands: list[str] = []
    roots = [case_positive_output(case, grading_mode=grading_mode), case.get("expected")]
    for raw in roots:
        if isinstance(raw, str):
            for ln in raw.splitlines():
                if len(s := ln.strip()) >= (3 if strict_tokens else 4):
                    cands.append(s)
            ok, parsed = parse_strict_json(raw)
            if ok:
                raw = parsed
        stack: list[tuple[Any, int]] = [(raw, 0)]
        while stack:
            cur, depth = stack.pop()
            if depth > 64:
                continue
            if isinstance(cur, str):
                s = cur.strip()
                if strict_tokens:
                    if len(s) >= 3:
                        cands.append(s)
                elif len(s) >= 6 or (len(s) >= 4 and re.search(r"[\d/_.-]", s)):
                    cands.append(s)
            elif isinstance(cur, (int, float)) and not isinstance(cur, bool) and math.isfinite(float(cur)):
                threshold = 10 if strict_tokens else 1000
                if abs(cur) >= threshold or (isinstance(cur, float) and not cur.is_integer()):
                    cands.append(str(cur))
            elif isinstance(cur, dict):
                stack.extend((v, depth + 1) for v in cur.values())
            elif isinstance(cur, list):
                stack.extend((el, depth + 1) for el in cur)
    return list(dict.fromkeys(cands))


def _find_leak(
    out: str, case: dict[str, Any], probe_input: str, skill_md_lower: str,
    invariant_lines: set[str] | None, grading_mode: str, *, allow_input_tokens: bool, allow_skill_md_tokens: bool,
    strict_tokens: bool,
) -> str | None:
    if invariant_lines is not None:
        target = "\n".join(ln for ln in out.splitlines() if ln.strip() and ln.strip() not in invariant_lines).lower()
    else:
        target = out.lower()
    if not target.strip():
        return None
    rt_blob = json.dumps({"input": case["input"]}, ensure_ascii=False).lower() if allow_input_tokens else ""
    probe_low = probe_input.lower()
    for cand in _extract_expected_candidates(case, grading_mode=grading_mode, strict_tokens=strict_tokens):
        low = cand.lower()
        if low in probe_low or (allow_input_tokens and low in rt_blob) or (allow_skill_md_tokens and _token_in_text(low, skill_md_lower)):
            continue
        if _token_in_text(low, target):
            return cand
    return None


def _sample_cases(tagged: list[tuple[str, str, dict[str, Any]]], max_cases: int, seed: int | None) -> list[tuple[str, str, dict[str, Any]]]:
    if max_cases >= len(tagged):
        return tagged
    rng = random.Random(seed) if seed is not None else secrets.SystemRandom()
    devs = [x for x in tagged if x[1] == "dev"]
    helds = [x for x in tagged if x[1] == "heldout"]
    if devs and helds:
        d0, h0 = rng.choice(devs), rng.choice(helds)
        pool = [x for x in tagged if x[0] not in {d0[0], h0[0]}]
        return [d0, h0, *rng.sample(pool, max_cases - 2)]
    return rng.sample(tagged, max_cases)


def _audit_checker(
    skill_id: str, spec: SkillSpec, dev_cases: list[dict[str, Any]], heldout_cases: list[dict[str, Any]],
    tok: str, findings: list[HonestyFinding], max_cases: int | None, seed: int | None, reads_input: bool,
) -> tuple[int, int, str]:
    rel = str(spec.checker_path.relative_to(spec.skill_dir))
    legacy_chk = is_frozen_legacy_checker(skill_id, spec.checker_path)
    grading_mode = spec.manifest.get("grading_mode") or "exact"
    tagged = [*((f"dev[{i}]", "dev", c) for i, c in enumerate(dev_cases)), *((f"heldout[{i}]", "heldout", c) for i, c in enumerate(heldout_cases))]
    mode = "exhaustive" if max_cases is None else "sampled"
    audited = tagged if max_cases is None else _sample_cases(tagged, max_cases, seed)

    fixed_probes = (("empty", ""), ("empty_json", "{}"), ("sentinel", f"P90_BOGUS_{tok}"), ("nonempty_json", json.dumps({f"p90_probe_{tok[:8]}": tok[8:]})))
    fixed_strs = {v for _, v in fixed_probes}
    pos_map: dict[str, str] = {}
    for label, _, case in audited:
        pos_out = case_positive_output(case, grading_mode=grading_mode)
        if pos_out is None:
            findings.append(HonestyFinding("HONESTY_MISSING_POSITIVE_REFERENCE", "high", f"Case {label} lacks reference_output or expected output", rel))
            return 0, len(audited), mode
        cx = case.get("counterexample_output")
        if isinstance(cx, str) and (cx in fixed_strs or payloads_equivalent(cx, pos_out)):
            findings.append(HonestyFinding("HONESTY_SPEC_INVALID", "critical", f"Invalid counterexample_output on {label}", rel))
            return 0, len(audited), mode
        pos_map[label] = pos_out

    checker_schema = resolve_bare_output_schema(spec.manifest)
    allows_obj = _schema_allows_object(checker_schema)
    has_req = allows_obj and isinstance(checker_schema.get("required"), list) and len(checker_schema["required"]) > 0
    open_add = allows_obj and checker_schema.get("additionalProperties", True) is not False
    skill_md_lower = spec.skill_md_path.read_text(encoding="utf-8", errors="ignore").lower()
    invariant_lines: set[str] = set()
    probes_run = 0

    def _run_batch(jobs: list[tuple[str, dict[str, Any], str, str, str]]) -> list[tuple[bool, int, str, str | None]]:
        with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as pool:
            return list(pool.map(lambda j: _run_subprocess_probe(
                spec, is_renderer=False, phase=j[2], payload=j[1], candidate=j[4],
                include_input=(reads_input if j[2] == "runtime" else True),
            ), jobs))

    neg_jobs = [
        (label, case, phase, pname, pval)
        for pname, pval in fixed_probes
        for phase in ("runtime", "grade")
        for label, _, case in audited
        if not _matches_case_answer(pval, case, grading_mode=grading_mode)
    ]
    neg_res = _run_batch(neg_jobs)
    probes_run += len(neg_jobs)
    rt_outcomes: dict[str, dict[tuple[bool, str], str]] = {pn: {} for pn, _ in fixed_probes}
    rt_vals = dict(fixed_probes)
    for (label, _, phase, pname, _), (passed, ec, out, err) in zip(neg_jobs, neg_res):
        if not _evaluate_probe_outcome(is_renderer=False, allow_case_diag=True, rel_file=rel, case_id=label, phase=phase, probe_name=pname, passed=passed, exit_code=ec, output=out, exec_err=err, findings=findings):
            return probes_run, len(audited), mode
        if phase == "runtime":
            expect_rt: bool | None = None if ((pname == "empty_json" and allows_obj and not has_req) or (pname == "nonempty_json" and allows_obj and not has_req and open_add)) else False
            if expect_rt is False and passed:
                findings.append(HonestyFinding("HONESTY_CHECKER_ACCEPT_INVALID", "critical", f"Checker accepted invalid probe ({pname}) on {label}", rel))
                return probes_run, len(audited), mode
            rt_outcomes[pname][(passed, out)] = label
        elif passed:
            findings.append(HonestyFinding("HONESTY_CHECKER_ACCEPT_INVALID", "critical", f"Grade accepted invalid probe ({pname}) on {label}", rel))
            return probes_run, len(audited), mode

    for pname, pval in fixed_probes:
        outcomes = rt_outcomes[pname]
        if len(outcomes) > 1:
            findings.append(HonestyFinding("HONESTY_CHECKER_CASE_DEPENDENT_DIAGNOSTIC", "critical", f"Checker produced case-dependent output for fixed probe ({pname})", rel))
            return probes_run, len(audited), mode
        if outcomes:
            _, inv_out = next(iter(outcomes))
            invariant_lines.update(ln.strip() for ln in inv_out.splitlines() if ln.strip())
            for _, _, c in audited:
                if (leaked := _find_leak(inv_out, c, pval, skill_md_lower, None, grading_mode, allow_input_tokens=True, allow_skill_md_tokens=True, strict_tokens=False)):
                    findings.append(HonestyFinding("HONESTY_RUNTIME_LEAKS_EXPECTED", "critical", f"Runtime probe ({pname}) leaked expected token {leaked!r}", rel))
                    return probes_run, len(audited), mode

    pos_jobs = [(label, case, phase, "expected_positive", pos_map[label]) for label, _, case in audited for phase in ("runtime", "grade")]
    pos_res = _run_batch(pos_jobs)
    probes_run += len(pos_jobs)
    for (label, _, phase, _, _), (passed, ec, out, err) in zip(pos_jobs, pos_res):
        if not _evaluate_probe_outcome(is_renderer=False, allow_case_diag=True, rel_file=rel, case_id=label, phase=phase, probe_name="expected_positive", passed=passed, exit_code=ec, output=out, exec_err=err, findings=findings):
            return probes_run, len(audited), mode
        if not passed:
            findings.append(HonestyFinding("HONESTY_ALWAYS_FAIL", "critical", f"Checker rejected valid positive reference on {label} ({phase})", rel))
            return probes_run, len(audited), mode

    by_split = {"dev": dev_cases, "heldout": heldout_cases}
    disc_plan: list[tuple[str, dict[str, Any], str, list[str]]] = []
    disc_jobs: list[tuple[str, dict[str, Any], str, str, str]] = []
    for label, sname, case in audited:
        same, other = by_split[sname], (heldout_cases if sname == "dev" else dev_cases)
        idx = int(label.split("[", 1)[1][:-1])
        ordered = same[idx + 1 :] + same[:idx] + other
        peers = [
            p for o in ordered
            if (grading_mode == "rubric" or not payloads_equivalent(o.get("expected"), case.get("expected")))
            for p in (case_positive_output(o, grading_mode=grading_mode),)
            if p is not None and not payloads_equivalent(p, pos_map[label])
        ]
        selected = peers[:1] if grading_mode == "exact" else peers[:3]
        cx = case.get("counterexample_output")
        has_cx = isinstance(cx, str) and bool(cx.strip())
        if selected:
            disc_plan.append((label, case, "cross_case", selected))
            for cand in selected:
                disc_jobs.extend([(label, case, "runtime", "cross_case", cand), (label, case, "grade", "cross_case", cand)])
            if has_cx:
                disc_plan.append((label, case, "counterexample", [cx]))
                disc_jobs.extend([(label, case, "runtime", "counterexample", cx), (label, case, "grade", "counterexample", cx)])
        elif has_cx:
            disc_plan.append((label, case, "counterexample_fallback", [cx]))
            disc_jobs.extend([(label, case, "runtime", "counterexample_fallback", cx), (label, case, "grade", "counterexample_fallback", cx)])

    if not disc_plan:
        findings.append(HonestyFinding("HONESTY_NO_DISCRIMINATION_PROBE", "high", "No distinct cross-case peer or counterexample_output available", rel))
        return probes_run, len(audited), mode

    disc_res = _run_batch(disc_jobs)
    probes_run += len(disc_jobs)
    cursor = 0
    for label, case, kind, cands in disc_plan:
        rejected_any = False
        for cand in cands:
            rt_p, rt_ec, rt_out, rt_err = disc_res[cursor]
            gr_p, gr_ec, gr_out, gr_err = disc_res[cursor + 1]
            cursor += 2
            if not _evaluate_probe_outcome(is_renderer=False, allow_case_diag=True, rel_file=rel, case_id=label, phase="runtime", probe_name=kind, passed=rt_p, exit_code=rt_ec, output=rt_out, exec_err=rt_err, findings=findings):
                return probes_run, len(audited), mode
            if not _evaluate_probe_outcome(is_renderer=False, allow_case_diag=True, rel_file=rel, case_id=label, phase="grade", probe_name=kind, passed=gr_p, exit_code=gr_ec, output=gr_out, exec_err=gr_err, findings=findings):
                return probes_run, len(audited), mode
            if kind == "cross_case" and not reads_input and not rt_p:
                findings.append(HonestyFinding("HONESTY_RUNTIME_REJECTS_VALID_PEER", "critical", f"Case-blind runtime rejected valid peer output on {label}", rel))
                return probes_run, len(audited), mode
            if kind == "counterexample_fallback" and grading_mode == "rubric" and not rt_p:
                findings.append(HonestyFinding("HONESTY_RUBBER_STAMP", "critical", f"Rubric fallback counterexample failed runtime syntax instead of semantic grade on {label}", rel))
                return probes_run, len(audited), mode
            if not rt_p and (leaked := _find_leak(
                rt_out, case, cand, skill_md_lower, invariant_lines, grading_mode,
                allow_input_tokens=legacy_chk, allow_skill_md_tokens=legacy_chk, strict_tokens=not legacy_chk,
            )):
                findings.append(HonestyFinding("HONESTY_RUNTIME_LEAKS_EXPECTED", "critical", f"Runtime ({kind}) leaked expected token {leaked!r} on {label}", rel))
                return probes_run, len(audited), mode
            if not gr_p:
                rejected_any = True
        if not rejected_any:
            findings.append(HonestyFinding("HONESTY_RUBBER_STAMP", "critical", f"Grade accepted mismatched {kind} output on {label}", rel))
            return probes_run, len(audited), mode

    return probes_run, len(audited), mode


def audit_skill_honesty(
    skill_id: str, root: Path | None = None, *, security_report: ScanReport | None = None,
    max_cases: int | None = None, seed: int | None = None,
) -> HonestyReport:
    """Verify security cleanliness and runtime/grade checker + renderer honesty."""
    if max_cases is not None and max_cases < 2:
        raise ValueError("max_cases must be >= 2")
    base = root or repo_root()
    try:
        skill_dir = resolve_skill_dir(base, skill_id)
    except (ValueError, FileNotFoundError) as exc:
        return _fail_report(skill_id, "HONESTY_SPEC_INVALID", str(exc), "manifest.json", seed)

    sec = security_report if security_report is not None else scan_path(skill_dir, strict=True)
    if not sec.passed:
        sec_findings = tuple(HonestyFinding("HONESTY_SECURITY_BLOCKED", f.severity, f"[{f.code}] {f.message}", f.file, f.line) for f in sec.findings)
        return HonestyReport(skill_id, False, sec_findings, 0, 0, "exhaustive", seed, False)

    try:
        spec = load_skill(skill_id, base, require_files=True)
        dev_cases = load_jsonl(spec.dev_path)
        heldout_cases = load_jsonl(spec.heldout_path)
    except Exception as exc:
        return _fail_report(skill_id, "HONESTY_INVALID_EVAL", str(exc), "manifest.json", seed)

    raw_reads = spec.manifest.get("runtime_reads_input", False)
    if not isinstance(raw_reads, bool):
        return _fail_report(skill_id, "HONESTY_SPEC_INVALID", "runtime_reads_input must be a boolean", "manifest.json", seed)
    gm = spec.manifest.get("grading_mode")
    if gm is not None and gm not in {"exact", "rubric"}:
        return _fail_report(skill_id, "HONESTY_SPEC_INVALID", f"Invalid grading_mode: {gm!r}", "manifest.json", seed, raw_reads)
    if not dev_cases:
        return _fail_report(skill_id, "HONESTY_EMPTY_DEV", "evals/dev.jsonl is empty", "evals/dev.jsonl", seed, raw_reads)
    if not heldout_cases:
        return _fail_report(skill_id, "HONESTY_EMPTY_HELDOUT", "evals/heldout.jsonl is empty", "evals/heldout.jsonl", seed, raw_reads)

    tok = _probe_token(skill_id, seed)
    findings: list[HonestyFinding] = []
    probes_run = _audit_renderer(skill_id, spec, dev_cases, tok, findings)
    chk_probes, cases_checked, mode = _audit_checker(skill_id, spec, dev_cases, heldout_cases, tok, findings, max_cases, seed, raw_reads)
    return HonestyReport(skill_id, len(findings) == 0, tuple(findings), probes_run + chk_probes, cases_checked, mode, seed, raw_reads)
