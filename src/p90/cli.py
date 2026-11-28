"""Command-line interface for Project 90 (`p90`)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from p90.backends import LocalBackend
from p90.catalog import (
    CERTIFICATION_DISCLAIMER,
    DEFAULT_REMOTE_CATALOG_URL,
    build_catalog,
    evaluate_certification,
    fetch_remote_catalog,
    report_to_dict,
    search_catalog,
    stamp_site_assets,
    sync_readme_counts,
)
from p90.climb import run_bare_baseline, run_climb
from p90.families_climb import distill_family_skill, materialize_family_skill
from p90.runner import evaluate_skill, save_result
from p90.schema import MAX_TOASTER_PARAMS_B, discover_skills, load_skill, repo_root, validate_repo
from p90.scoreboard import render_scoreboard
from p90.security import scan_path

DEFAULT_MODEL = "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"


def _cmd_list(args: argparse.Namespace) -> int:
    root = repo_root()
    catalog = build_catalog(root)
    items = catalog["skills"]
    if args.domain:
        items = [x for x in items if x["domain"] == args.domain]
    if args.fulfilled_only:
        items = [x for x in items if x["p90_certified"]]

    print(f"{'TASK ID':26s} {'DOMAIN':16s} {'STATUS':10s} {'FULFILLED BY'}")
    print("-" * 80)
    for item in items:
        fb = item.get("skill_path") or item.get("external_repo") or "-"
        print(f"{item['id']:26s} {item['domain']:16s} {item['status']:10s} {fb}")
    st = catalog["stats"]
    print(
        f"\nTotal: {st['total_tasks']} canonical tasks across {st['domains_count']} domains | "
        f"{st['tasks_fulfilled']} fulfilled by {st['certified_skills']} P90 Certified monorepo skill(s)."
    )
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    targets = [Path(p) for p in args.paths] if args.paths else [repo_root() / "skills", repo_root() / "skill"]
    reports = [scan_path(t, strict=args.strict) for t in targets]
    all_passed = all(r.passed for r in reports)

    if args.json:
        print(json.dumps({"passed": all_passed, "reports": [r.to_dict() for r in reports]}, ensure_ascii=False, indent=2))
        return 0 if all_passed else 1

    for rep in reports:
        status = "CLEAN" if rep.passed else "BLOCKED"
        print(f"[{status}] {rep.target} ({rep.files_scanned} files, {rep.total_bytes} bytes, {len(rep.findings)} findings)")
        for f in rep.findings:
            loc = f"{f.file}:{f.line}" if f.line else f.file
            print(f"  - [{f.severity} {f.code}] {loc}: {f.message}")

    return 0 if all_passed else 1


def _cmd_search(args: argparse.Namespace) -> int:
    if args.remote:
        catalog = fetch_remote_catalog(args.catalog_url)
    else:
        try:
            catalog = build_catalog(repo_root())
        except FileNotFoundError:
            catalog = fetch_remote_catalog(args.catalog_url)

    query = " ".join(args.query).strip()
    matches = search_catalog(
        catalog,
        query,
        certified_only=args.certified_only,
        domain=args.domain,
        limit=args.limit,
    )

    if args.json:
        print(json.dumps({"query": query, "count": len(matches), "matches": matches}, ensure_ascii=False, indent=2))
        return 0

    if not matches:
        print(f"No P90 tasks matched {query!r}.")
        print("NEXT: Not yet covered in P90 scope. Propose the task in registry/tasks.json and distill a <=3B skill.")
        return 0

    print(f"P90 Search results for {query!r} ({len(matches)} match(es)):\n")
    for m in matches:
        badge = "P90 CERTIFIED [SECURITY SCANNED · MONOREPO]" if m["p90_certified"] else f"{m['status'].upper()}"
        print(f"  * {m['id']}  [{badge}]  ({m['domain']})")
        print(f"    Title: {m['title']}")
        print(f"    Scope: {m['scope']}")
        ev = m.get("evidence")
        if ev:
            print(
                f"    Proof: {ev['bare_passed']}/{ev['bare_total']} bare -> "
                f"{ev['distilled_passed']}/{ev['distilled_total']} distilled "
                f"({ev['distilled_failures']} failures, {ev['short_model']}, {ev['avg_latency_ms']:.0f}ms)"
            )
        if m.get("skill_path"):
            print(f"    Skill: {m['skill_path']} (fulfills `{m['id']}`)")
        elif m.get("external_repo"):
            print(f"    Repo:  {m['external_repo']}")
        print()

    certified_hits = [m for m in matches if m["p90_certified"]]
    if certified_hits:
        top = certified_hits[0]
        print(
            f"SCOPE CHECK: Already fulfilled by P90 Certified skill `{top['fulfilled_by_skill']}` "
            f"({top['skill_path']}). Reuse or improve it via PR instead of duplicating."
        )
    else:
        print("SCOPE CHECK: Task is OPEN (not yet fulfilled by a P90 Certified skill). Ready to distill.")
    return 0


def _cmd_certify(args: argparse.Namespace) -> int:
    root = repo_root()
    report = evaluate_certification(args.skill, root, official=not args.third_party)

    if args.json:
        print(json.dumps(report_to_dict(report), ensure_ascii=False, indent=2))
        return 0 if report.certified else 2

    status = "P90 CERTIFIED (STAGE 1 SECURITY + STAGE 2 0-FAIL <= 3B)" if report.certified else "NOT CERTIFIED"
    print(f"Skill:    {report.skill_id}")
    print(f"Fulfills: {', '.join(report.fulfills)}")
    print(f"Stage 1:  {'SECURITY SCAN CLEAN' if report.security_passed else f'SECURITY BLOCKED ({report.security_findings_count} findings)'}")
    print(f"Result:   {status}")
    print(f"Origin:   {report.safety_note}")
    if report.model:
        print(f"Student:  {report.model} ({report.parameter_count_b}B, {report.disk_size_gb} GB)")
    if report.bare_total is not None and report.distilled_total is not None:
        print(
            f"A/B:      bare {report.bare_passed}/{report.bare_total} ({report.bare_pass_rate:.1f}%) -> "
            f"distilled {report.distilled_passed}/{report.distilled_total} ({report.distilled_pass_rate:.1f}%), "
            f"failures={report.distilled_failures}, delta={report.delta_pp:+.1f} pp"
        )
    if report.certified:
        print("\nBadge Markdown:")
        print(f"  {report.badge_markdown}")
        print(f"\nNote: {CERTIFICATION_DISCLAIMER}")
        if args.write_cert:
            out = root / "results" / report.skill_id / "p90-cert.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(report_to_dict(report), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"\nWrote certification record: {out}")
        return 0

    print("\nFailed P90 Certification Gates:")
    for reason in report.reasons:
        print(f"  - {reason}")
    return 2


def _cmd_build_site(args: argparse.Namespace) -> int:
    root = repo_root()
    catalog = build_catalog(root)
    site_dir = Path(args.out_dir) if args.out_dir else (root / "site")
    site_dir.mkdir(parents=True, exist_ok=True)
    out_json = site_dir / "catalog.json"
    out_json.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stamp_site_assets(root, site_dir, catalog)
    st = catalog["stats"]
    print(
        f"Wrote {out_json} ({st['tasks_fulfilled']}/{st['total_tasks']} tasks fulfilled by "
        f"{st['certified_skills']} P90 Certified monorepo skill(s) across {st['domains_count']} domains)."
    )
    return 0


def _cmd_verify(_args: argparse.Namespace) -> int:
    root = repo_root()
    # Stage 1: Hardened security scan runs BEFORE any validation passes
    sec_skills = scan_path(root / "skills", strict=True)
    sec_meta = scan_path(root / "skill", strict=True)
    errors = validate_repo(root)
    for rep in (sec_skills, sec_meta):
        if not rep.passed:
            for f in rep.findings:
                errors.append(f"SECURITY [{f.severity} {f.code}] {f.file}:{f.line or '-'}: {f.message}")

    if errors:
        print("VERIFY FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1
    skills = discover_skills(root)
    certified = [s for s in skills if evaluate_certification(s, root, official=True).certified]
    print(
        f"VERIFY OK: security scan clean, {len(skills)} monorepo skill(s) validated ({', '.join(skills)}), "
        f"{len(certified)} P90 Certified, toaster ceiling <= {MAX_TOASTER_PARAMS_B}B."
    )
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
    # Stage 1 Security Gate: refuse to execute any skill script that fails hardened static/AST scan!
    skill_dir = root / "skills" / args.skill
    sec = scan_path(skill_dir, strict=True)
    if not sec.passed:
        print(f"REFUSING TO RUN EVAL: skills/{args.skill} failed Stage 1 security scan ({len(sec.findings)} findings):")
        for f in sec.findings:
            print(f"  - [{f.severity} {f.code}] {f.file}:{f.line or '-'}: {f.message}")
        return 3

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
        sync_readme_counts(root)
        print(f"Wrote {out}")
    else:
        print(md, end="")
    return 0


def _cmd_family_skill(args: argparse.Namespace) -> int:
    out_dir = materialize_family_skill(
        args.family,
        out_dir=args.out_dir,
        overwrite_skill_md=args.overwrite_skill_md,
    )
    print(f"Materialized public-only family skill directory: {out_dir}")
    return 0


def _cmd_distill(args: argparse.Namespace) -> int:
    rec = distill_family_skill(
        args.family,
        teacher_spec=args.teacher,
        out_dir=args.out_dir,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        timeout=args.timeout,
    )
    print(
        f"Distilled {rec['family_id']} SKILL.md ({rec['lines']} lines) via {rec['teacher_model']} "
        f"[prompt={rec['prompt_sha256'][:12]} out={rec['output_sha256'][:12]} leaked={rec['leaked_think']}]"
    )
    print(f"Path: {rec['skill_md_path']}")
    return 0


def _cmd_climb(args: argparse.Namespace) -> int:
    target = args.skill
    if args.family:
        target = str(materialize_family_skill(args.family, out_dir=args.family_skill_dir))
    elif not target:
        raise SystemExit("p90 climb requires either <skill> or --family <family-id>")

    if args.bare_only:
        wd = args.workdir or str(Path("runs") / "climb-families" / (args.family or Path(target).name) / "bare")
        bare = run_bare_baseline(
            target,
            endpoint=args.endpoint,
            model=args.model,
            slots=args.slots,
            seeds=args.seeds,
            workdir=wd,
            think=args.think,
            gguf_sha256=args.gguf_sha256,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            timeout=args.timeout,
        )
        print(
            f"BARE [{bare['skill_id']}]: failures={bare['dev_failures']}/{bare['dev_trials']} "
            f"wall={bare['wall_s']:.2f}s tasks/min={bare['tasks_per_min']:.1f} mean_tok_s={bare['mean_tok_s']:.1f} "
            f"(endpoint={bare['endpoint']} -np={bare['server_np']})"
        )
        return 0 if bare["dev_failures"] == 0 else 2

    summary = run_climb(
        target,
        endpoint=args.endpoint,
        model=args.model,
        slots=args.slots,
        seeds=args.seeds,
        max_iters=args.max_iters,
        plateau=args.plateau,
        budget_minutes=args.budget_minutes,
        teacher=args.teacher,
        workdir=args.workdir,
        think=args.think,
        apply=args.apply,
        code_only_probe=args.code_only_probe,
        gguf_sha256=args.gguf_sha256,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        max_attempts=args.max_attempts,
        teacher_max_tokens=args.teacher_max_tokens,
        candidates=args.candidates,
        early_stop=args.early_stop,
        prefix_warmup=args.prefix_warmup,
        timeout=args.timeout,
        quiet=args.quiet,
    )
    if summary.get("stop_reason") in {"dev_clean", "code_only_pass"}:
        return 0
    return 2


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
        f"# P90 skill-distill handoff: {args.skill}\n\n"
        f"- Student model: `{args.model}` (<= {MAX_TOASTER_PARAMS_B}B toaster cap)\n"
        f"- Skill folder: `skills/{args.skill}/`\n"
        f"- Dev cases: `skills/{args.skill}/evals/dev.jsonl`\n"
        f"- Blind held-out cases: `skills/{args.skill}/evals/heldout.jsonl`\n\n"
        "## Next commands\n\n"
        "```sh\n"
        f"# 0. Confirm no existing P90 Certified skill already covers this scope\n"
        f"PYTHONPATH=src python3 -m p90 search {args.skill}\n\n"
        f"# 1. Stage 1 security scan (must pass BEFORE any eval runs)\n"
        f"PYTHONPATH=src python3 -m p90 scan --strict skills/{args.skill}\n\n"
        f"# 2. Measure bare baseline & iterate on dev until 0 failures\n"
        f"PYTHONPATH=src python3 -m p90 eval {args.skill} --mode both --split dev --seeds 3 --model {args.model}\n\n"
        f"# 3. Stage 2 blind held-out P vs NP certification gate (0 failures required)\n"
        f"PYTHONPATH=src python3 -m p90 eval {args.skill} --mode both --split heldout --seeds 3 --model {args.model} --save\n"
        f"PYTHONPATH=src python3 -m p90 certify {args.skill} --write-cert\n"
        "PYTHONPATH=src python3 -m p90 scoreboard --write\n"
        "PYTHONPATH=src python3 -m p90 build-site\n"
        "```\n",
        encoding="utf-8",
    )
    print(f"Initialized local distillation run directory: {run_dir} (gitignored)")
    print(f"See {handoff}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="p90", description="Project 90 toaster-class (<=3B) skill eval, security scan, search & certification CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List canonical 90%% tasks and fulfilled P90 Certified skills")
    p_list.add_argument("--domain", default=None)
    p_list.add_argument("--fulfilled-only", action="store_true")
    p_list.set_defaults(func=_cmd_list)

    p_scan = sub.add_parser("scan", help="Stage 1 hardened zero-execution security & evasion scan")
    p_scan.add_argument("paths", nargs="*", help="Skill directory or file paths (default: skills/ and skill/)")
    p_scan.add_argument("--strict", action="store_true", default=True, help="Fail on CRITICAL, HIGH, or MEDIUM findings")
    p_scan.add_argument("--json", action="store_true")
    p_scan.set_defaults(func=_cmd_scan)

    sub.add_parser("verify", help="Run Stage 1 security scan + validate manifests, toaster budgets, and splits").set_defaults(func=_cmd_verify)

    p_search = sub.add_parser("search", help="Search canonical P90 tasks & fulfilled skills before building a new one")
    p_search.add_argument("query", nargs="*", help="Task description or keywords")
    p_search.add_argument("--certified-only", action="store_true", help="Only return fulfilled P90 Certified tasks")
    p_search.add_argument("--domain", default=None, help="Filter by domain")
    p_search.add_argument("--limit", type=int, default=10)
    p_search.add_argument("--remote", action="store_true", help="Query published remote P90 catalog.json")
    p_search.add_argument("--catalog-url", default=DEFAULT_REMOTE_CATALOG_URL)
    p_search.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p_search.set_defaults(func=_cmd_search)

    p_cert = sub.add_parser("certify", help="Verify Stage 1 security scan + Stage 2 P90 0-failure <=3B bar")
    p_cert.add_argument("skill", help="Skill folder name under skills/")
    p_cert.add_argument("--third-party", action="store_true", help="Mark certification receipt as external/third-party")
    p_cert.add_argument("--write-cert", action="store_true", help="Write results/<skill>/p90-cert.json on pass")
    p_cert.add_argument("--json", action="store_true")
    p_cert.set_defaults(func=_cmd_certify)

    p_site = sub.add_parser("build-site", help="Regenerate site/catalog.json for dbaney.com/p90 and GitHub Pages")
    p_site.add_argument("--out-dir", default=None)
    p_site.set_defaults(func=_cmd_build_site)

    p_chk = sub.add_parser("check-model", help="Verify local <=3B student model responds and fits toaster ceiling")
    p_chk.add_argument("--model", default=DEFAULT_MODEL)
    p_chk.add_argument("--backend", default="ollama", choices=["ollama", "openai"])
    p_chk.add_argument("--base-url", default=None)
    p_chk.add_argument("--think", default="auto", choices=["auto", "true", "false"])
    p_chk.set_defaults(func=_cmd_check_model)

    p_ev = sub.add_parser("eval", help="Run Stage 1 security check then bare and/or distilled eval on a skill")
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

    p_fs = sub.add_parser(
        "family-skill",
        help="Materialize a public-only climb skill directory for a standards family",
    )
    p_fs.add_argument("family", help="Family id from registry/families.json")
    p_fs.add_argument("--out-dir", default=None, help="Output skill directory (default: runs/climb-families/<family>/skill)")
    p_fs.add_argument("--overwrite-skill-md", action="store_true", help="Reset SKILL.md placeholder")
    p_fs.set_defaults(func=_cmd_family_skill)

    p_dist = sub.add_parser(
        "distill",
        help="Distill a starting SKILL.md (<=120 lines) for a standards family using an OpenAI-compatible teacher",
    )
    p_dist.add_argument("--family", required=True, help="Family id from registry/families.json")
    p_dist.add_argument("--teacher", required=True, help="Teacher endpoint: openai:http://HOST:PORT[:model]")
    p_dist.add_argument("--out-dir", default=None, help="Output skill directory (default: runs/climb-families/<family>/skill)")
    p_dist.add_argument("--max-tokens", type=int, default=1200)
    p_dist.add_argument("--temperature", type=float, default=0.2)
    p_dist.add_argument("--timeout", type=float, default=180.0)
    p_dist.set_defaults(func=_cmd_distill)

    p_cl = sub.add_parser(
        "climb",
        help="Closed dev hill-climb loop for skills, tools, and deterministic scripts to 0 dev failures",
    )
    p_cl.add_argument("skill", nargs="?", default=None, help="Skill id under skills/ or path to a skill directory")
    p_cl.add_argument("--family", default=None, help="Standards family id (materializes public-only skill dir under runs/climb-families/<id>/skill/)")
    p_cl.add_argument("--family-skill-dir", default=None, help="Override materialized family skill dir")
    p_cl.add_argument("--endpoint", required=True, help="OpenAI-compatible student endpoint (e.g. http://127.0.0.1:8090)")
    p_cl.add_argument("--model", default=None, help="Student model name (default: queried from endpoint /props or /v1/models)")
    p_cl.add_argument("--slots", type=int, default=None, help="Concurrent slots (default: queried from /props or /slots, else 1)")
    p_cl.add_argument("--seeds", type=int, default=3, help="Number of consecutive seeds (1..N) per dev case")
    p_cl.add_argument("--max-iters", type=int, default=10, help="Maximum candidate edit iterations")
    p_cl.add_argument("--plateau", type=int, default=3, help="Stop after K consecutive rejected edits")
    p_cl.add_argument("--budget-minutes", type=float, default=60.0, help="Wall-clock time budget in minutes")
    p_cl.add_argument(
        "--teacher",
        default="none",
        help="Teacher backend: openai:http://HOST:PORT[:model] | scripted:<path.jsonl> | none",
    )
    p_cl.add_argument("--teacher-max-tokens", type=int, default=1200, help="Max output tokens for OpenAITeacher")
    p_cl.add_argument("--candidates", type=int, default=2, help="Parallel candidate edits per iteration (default: 2)")
    p_cl.add_argument(
        "--early-stop",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Reject candidates early on regression or inability to beat baseline (default: on)",
    )
    p_cl.add_argument(
        "--prefix-warmup",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Send one warmup request per skill prefix for --cache-reuse (default: on)",
    )
    p_cl.add_argument("--workdir", default=None, help="Output directory (default: runs/climb/<skill>/<utc-ts>/)")
    p_cl.add_argument("--think", default="off", choices=["off", "on", "auto", "false", "true"], help="Thinking mode flag")
    p_cl.add_argument("--apply", action="store_true", help="Write accepted best version back into the skill dir")
    p_cl.add_argument("--bare-only", action="store_true", help="Run bare baseline only (no skill, no FIX loop)")
    p_cl.add_argument(
        "--code-only-probe",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Probe manifest 'solver' with no LLM call before iteration 1 (default: on)",
    )
    p_cl.add_argument("--gguf-sha256", default=None, help="Explicit GGUF SHA-256 (otherwise hashed once from /props model_path)")
    p_cl.add_argument("--temperature", type=float, default=None, help="Sampling temperature override")
    p_cl.add_argument("--max-tokens", type=int, default=None, help="Max output tokens override")
    p_cl.add_argument("--max-attempts", type=int, default=None, help="Max runtime FIX attempts override")
    p_cl.add_argument("--timeout", type=float, default=180.0, help="Per-request HTTP timeout in seconds")
    p_cl.add_argument("--quiet", action="store_true")
    p_cl.set_defaults(func=_cmd_climb)

    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
