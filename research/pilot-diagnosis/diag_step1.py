"""Step 1: grade non-blind splits through the held-out scoring path (p90.factory.grade.student_eval).

Usage: python3 diag_step1.py FAMILY BRANCH_REF SPLITFILE [SPLITFILE...] --out DIR [--modes distilled,bare]

The skill is exported with `git archive` from this clone at BRANCH_REF (read-only git), into a temp
dir. Each SPLITFILE is a path inside the skill (evals/dev.jsonl, evals/validation.jsonl) or an absolute path
to a non-blind file (the probe). Its rows are written into the temp copy's evals/heldout.jsonl slot, so
`student_eval` (split="heldout", workers=1, sandbox executor) grades them. No real held-out file is read.
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from p90.factory.grade import student_eval  # noqa: E402



def export(family: str, ref: str, dest: Path) -> Path:
    wt = REPO  # this clone; fetch origin/factory/family-<id> first
    data = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(wt), "archive", "--format=tar", ref,
                           f"skills/{family}"], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        names = tar.getnames()
        if any("heldout" in n for n in names):
            raise SystemExit("refusing: archive holds a held-out path")
        tar.extractall(dest, filter="data")
    return dest / "skills" / family


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("family")
    ap.add_argument("ref")
    ap.add_argument("splits", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--modes", default="distilled")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    model = "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"
    for split in a.splits:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = export(a.family, a.ref, root)
            src = Path(split) if Path(split).is_absolute() else skill / split
            if any(part in s for s in (split, str(src.resolve())) for part in ("heldout", "research/frame/attempts")):
                raise SystemExit("refusing a held-out path")
            rows = [line for line in src.read_text(encoding="utf-8").splitlines() if line.strip()]
            (skill / "evals" / "heldout.jsonl").write_text("".join(r + "\n" for r in rows), encoding="utf-8")
            if not (skill / "evals" / "dev.jsonl").is_file():
                (skill / "evals" / "dev.jsonl").write_text("", encoding="utf-8")
            for mode in a.modes.split(","):
                result = student_eval(a.family, mode, root, model)
                name = f"{Path(split).stem}_{mode}.json"
                (out / name).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                s = result["summary"]
                print(f"{a.family} {Path(split).name} {mode}: {s['passed']}/{s['total']} passed, "
                      f"{s['failures']} failures, workers={result['sampling']['workers']}, "
                      f"seeds={result['seeds']}, cases={result['cases_count']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
