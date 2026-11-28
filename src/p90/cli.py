"""Command-line interface for Project 90 (`p90`)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from p90.backends import LocalBackend
from p90.runner import evaluate_skill, save_result
from p90.schema import MAX_TOASTER_PARAMS_B, discover_skills, load_skill, repo_root, validate_repo
from p90.scoreboard import render_scoreboard

DEFAULT_MODEL = "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"


def _cmd_list(_args: argparse.Namespace) -> int:
    root = repo_root()
    reg = json.loads((root / "registry" / "tasks.json").read_text(encoding="utf-8"))
    built = set(discover_skills(root))
    print(f"{'ID':24s} {'DOMAIN':14s} {'PRI':3s} {'STATUS':10s} {'SKILL'}")
    print("-" * 74)
    for task in reg.get("tasks", []):
        has_skill = "yes" if task["id"] in built else "-"
        print(f"{task['id']:24s} {task['domain']:14s} P{task['priority']:<2d} {task['status']:10s} {has_skill}")
    return 0


def _cmd_verify(_args: argparse.Namespace) -> int:
    root = repo_root()
    errors = validate_repo(root)
    if errors:
        print("VERIFY FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1
    skills = discover_skills(root)
    print(f"VERIFY OK: {len(skills)} skill(s) validated ({', '.join(skills)}), toaster ceiling <= {MAX_TOASTER_PARAMS_B}B.")
    return 0


def _cmd_check_model(args: argparse.Namespace) -> int:
    backend = LocalBackend(backend=args.backend, base_url=args.base_url)
    info = backend.inspect_model(args.model)
    resp = backend.chat(
        model=args.model,
        messages=[{"role": "user", "content": "Reply with OK only."}],
        seed=1,
        temperature=0.0,
        max_tokens=128,
        think=None if args.think == "auto" else (args.think == "true"),
    )
    print(f"Model:      {info.model}")
    print(f"Backend:    {info.backend} ({info.base_url})")
    print(f"Parameters: {info.parameter_count_b}B" if info.parameter_count_b else "Parameters: unknown")
    print(f"Disk size:  {info.disk_size_gb} GB" if info.disk_size_gb else "Disk size:  unknown")
    print(f"Quant:      {info.quantization or 'unknown'}")
    print(f"Reply:      {resp.content!r} ({resp.latency_ms:.0f} ms, {resp.tok_per_sec:.1f} tok/s)")
    if info.parameter_count_b is not None and info.parameter_count_b > MAX_TOASTER_PARAMS_B:
        print(f"TOASTER GATE: FAIL ({info.parameter_count_b}B > {MAX_TOASTER_PARAMS_B}B)")
        return 1
    print(f"TOASTER GATE: PASS (<= {MAX_TOASTER_PARAMS_B}B)")
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    root = repo_root()
    modes = ["bare", "distilled"] if args.mode == "both" else [args.mode]
    think_opt = None if args.think == "auto" else (args.think == "true")
    exit_code = 0

    for mode in modes:
        print(f"\n=== Evaluating {args.skill} | mode={mode} | split={args.split} | seeds={args.seeds} | model={args.model} ===")
        result = evaluate_skill(
            args.skill,
            mode=mode,
            split=args.split,
            seeds=args.seeds,
            model=args.model,
            backend_name=args.backend,
            base_url=args.base_url,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            max_attempts=args.max_attempts,
            think=think_opt,
            limit=args.limit,
            verbose=not args.quiet,
            root=root,
        )
        s = result["summary"]
        print(
            f"SUMMARY [{args.skill} / {mode} / {args.split}]: "
            f"{s['passed']}/{s['total']} ({s['pass_rate']:.1f}%), "
            f"failures={s['failures']}, avg_attempts={s['avg_attempts']}, "
            f"avg_latency={s['avg_latency_ms']:.0f}ms, median_tps={s['median_tok_per_sec']:.1f} tok/s"
        )
        if args.save:
            saved = save_result(result, root)
            print(f"Saved evidence: {saved}")
        if mode == "distilled" and not s["zero_failures"]:
            exit_code = 2

    return exit_code


def _cmd_scoreboard(args: argparse.Namespace) -> int:
    root = repo_root()
    md = render_scoreboard(root)
    if args.write:
        out = root / "docs" / "SCOREBOARD.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(f"Wrote {out}")
    else:
        print(md)
    return 0


def _cmd_distill_init(args: argparse.Namespace) -> int:
    root = repo_root()
    spec = load_skill(args.skill, root)
    run_dir = root / "runs" / args.skill
    run_dir.mkdir(parents=True, exist_ok=True)
    prompt_file = run_dir / "prompt.md"
    prompt_file.write_text(
        f"# Distillation Task: {spec.manifest['title']}\n\n"
        f"{spec.manifest['bare_prompt']}\n",
        encoding="utf-8",
    )
    handoff = run_dir / "DISTILL_PLAN.md"
    handoff.write_text(
        f"# skill-distill handoff: {args.skill}\n\n"
        f"- Student model: `{args.model}` (<= {MAX_TOASTER_PARAMS_B}B toaster cap)\n"
        f"- Skill folder: `skills/{args.skill}/`\n"
        f"- Dev cases: `skills/{args.skill}/evals/dev.jsonl`\n"
        f"- Blind held-out cases: `skills/{args.skill}/evals/heldout.jsonl`\n\n"
        "## Next commands\n\n"
        "```sh\n"
        f"# 1. Measure bare baseline on dev\n"
        f"PYTHONPATH=src python3 -m p90 eval {args.skill} --mode bare --split dev --seeds 3 --model {args.model}\n\n"
        f"# 2. Iterate on skills/{args.skill}/SKILL.md & scripts/check.py against dev until 0 failures\n"
        f"PYTHONPATH=src python3 -m p90 eval {args.skill} --mode distilled --split dev --seeds 3 --model {args.model}\n\n"
        f"# 3. Run blind held-out A/B promotion gate (must achieve 0 failures)\n"
        f"PYTHONPATH=src python3 -m p90 eval {args.skill} --mode both --split heldout --seeds 3 --model {args.model} --save\n"
        "PYTHONPATH=src python3 -m p90 scoreboard --write\n"
        "```\n",
        encoding="utf-8",
    )
    print(f"Initialized local distillation run directory: {run_dir} (gitignored)")
    print(f"See {handoff}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="p90", description="Project 90 toaster-class (<=3B) skill eval & distill CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List cataloged 90%% tasks and available skills").set_defaults(func=_cmd_list)
    sub.add_parser("verify", help="Validate manifests, SKILL.md budgets, and dev/heldout splits").set_defaults(func=_cmd_verify)

    p_chk = sub.add_parser("check-model", help="Verify local <=3B student model responds and fits toaster ceiling")
    p_chk.add_argument("--model", default=DEFAULT_MODEL)
    p_chk.add_argument("--backend", default="ollama", choices=["ollama", "openai"])
    p_chk.add_argument("--base-url", default=None)
    p_chk.add_argument("--think", default="auto", choices=["auto", "true", "false"])
    p_chk.set_defaults(func=_cmd_check_model)

    p_ev = sub.add_parser("eval", help="Run bare and/or distilled evaluation on a skill")
    p_ev.add_argument("skill", help="Skill folder name under skills/")
    p_ev.add_argument("--mode", default="both", choices=["bare", "distilled", "both"])
    p_ev.add_argument("--split", default="heldout", choices=["dev", "heldout"])
    p_ev.add_argument("--seeds", type=int, default=3)
    p_ev.add_argument("--model", default=DEFAULT_MODEL)
    p_ev.add_argument("--backend", default="ollama", choices=["ollama", "openai"])
    p_ev.add_argument("--base-url", default=None)
    p_ev.add_argument("--temperature", type=float, default=None)
    p_ev.add_argument("--max-tokens", type=int, default=None)
    p_ev.add_argument("--max-attempts", type=int, default=None)
    p_ev.add_argument("--think", default="auto", choices=["auto", "true", "false"])
    p_ev.add_argument("--limit", type=int, default=None)
    p_ev.add_argument("--save", action="store_true", help="Save JSON evidence under results/<skill>/")
    p_ev.add_argument("--quiet", action="store_true")
    p_ev.set_defaults(func=_cmd_eval)

    p_sb = sub.add_parser("scoreboard", help="Render docs/SCOREBOARD.md from checked-in results/")
    p_sb.add_argument("--write", action="store_true")
    p_sb.set_defaults(func=_cmd_scoreboard)

    p_di = sub.add_parser("distill-init", help="Initialize a private gitignored runs/<skill>/ distillation workspace")
    p_di.add_argument("skill")
    p_di.add_argument("--model", default=DEFAULT_MODEL)
    p_di.set_defaults(func=_cmd_distill_init)

    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
