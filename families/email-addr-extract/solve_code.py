#!/usr/bin/env python3
"""Deterministic pure-code baseline solver for email-addr-extract."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
import re

REQUIRED_INPUTS = ["text", "deobfuscate"]
EMAIL_RE = re.compile(r"\b[A-Za-z0-9!#$%&'*+\-/=?^_`{|}~]+(?:\.[A-Za-z0-9!#$%&'*+\-/=?^_`{|}~]+)*@[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?)+\b")


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)
    txt = str(case_input["text"])
    if case_input.get("deobfuscate"):
        txt = re.sub(r"\s*\[at\]\s*", "@", txt, flags=re.I)
        txt = re.sub(r"\s*\[dot\]\s*", ".", txt, flags=re.I)
    found = []
    for m in EMAIL_RE.findall(txt):
        local, dom = m.split("@", 1)
        if len(local) <= 64 and len(dom) <= 255 and len(m) <= 254:
            found.append(m)
    return json.dumps(found)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    print(solve(case["input"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
