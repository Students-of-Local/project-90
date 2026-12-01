"""Repeat both scoring paths on a family's non-blind splits, to separate path effects from run-to-run noise.

Usage: python3 diag_repeat.py FAMILY REF RUNS
Prints, per run: the dev_eval path (author.evaluate_dev: dev+validation, workers 4) and the held-out path
(grade.student_eval: workers 1) on dev.jsonl and on validation.jsonl, with failing case ids.
"""
from __future__ import annotations

import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from diag_step1 import export  # noqa: E402
from p90.factory.author import evaluate_dev  # noqa: E402
from p90.factory.grade import student_eval  # noqa: E402

MODEL = "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"


def fails(result: dict) -> str:
    c = Counter(t["case_id"] for t in result["trials"] if not t["grade_passed"])
    return ", ".join(f"{k} x{v}" for k, v in sorted(c.items())) or "none"


def main() -> int:
    family, ref, runs = sys.argv[1], sys.argv[2], int(sys.argv[3])
    for run in range(1, runs + 1):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = export(family, ref, root)
            r = evaluate_dev(root, family, MODEL)
            s = r["summary"]
            print(f"run {run} dev_eval path (dev+validation, workers {r['sampling']['workers']}): "
                  f"{s['passed']}/{s['total']}; failing: {fails(r)}", flush=True)
            for split in ("dev.jsonl", "validation.jsonl"):
                if not (skill / "evals" / split).is_file():
                    continue
                rows = (skill / "evals" / split).read_text(encoding="utf-8")
                (skill / "evals" / "heldout.jsonl").write_text(rows, encoding="utf-8")
                r = student_eval(family, "distilled", root, MODEL)
                s = r["summary"]
                print(f"run {run} held-out path on {split} (workers {r['sampling']['workers']}): "
                      f"{s['passed']}/{s['total']}; failing: {fails(r)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
