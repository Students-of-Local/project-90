#!/usr/bin/env python3
"""Decision-model A/B on one factory family's dev and validation rows (experiment only).

Usage: python3 tools/decision_ab.py --root WORKTREE --family ID --decision-url URL [--decision-url URL ...]
           [--min-confidence X ...] [--seeds 3] [--first-seed 1] [--workers 8] [--out FILE.json]

The skill is copied the way the factory's dev eval copies it: only dev.jsonl and validation.jsonl come over from
evals/, the copy's dev.jsonl holds the dev rows followed by the validation rows, and the copy gets an empty held-out
file because the loader wants one. The worktree is never written. Then the distilled arm runs once and the hybrid arm
once per (decision URL, min confidence) pair, on the same cases, seeds, student and sampling, with the checker and
renderer in the sandbox. --min-confidence defaults to 0 (every decision answer applies).

One row per arm: trials, failures, failing trials whose grade log names a decision field, and for each decision
field the share of trials whose final output has the case's expected value at that field (only cases whose expected
object has the field). --out writes the same as JSON with the per-trial records. There is no split option.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from p90.decision import DecisionBackend, decision_fields  # noqa: E402
from p90.factory.author import student_model, student_url  # noqa: E402
from p90.factory.sandbox import sandbox_executor  # noqa: E402
from p90.runner import evaluate_skill  # noqa: E402
from p90.schema import load_jsonl, load_skill  # noqa: E402

COPIED_EVALS = ("dev.jsonl", "validation.jsonl")  # the only eval files read from the worktree
SKIPPED = {"gen", "__pycache__"}


def _copy_ignore(evals_dir: Path):
    """copytree ignore: the eval folder keeps only COPIED_EVALS; gen and caches are dropped everywhere."""
    def ignore(directory: str, names: list[str]) -> set[str]:
        if Path(directory) == evals_dir:
            return {name for name in names if name not in COPIED_EVALS}
        return {name for name in names if name in SKIPPED}
    return ignore


def copy_skill(root: Path, family_id: str, tmp: Path) -> Path:
    """Copy skills/<family_id> from `root` into `tmp`, laid out for a dev eval; returns the copy's skill dir."""
    source = root / "skills" / family_id
    skill = tmp / "skills" / family_id
    shutil.copytree(source, skill, ignore=_copy_ignore(source / "evals"))
    evals = skill / "evals"
    evals.mkdir(exist_ok=True)
    lines = [line for name in COPIED_EVALS if (evals / name).is_file()
             for line in (evals / name).read_text(encoding="utf-8").splitlines() if line.strip()]
    (evals / "dev.jsonl").write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    (evals / "heldout.jsonl").write_text("", encoding="utf-8")  # in the copy only; the dev split never reads it
    return skill


def _names_field(log: str, fields: list[str]) -> bool:
    return any(re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", log) for name in fields)


def _value_at(output: str, name: str) -> tuple[bool, Any]:
    try:
        obj = json.loads(output.strip())
    except (ValueError, RecursionError):
        return False, None
    if not isinstance(obj, dict) or name not in obj:
        return False, None
    return True, obj[name]


def arm_summary(arm: str, decision_url: str | None, fields: list[str], cases: list[dict], result: dict,
                min_confidence: float | None = None) -> dict:
    """The table row of one arm, with its per-trial records."""
    by_id = {str(case["id"]): case for case in cases}
    trials = result["trials"]
    failing = [t for t in trials if not t["grade_passed"]]
    accuracy: dict[str, dict] = {}
    for name in fields:
        match = total = 0
        for trial in trials:
            expected = by_id.get(trial["case_id"], {}).get("expected")
            if not isinstance(expected, dict) or name not in expected:
                continue
            total += 1
            found, value = _value_at(trial["final_output"], name)
            match += int(found and value == expected[name] and type(value) is type(expected[name]))
        accuracy[name] = {"match": match, "total": total, "share": round(match / total, 4) if total else None}
    return {
        "arm": arm,
        "decision_url": decision_url,
        "min_confidence": min_confidence,
        "decision_fields": fields,
        "trials": len(trials),
        "failures": len(failing),
        "failures_naming_decision_field": sum(1 for t in failing if _names_field(t["grade_log"], fields)),
        "field_accuracy": accuracy,
        "summary": result["summary"],
        "records": trials,
    }


def _accuracy_text(accuracy: dict[str, dict]) -> str:
    if not accuracy:
        return "-"
    parts = []
    for name, acc in accuracy.items():
        share = "n/a" if acc["share"] is None else f"{acc['share']:.2f}"
        parts.append(f"{name}={share} ({acc['match']}/{acc['total']})")
    return ", ".join(parts)


def render_table(arms: list[dict]) -> str:
    header = ("arm", "decision fields", "trials", "failures", "fail names field", "field accuracy")
    rows = [header] + [
        (a["arm"], ",".join(a["decision_fields"]) or "-", str(a["trials"]), str(a["failures"]),
         str(a["failures_naming_decision_field"]), _accuracy_text(a["field_accuracy"]))
        for a in arms
    ]
    widths = [max(len(row[i]) for row in rows) for i in range(len(header) - 1)]
    return "\n".join("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row[:-1])) + "  " + row[-1]
                     for row in rows)


def run(root: Path, family_id: str, decision_urls: list[str], *, seeds: int, first_seed: int, workers: int,
        min_confidences: list[float] | None = None, sandbox=None, model: str | None = None) -> dict:
    """Run the distilled arm and one hybrid arm per (decision URL, min confidence) on a copy of the family's skill."""
    min_confidences = min_confidences or [0.0]
    model = model or student_model()
    executor = sandbox_executor(sandbox)
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        skill = copy_skill(root, family_id, tmp)
        spec = load_skill(family_id, tmp)
        cases = load_jsonl(skill / "evals" / "dev.jsonl")
        fields = list(decision_fields(spec.manifest.get("output_schema")))
        common = dict(split="dev", seeds=seeds, model=model, backend_name="openai", first_seed=first_seed,
                      base_url=student_url(), workers=workers, verbose=False, root=tmp, executor=executor)
        arms = [arm_summary("distilled", None, fields, cases, evaluate_skill(family_id, mode="distilled", **common))]
        for url in decision_urls:
            for floor in min_confidences:
                result = evaluate_skill(family_id, mode="hybrid", decision=DecisionBackend(url),
                                        decision_min_confidence=floor, **common)
                arms.append(arm_summary(f"hybrid {url} min_conf={floor:g}", url, fields, cases, result, floor))
    return {"family_id": family_id, "model": model, "seeds": seeds, "first_seed": first_seed,
            "cases": len(cases), "decision_fields": fields, "arms": arms}


def main(argv: list[str] | None = None, *, sandbox=None) -> int:
    ap = argparse.ArgumentParser(description="Decision-model A/B on one family's dev and validation rows.")
    ap.add_argument("--root", required=True, help="Worktree holding skills/<family>")
    ap.add_argument("--family", required=True)
    ap.add_argument("--decision-url", action="append", required=True, dest="decision_urls")
    ap.add_argument("--min-confidence", type=float, action="append", default=None, dest="min_confidences",
                    help="Apply a decision answer only at or above this confidence; repeat for more hybrid arms")
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=None, help="Write the table and per-trial records as JSON here")
    args = ap.parse_args(argv)
    if args.seeds < 1 or args.first_seed < 1 or args.workers < 1:
        ap.error("--seeds, --first-seed and --workers must be >= 1")
    if any(not 0.0 <= floor <= 1.0 for floor in args.min_confidences or []):
        ap.error("--min-confidence must be between 0 and 1")
    root = Path(args.root).resolve()
    if not (root / "skills" / args.family / "manifest.json").is_file():
        ap.error(f"no skills/{args.family}/manifest.json under {root}")
    report = run(root, args.family, args.decision_urls, seeds=args.seeds, first_seed=args.first_seed,
                 workers=args.workers, min_confidences=args.min_confidences, sandbox=sandbox)
    print(f"{report['family_id']}: {report['cases']} cases x {report['seeds']} seeds, student {report['model']}")
    print(render_table(report["arms"]))
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
