#!/usr/bin/env python3
"""Two-layer checker for s1374 (page makeup).

Layer 1 (runtime): sees only the input and the answer; structural and consistency checks.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TOP = ["job", "pages_used", "blocks"]
BLK = ["name", "text", "new_size_pt", "leading_pt", "page", "y_pt"]
BLK_INT = ["new_size_pt", "leading_pt", "page", "y_pt"]


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
        if t.endswith("```"):
            t = t[:-3]
        t = t.strip()
    try:
        return json.loads(t), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)[:80]


def _norm(s: str) -> str:
    return " ".join(s.split())


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Reply must be one JSON object and nothing else (" + err + ")."]
    if not isinstance(obj, dict):
        return ["FIX: Reply must be a JSON object with keys job, pages_used, blocks."]
    fixes: list[str] = []
    for k in TOP:
        if k not in obj:
            fixes.append("FIX: Missing key `" + k + "`.")
    for k in obj:
        if k not in TOP:
            fixes.append("FIX: Remove unknown key `" + str(k) + "`.")
    if fixes:
        return fixes
    if not isinstance(obj["job"], str):
        fixes.append("FIX: `job` must be a string copied from the ticket.")
    if not _isint(obj["pages_used"]):
        fixes.append("FIX: `pages_used` must be a whole number.")
    blocks = obj["blocks"]
    if not isinstance(blocks, list) or not blocks:
        fixes.append("FIX: `blocks` must be a non-empty list, one entry per ticket block.")
        return fixes
    for i, b in enumerate(blocks, 1):
        if not isinstance(b, dict):
            fixes.append("FIX: Block %d must be an object." % i)
            continue
        for k in BLK:
            if k not in b:
                fixes.append("FIX: Block %d is missing `%s`." % (i, k))
        for k in b:
            if k not in BLK:
                fixes.append("FIX: Block %d has unknown key `%s`." % (i, str(k)))
        for k in ("name", "text"):
            if k in b and not isinstance(b[k], str):
                fixes.append("FIX: Block %d `%s` must be a string." % (i, k))
        for k in BLK_INT:
            if k in b and not _isint(b[k]):
                fixes.append("FIX: Block %d `%s` must be a whole number with no quotes or units." % (i, k))
    if fixes:
        return fixes

    src = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    nsrc = _norm(src)
    if _norm(obj["job"]) not in nsrc:
        fixes.append("FIX: `job` must be copied exactly from the ticket.")
    for i, b in enumerate(blocks, 1):
        if _norm(b["name"]) not in nsrc:
            fixes.append("FIX: Block %d name `%s` is not on the ticket; copy it exactly." % (i, b["name"]))
        if _norm(b["text"]) not in nsrc:
            fixes.append("FIX: Block %d text is not on the ticket; copy it exactly." % i)
        if b["new_size_pt"] < 1 or b["leading_pt"] <= b["new_size_pt"] - 1:
            fixes.append("FIX: Block %d size or leading is not valid." % i)
        if b["page"] < 1 or b["y_pt"] < 0:
            fixes.append("FIX: Block %d page must be 1 or more and y_pt 0 or more." % i)
    if fixes:
        return fixes

    adds = {int(b["leading_pt"]) - int(b["new_size_pt"]) for b in blocks}
    if len(adds) > 1:
        fixes.append("FIX: leading_pt minus new_size_pt must be the same number for every block (the leading addition).")

    prev_page = 1
    prev_y = None
    for i, b in enumerate(blocks, 1):
        page = int(b["page"])
        y = int(b["y_pt"])
        if i == 1:
            if page != 1 or y != 0:
                fixes.append("FIX: The first block must be on page 1 at y_pt 0.")
        else:
            if page == prev_page:
                if y <= prev_y:
                    fixes.append("FIX: Block %d must sit lower than block %d on the same page." % (i, i - 1))
            elif page == prev_page + 1:
                if y != 0:
                    fixes.append("FIX: Block %d starts a new page, so y_pt must be 0." % i)
            else:
                fixes.append("FIX: Block %d page must be the same page or the next page number." % i)
        prev_page = page
        prev_y = y
    if int(obj["pages_used"]) != int(blocks[-1]["page"]):
        fixes.append("FIX: `pages_used` must equal the page number of the last block.")
    return fixes


def _cmp(e: Any, a: Any, path: str, errs: list[str]) -> None:
    if isinstance(e, dict):
        if not isinstance(a, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        for k in e:
            if k not in a:
                errs.append("FAIL: %s.%s is missing." % (path, k))
        for k in a:
            if k not in e:
                errs.append("FAIL: %s.%s is not allowed." % (path, k))
        for k in e:
            if k in a:
                _cmp(e[k], a[k], path + "." + str(k), errs)
    elif isinstance(e, list):
        if not isinstance(a, list):
            errs.append("FAIL: %s should be a list." % path)
            return
        if len(e) != len(a):
            errs.append("FAIL: %s has %d items, expected %d." % (path, len(a), len(e)))
            return
        for i, (x, y) in enumerate(zip(e, a)):
            _cmp(x, y, "%s[%d]" % (path, i), errs)
    elif isinstance(e, bool):
        if a is not e:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(e, int):
        if not _isint(a) or int(a) != e:
            errs.append("FAIL: %s expected %s, got %r." % (path, e, a))
    elif isinstance(e, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - e) > 1e-9:
            errs.append("FAIL: %s expected %s, got %r." % (path, e, a))
    else:
        if not isinstance(a, str) or a != e:
            errs.append("FAIL: %s expected %r, got %r." % (path, e, a))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output) if isinstance(output, str) else (None, "not text")
    if err is not None:
        return errors or ["FAIL: output is not valid JSON."]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    _cmp(expected, obj, "answer", errors)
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
