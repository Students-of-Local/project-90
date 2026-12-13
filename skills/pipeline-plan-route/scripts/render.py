#!/usr/bin/env python3
"""Deterministic renderer for pipeline-plan-route.

Accepts a compact card {"skills": ["skill-a", "skill-b", ...]} and expands it
deterministically into the full P90 chain plan:
  {"steps": [{"step_id": "s1", "skill": "...", "input_from": "user_input",
              "output_key": "s1_out", "params": {}}, ...],
   "checkpoint_keys": ["s1_out", "s2_out", ...]}

Also passes through an already-expanded {"steps": [...], "checkpoint_keys": [...]} plan.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _extract_json(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    candidates = [text]
    for block in re.findall(r"```(?:json)?\s*(.*?)```", text, re.DOTALL):
        candidates.append(block.strip())
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidates.append(text[start : end + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(obj, dict):
            return obj
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")

    data = _extract_json(raw)
    if data is None:
        print('FIX: Output one raw JSON object: {"skills": ["<first-skill>", "<second-skill>"]}.')
        return 1

    # Pass-through if already an expanded plan (e.g. direct checker test or bare mode)
    if "steps" in data and "checkpoint_keys" in data and "skills" not in data:
        print(json.dumps(data, ensure_ascii=False))
        return 0

    skills = data.get("skills")
    if not isinstance(skills, list) or len(skills) < 2:
        print("FIX: `skills` must be a JSON array of at least 2 catalog skill ids in stage order.")
        return 1
    if not all(isinstance(s, str) and s.strip() for s in skills):
        print("FIX: Every item in `skills` must be a non-empty catalog skill id string.")
        return 1

    clean = [s.strip() for s in skills]
    steps = []
    checkpoint_keys = []
    for idx, skill_id in enumerate(clean, start=1):
        step_id = f"s{idx}"
        out_key = f"{step_id}_out"
        steps.append(
            {
                "step_id": step_id,
                "skill": skill_id,
                "input_from": "user_input" if idx == 1 else f"s{idx - 1}",
                "output_key": out_key,
                "params": {},
            }
        )
        checkpoint_keys.append(out_key)

    print(json.dumps({"steps": steps, "checkpoint_keys": checkpoint_keys}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
