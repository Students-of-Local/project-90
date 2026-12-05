#!/usr/bin/env python3
"""Two-layer checker for s0745 (archive maintenance for images, photos, work products)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ["archive", "keep_active", "delete_duplicate", "remove_license_expired", "review"]
FOLDERS = ["photos", "images", "work_products", "none"]
TOL = 0.005


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    return json.loads(text)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        data = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with only one JSON object, no extra words."]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    want = {"files", "archive_count", "archive_total_mb"}
    if set(data.keys()) != want:
        fixes.append("FIX: Top-level keys must be exactly files, archive_count, archive_total_mb.")
    files = data.get("files")
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    n_archive = 0
    if not isinstance(files, list) or not files:
        fixes.append("FIX: files must be a non-empty list with one entry per file line, in input order.")
    else:
        for i, item in enumerate(files):
            tag = f"files[{i}]"
            if not isinstance(item, dict) or set(item.keys()) != {"name", "decision", "folder"}:
                fixes.append(f"FIX: {tag} must have exactly name, decision, folder.")
                continue
            name, dec, fol = item["name"], item["decision"], item["folder"]
            if not isinstance(name, str) or name not in text:
                fixes.append(f"FIX: {tag}.name must be copied exactly from the input file name.")
            if dec not in DECISIONS:
                fixes.append(f"FIX: {tag}.decision must be one of {', '.join(DECISIONS)}.")
                continue
            if fol not in FOLDERS:
                fixes.append(f"FIX: {tag}.folder must be one of {', '.join(FOLDERS)}.")
                continue
            if dec == "archive":
                n_archive += 1
                if fol == "none":
                    fixes.append(f"FIX: {tag} is archive, so folder must be photos, images or work_products.")
            elif fol != "none":
                fixes.append(f"FIX: {tag} is not archive, so folder must be none.")
    ac = data.get("archive_count")
    if not _is_num(ac) or (isinstance(ac, float) and ac != int(ac)):
        fixes.append("FIX: archive_count must be a whole number.")
    elif isinstance(files, list) and ac != n_archive:
        fixes.append(f"FIX: archive_count must equal the number of archive decisions ({n_archive}).")
    at = data.get("archive_total_mb")
    if not _is_num(at) or at < 0:
        fixes.append("FIX: archive_total_mb must be a number, 0.0 or more.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not _is_num(got) or (isinstance(got, float) and got != int(got)) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, float):
        if not _is_num(got) or abs(float(got) - exp) > TOL:
            errs.append(f"FAIL: {path} expected {exp}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    data = _parse(output)
    _cmp(expected, data, "$", errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
