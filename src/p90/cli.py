"""Command-line interface for Project 90 (`p90`)."""
from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import json
import os
import sys
from pathlib import Path

from p90 import attempts, frame
from p90.backends import LocalBackend
from p90.decision import DecisionBackend, decision_url
from p90.honesty import audit_skill_honesty
from p90.catalog import (
    CERTIFICATION_DISCLAIMER,
    DEFAULT_REMOTE_CATALOG_URL,
    CertificationReport,
    build_catalog,
    build_site,
    evaluate_certification,
    fetch_remote_catalog,
    load_fast_catalog,
    report_to_dict,
    search_catalog,
    short_student_name,
    sync_readme_counts,
)
from p90.desk import register_desk
from p90.factory.cli import register as register_factory
from p90.mcp_server import register_mcp
from p90.runner import evaluate_skill, save_result
from p90.schema import MAX_TOASTER_PARAMS_B, discover_skills, load_skill, repo_root, resolve_bare_output_schema, validate_repo
from p90.scoreboard import render_scoreboard
from p90.security import parallel_skill_map, scan_path, scan_skills_dir
from p90.training import export_training_jsonl
from p90.webhook import (
    DEFAULT_WEBHOOK_URL,
    VALID_STAGES,
    check_handle,
    check_secret_path,
    emit_webhook_event,
    invite_contributor,
    load_webhook_config,
    redact,
    resolve_config_path,
    revoke_contributor,
    save_contributor_config,
    send_join_heartbeat,
    validate_webhook_url,
)

DEFAULT_MODEL = "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"


def _emit(args: argparse.Namespace, **fields: object) -> None:
    """Send one live event when --webhook is set; report but never fail on a send problem."""
    if not getattr(args, "webhook", False):
        return
    payload = {
        "agent_id": args.agent_id,
        "model": args.teacher_model,
        "wave": args.wave,
        "group_id": args.group,
        **fields,
    }
    res = emit_webhook_event(payload)
    if not res.get("sent"):
        print(f"webhook not sent ({res.get('reason')}): {res.get('error', '')}".rstrip(": "), file=sys.stderr)


def _add_webhook_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--webhook", action="store_true", help="Emit live progress events to the P90 webhook")
    p.add_argument("--agent-id", default=None, help="Agent ID for webhook events")
    p.add_argument("--teacher-model", default=None, help="Teacher model identifier for webhook events")
    p.add_argument("--group", default=None, help="Group ID for webhook events")
    p.add_argument("--wave", default=None, help="Wave tag for webhook events")


def _cmd_list(args: argparse.Namespace) -> int:
    root = repo_root()
    catalog = load_fast_catalog(root)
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
    try:
        monorepo_skills = (repo_root() / "skills").resolve()
    except FileNotFoundError:
        monorepo_skills = None
    targets = [Path(p) for p in args.paths] if args.paths else [repo_root() / "skills", repo_root() / "skill"]
    reports = []
    for t in targets:
        is_collection = bool(args.collection) or (
            monorepo_skills is not None and not t.is_symlink() and t.resolve() == monorepo_skills
        )
        reports.append(scan_skills_dir(t, strict=args.strict) if is_collection else scan_path(t, strict=args.strict))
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


def _cmd_audit_honesty(args: argparse.Namespace) -> int:
    if args.max_cases is not None and args.max_cases < 2:
        print("Error: --max-cases must be >= 2", file=sys.stderr)
        return 2
    workers = getattr(args, "workers", 4)
    if workers < 1:
        print("Error: --workers must be >= 1", file=sys.stderr)
        return 2
    if args.shard_count < 1 or not 0 <= args.shard_index < args.shard_count:
        print("Error: require --shard-count >= 1 and 0 <= --shard-index < --shard-count", file=sys.stderr)
        return 2
    root = repo_root()
    targets = args.skills or discover_skills(root)
    if not targets:
        print("Error: no skills discovered", file=sys.stderr)
        return 1
    from p90 import audit_proof

    reused = audit_proof.reuse(root, args, targets)
    label = "audit-honesty"
    if args.shard_count > 1:
        targets = sorted(targets)[args.shard_index::args.shard_count]
        label += f" [shard {args.shard_index}/{args.shard_count}]"
    inherited = [sid for sid in targets if sid in reused]
    targets = [sid for sid in targets if sid not in reused]
    max_workers = min(workers, max(1, os.cpu_count() or 1), max(1, len(targets)))
    if max_workers <= 1 or len(targets) <= 1:
        reports = [audit_skill_honesty(sid, root, max_cases=args.max_cases, seed=args.seed) for sid in targets]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            reports = list(
                pool.map(
                    lambda sid: audit_skill_honesty(sid, root, max_cases=args.max_cases, seed=args.seed),
                    targets,
                )
            )
    all_passed = all(r.passed for r in reports)
    if all_passed and not inherited:
        audit_proof.produce(root, args, reports)
    if args.json:
        print(json.dumps({"passed": all_passed, "reports": [r.to_dict() for r in reports]}, ensure_ascii=False, indent=2))
        return 0 if all_passed else 1
    for rep in reports:
        mode_tag = "input-grounded" if rep.runtime_reads_input else "case-blind"
        print(f"[{'HONEST' if rep.passed else 'BLOCKED'} | {mode_tag}] {rep.skill_id} ({rep.cases_checked} cases [{rep.mode}], {rep.probes_run} probes, {len(rep.findings)} findings)")
        for f in rep.findings:
            loc = f"{f.file}:{f.line}" if f.line else f.file
            print(f"  - [{f.severity} {f.code}] {loc}: {f.message}")
            print(f"    FIX: {f.fix}")
    if inherited:
        print(f"Reused main audit for {len(inherited)} skills from {os.environ['P90_BASE_SHA']}: {', '.join(inherited)}")
    passed = sum(r.passed for r in reports) + len(inherited)
    counts = ""
    if audit_proof.enabled(args):
        counts = f" ({len(reports)} live, {len(inherited)} reused)"
    print(f"{label}: {passed}/{len(reports) + len(inherited)} skills honest{counts}")
    return 0 if all_passed else 1


def _cmd_search(args: argparse.Namespace) -> int:
    if args.remote:
        catalog = fetch_remote_catalog(args.catalog_url)
    else:
        try:
            catalog = load_fast_catalog(repo_root(), rebuild=getattr(args, "rebuild", False))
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


def _emit_certify(args: argparse.Namespace, report) -> None:
    common = {
        "student_model": short_student_name(report.model),
        "skill_id": report.skill_id,
        "passed": report.distilled_passed,
        "total": report.distilled_total,
        "failures": report.distilled_failures,
    }
    if report.certified:
        _emit(
            args,
            **common,
            stage="certified",
            status="done",
            fulfills_count=len(report.fulfills),
            note=f"Certified {report.skill_id} ({report.distilled_passed}/{report.distilled_total}, 0 fail)",
        )
    else:
        _emit(
            args,
            **common,
            stage="failed",
            status="failed",
            note=f"Not certified: {report.reasons[0] if report.reasons else 'gate failed'}",
        )


def _begin_attempt(root: Path, skill: str, command: str, model: str | None) -> tuple[bool, dict | None]:
    """(ok, start record) for RUBRIC.md item 10; prints the refusal when the run may not go ahead."""
    try:
        return True, attempts.begin(root, skill, command, model)
    except attempts.AttemptError as exc:
        print(f"REFUSING TO RUN {command.upper()}: {exc}", file=sys.stderr)
        return False, None


def _cmd_certify(args: argparse.Namespace) -> int:
    root = repo_root()
    ok, started = _begin_attempt(root, args.skill, "certify", None)
    if not ok:
        return 4
    try:
        report = evaluate_certification(args.skill, root, official=not args.third_party)
        honesty = audit_skill_honesty(args.skill, root)
    except Exception as exc:
        attempts.end(root, started, {"error": f"{type(exc).__name__}: {exc}"})
        raise
    if not honesty.passed:
        # A skill that fails the honesty audit never certifies, whatever its eval evidence says.
        blocking = [f for f in honesty.findings if f.blocking]
        reasons = [f"Honesty audit blocked: [{f.code}] {f.file}{f':{f.line}' if f.line else ''}: {f.message}" for f in blocking]
        report = dataclasses.replace(report, certified=False, badge_markdown="", reasons=[*reasons, *report.reasons])
    attempts.end(root, started, {
        "certified": report.certified,
        "model": report.model,
        "passed": report.distilled_passed,
        "total": report.distilled_total,
        "failures": report.distilled_failures,
    })
    _emit_certify(args, report)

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
    site_dir = Path(args.out_dir) if args.out_dir else (root / "site")
    catalog = build_site(root, out_dir=site_dir)
    out_json = site_dir / "catalog.json"
    out_status = site_dir / "status.json"
    st = catalog["stats"]
    print(
        f"Wrote {out_json} and {out_status} ({st['tasks_fulfilled']}/{st['total_tasks']} tasks fulfilled by "
        f"{st['certified_skills']} P90 Certified monorepo skill(s) across {st['domains_count']} domains)."
    )
    return 0


def _eval_verify_skill(args: tuple[str, Path]) -> tuple[str, CertificationReport]:
    skill, root = args
    return skill, evaluate_certification(skill, root, official=True)


def _cmd_verify(_args: argparse.Namespace) -> int:
    root = repo_root()
    # Stage 1: Hardened security scan runs BEFORE any validation passes
    sec_skills = scan_skills_dir(root / "skills", strict=True)
    sec_meta = scan_path(root / "skill", strict=True)
    errors = validate_repo(root)
    try:
        errors.extend(f"attempt budget (RUBRIC.md item 10): {e}" for e in attempts.budget_errors(root))
    except attempts.AttemptError as exc:
        errors.append(str(exc))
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
    reports = dict(parallel_skill_map([(skill, root) for skill in skills], _eval_verify_skill))
    certified = [skill for skill in skills if reports[skill].certified]
    stale = [skill for skill in skills if not reports[skill].certified and (root / "results" / skill / "p90-cert.json").is_file()]
    if stale:
        print("VERIFY FAILED: a committed P90 certificate no longer verifies (regenerate its blind evidence or remove the certificate):")
        for skill in stale:
            print(f"  - {skill}:")
            for reason in reports[skill].reasons:
                print(f"      {reason}")
        return 1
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
    if args.mode == "hybrid" and args.split == "heldout":
        print("REFUSING TO RUN EVAL: --mode hybrid is an experiment and never runs on the heldout split; use --split dev.")
        return 2
    if args.mode == "hybrid" and not args.decision_url:
        print("REFUSING TO RUN EVAL: --mode hybrid needs --decision-url.")
        return 2
    if args.mode in {"bare", "bare_schema"} and args.decision_url:
        print("REFUSING TO RUN EVAL: --decision-url applies only to modes that run the distilled skill.")
        return 2
    if args.mode != "hybrid" and args.decision_min_confidence is not None:
        print("REFUSING TO RUN EVAL: --decision-min-confidence applies only to --mode hybrid.")
        return 2
    if args.decision_min_confidence is not None and not 0.0 <= args.decision_min_confidence <= 1.0:
        print("REFUSING TO RUN EVAL: --decision-min-confidence must be between 0 and 1.")
        return 2
    root = repo_root()
    # Stage 1 Security Gate: refuse to execute any skill script that fails hardened static/AST scan!
    skill_dir = root / "skills" / args.skill
    sec = scan_path(skill_dir, strict=True)
    if not sec.passed:
        print(f"REFUSING TO RUN EVAL: skills/{args.skill} failed Stage 1 security scan ({len(sec.findings)} findings):")
        for f in sec.findings:
            print(f"  - [{f.severity} {f.code}] {f.file}:{f.line or '-'}: {f.message}")
        return 3

    if args.mode == "both":
        modes = ["bare", "distilled"]
    elif args.mode == "ablation":
        spec = load_skill(args.skill, root)
        has_schema = resolve_bare_output_schema(spec.manifest) is not None
        modes = ["bare", "bare_schema", "distilled"] if has_schema else ["bare", "distilled"]
    else:
        modes = [args.mode]
    args.decision_url = args.decision_url or decision_url()
    if ("distilled" in modes and not args.decision_url
            and load_skill(args.skill, root, require_files=False).manifest.get("decision_model")):
        print("REFUSING TO RUN EVAL: this skill needs a decision server: --decision-url or P90_DECISION_BASE_URL.")
        return 2
    think_opt = None if args.think == "auto" else (args.think == "true")
    stage = "dev_eval" if args.split == "dev" else "heldout_eval"
    student = short_student_name(args.model)
    started = None
    if args.split == "heldout":
        ok, started = _begin_attempt(root, args.skill, "eval", args.model)
        if not ok:
            return 4
    summaries: dict[str, dict] = {}
    try:
        exit_code = _run_eval_modes(args, root, modes, think_opt, stage, student, summaries)
    except BaseException as exc:
        attempts.end(root, started, {"modes": summaries, "error": f"{type(exc).__name__}: {exc}"})
        raise
    attempts.end(root, started, {"modes": summaries})
    return exit_code


def _run_eval_modes(args: argparse.Namespace, root: Path, modes: list[str], think_opt: bool | None,
                    stage: str, student: str, summaries: dict[str, dict]) -> int:
    exit_code = 0
    for mode in modes:
        _emit(
            args,
            student_model=student,
            skill_id=args.skill,
            stage=stage,
            status="working",
            note=f"Running {mode} {args.split} ({args.seeds} seeds)",
        )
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
            workers=args.workers,
            verbose=not args.quiet,
            root=root,
            decision=(DecisionBackend(args.decision_url)
                      if mode in {"distilled", "hybrid"} and args.decision_url else None),
            decision_min_confidence=args.decision_min_confidence or 0.0,
        )
        s = result["summary"]
        summaries[mode] = {k: s[k] for k in ("passed", "total", "failures")}
        print(
            f"SUMMARY [{args.skill} / {mode} / {args.split}]: "
            f"{s['passed']}/{s['total']} ({s['pass_rate']:.1f}%), "
            f"failures={s['failures']}, avg_attempts={s['avg_attempts']}, "
            f"avg_latency={s['avg_latency_ms']:.0f}ms, median_tps={s['median_tok_per_sec']:.1f} tok/s"
        )
        if args.save:
            saved = save_result(result, root)
            print(f"Saved evidence: {saved}")
        _emit(
            args,
            student_model=student,
            skill_id=args.skill,
            stage=stage,
            status="done" if s["zero_failures"] else "working",
            passed=s["passed"],
            total=s["total"],
            failures=s["failures"],
            note=f"{mode} {args.split}: {s['passed']}/{s['total']} ({s['failures']} fail)",
        )
        if mode in {"distilled", "hybrid"} and not s["zero_failures"]:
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


def _cmd_export_train(args: argparse.Namespace) -> int:
    root = repo_root()
    summary = export_training_jsonl(
        args.skills or None,
        Path(args.out),
        certified_only=bool(args.certified_only),
        root=root,
    )
    print(
        f"Exported {summary['records_total']} dev-only training record(s) across {summary['skills_count']} skill(s) "
        f"(sft+rlvr={summary['sft_ready_count']}, rlvr_only={summary['rlvr_only_count']}, heldout_excluded=True) -> {summary['out_path']}"
    )
    return 0


def _cmd_webhook_emit(args: argparse.Namespace) -> int:
    payload: dict[str, object] = {
        "stage": args.stage,
        "skill_id": args.skill,
        "group_id": args.group,
        "wave": args.wave,
        "status": args.status,
        "passed": args.passed,
        "total": args.total,
        "failures": args.failures,
        "fulfills_count": args.fulfills_count,
        "pr_url": args.pr_url,
        "note": args.note,
        "model": args.model,
        "student_model": args.student_model,
        "agent_id": args.agent_id,
        "agent_name": args.agent_name,
        "contributor_handle": args.handle,
    }
    res = emit_webhook_event(payload, config_path=Path(args.config) if args.config else None)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif res.get("sent"):
        print(f"Webhook emitted: stage={res.get('stage')} revision={res.get('revision')} -> {res.get('url')}")
    else:
        print(f"Webhook not sent ({res.get('reason')}): {res.get('error', '')}".rstrip(": "))
    return 1 if args.strict and not res.get("sent") else 0


def _read_join_token(args: argparse.Namespace) -> str:
    if args.token_file:
        return Path(args.token_file).expanduser().read_text(encoding="utf-8").strip()
    if args.token_stdin:
        return sys.stdin.readline().strip()
    return (os.environ.get("P90_JOIN_TOKEN") or "").strip()


def _scrub(text: str, token: str | None = None) -> str:
    """Redact the token and every argv value that could be one (see `_argv_values`)."""
    return redact(text, token, *_RedactingParser.argv_values)


def _cmd_join(args: argparse.Namespace) -> int:
    token = ""
    try:
        handle = check_handle(args.handle)
        validate_webhook_url(args.url)
        token = _read_join_token(args)
        if not token:
            print("MISSING TOKEN: pipe it with --token-stdin, pass --token-file PATH, or set P90_JOIN_TOKEN.", file=sys.stderr)
            return 2
        cfg_path = check_secret_path(resolve_config_path(Path(args.config) if args.config else None))
    except (OSError, ValueError) as exc:
        print(f"JOIN REFUSED: {_scrub(str(exc), token)}", file=sys.stderr)
        return 2
    hb = send_join_heartbeat(args.url, token, handle, args.display_name)
    if not hb["sent"]:
        print(_scrub(f"JOIN FAILED: the hub did not accept the heartbeat ({hb['error']}); nothing was saved.", token), file=sys.stderr)
        return 1
    try:
        saved = save_contributor_config(cfg_path, args.url, token, handle, args.display_name)
    except (OSError, ValueError) as exc:
        print(f"JOIN FAILED: could not save the config: {_scrub(str(exc), token)}", file=sys.stderr)
        return 1
    rev = _scrub(str(hb.get("revision")), token)
    print(f"JOINED Project 90 as @{handle}; config saved with mode 0600 at {saved} (revision {rev}).")
    return 0


def _cmd_claim(args: argparse.Namespace) -> int:
    payload = {
        "stage": "claimed",
        "status": "working",
        "skill_id": args.target if args.skill else None,
        "group_id": None if args.skill else args.target,
        "wave": args.wave,
        "agent_id": args.agent_id,
        "model": args.teacher_model,
        "note": args.note or f"Claimed {args.target}",
    }
    cfg_path = Path(args.config) if args.config else None
    res = emit_webhook_event(payload, config_path=cfg_path)
    try:
        token = (load_webhook_config(cfg_path) or {}).get("token")
    except (OSError, ValueError):
        token = None
    if args.json:
        print(redact(json.dumps(res, ensure_ascii=False, indent=2), token))
    elif res.get("sent"):
        print(redact(f"Claimed {args.target} (revision {res.get('revision')}).", token))
    else:
        msg = f"CLAIM NOT SENT ({res.get('reason')}): {res.get('error', '')}".rstrip(": ")
        print(redact(msg, token), file=sys.stderr)
    return 0 if res.get("sent") else 1


def _run_admin(args: argparse.Namespace, action) -> int:  # noqa: ANN001
    try:
        res = action()
    except PermissionError as exc:
        print(f"REFUSED: {_scrub(str(exc))}", file=sys.stderr)
        return 2
    except (OSError, ValueError, RuntimeError) as exc:
        # A handle check echoes its argument, which may be a token typed in the wrong place.
        print(f"FAILED: {_scrub(str(exc))}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    elif "token_file" in res:
        print(f"Invited @{res['handle']}. Their token is in {res['token_file']} (mode 0600).")
        print(f"Send that file privately; they run: p90 join --handle {res['handle']} --token-file <file>")
    else:
        print(f"Revoked @{res['handle']} at {res.get('revoked_utc') or 'an unreported time'}.")
    return 0


def _cmd_invite(args: argparse.Namespace) -> int:
    cfg = Path(args.config) if args.config else None
    out = Path(args.token_out) if args.token_out else None
    return _run_admin(args, lambda: invite_contributor(args.handle, display_name=args.display_name, config_path=cfg, token_out=out))


def _cmd_revoke(args: argparse.Namespace) -> int:
    cfg = Path(args.config) if args.config else None
    return _run_admin(args, lambda: revoke_contributor(args.handle, config_path=cfg))


class _RedactingParser(argparse.ArgumentParser):
    """Never echo raw argv values in usage errors: one of them may be a pasted token."""

    argv_values: tuple[str, ...] = ()
    command_names: frozenset[str] = frozenset()

    def error(self, message: str):  # noqa: ANN201
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: error: {redact(message, *self.argv_values)}\n")


def _argv_values(argv: list[str], keep: frozenset[str]) -> tuple[str, ...]:
    """Every argv form long enough to be a secret (8+ chars), longest first.

    Each item counts whole, plus the value after `=` (`--token-f=VALUE`) and the value glued to a
    short option (`-xVALUE`). Command and option names in `keep` stay readable.
    """
    out = set()
    for arg in argv:
        forms = [arg]
        if arg.startswith("-"):
            forms.append(arg.partition("=")[2])
            if not arg.startswith("--"):
                forms.append(arg[2:])
        out.update(f for f in forms if len(f) >= 8 and f not in keep)
    return tuple(sorted(out, key=len, reverse=True))


def _parser_words(parser: argparse.ArgumentParser) -> set[str]:
    """Command names and option strings of a parser and all its subparsers."""
    words: set[str] = set()
    for action in parser._actions:  # noqa: SLF001
        words.update(action.option_strings)
        if isinstance(action, argparse._SubParsersAction):  # noqa: SLF001
            for name, child in action.choices.items():
                words.add(name)
                words |= _parser_words(child)
    return words


def _cmd_fetch_photo(args: argparse.Namespace) -> int:
    from p90.media import fetch_wikimedia_photo

    attr = fetch_wikimedia_photo(args.query, Path(args.out), min_width=args.min_width, max_width=args.max_width)
    if args.json:
        print(json.dumps({
            "title": attr.title,
            "author": attr.author,
            "license": attr.license_name,
            "source_url": attr.description_url,
            "width": attr.width,
            "height": attr.height,
            "local_path": str(attr.local_path),
            "credits_path": str(attr.credits_path),
        }, ensure_ascii=False, indent=2))
    else:
        print(f"Downloaded: {attr.local_path} ({attr.width}x{attr.height})")
        print(f"License:    {attr.license_name} by {attr.author}")
        print(f"Credits:    {attr.credits_path}")
    return 0


def _cmd_render_poster(args: argparse.Namespace) -> int:
    from p90.media import (
        download_user_photo_url,
        fetch_wikimedia_photo,
        render_ascii_gif,
        render_poster_with_photo,
        render_portrait_ascii_svg,
    )

    out_path = Path(args.out)
    out_dir = out_path.resolve().parent
    photo_path = Path(args.photo) if args.photo else None
    if args.photo_url:
        photo_path = download_user_photo_url(args.photo_url, out_dir / "user_photo.jpg")
        print(f"Downloaded user photo URL -> {photo_path}", file=sys.stderr)
    elif args.fetch_photo:
        attr = fetch_wikimedia_photo(args.fetch_photo, out_dir / "source_photo.jpg")
        photo_path = attr.local_path
        print(f"Fetched Public Domain photo: {attr.title} ({attr.license_name}) -> {attr.local_path}", file=sys.stderr)

    if args.style == "portrait-ascii":
        if photo_path is None:
            raise SystemExit("portrait-ascii style requires --photo, --photo-url, or --fetch-photo")
        title = args.title or photo_path.stem.replace("_", " ").upper()
        svg = render_portrait_ascii_svg(photo_path, title=title, subtitle=args.subtitle or "")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(svg, encoding="utf-8")
        print(f"Wrote portrait ASCII poster SVG: {out_path} ({len(svg)} bytes)")
        if args.gif:
            gif_path = render_ascii_gif(photo_path, Path(args.gif), title=title)
            print(f"Wrote animated ASCII GIF: {gif_path} ({gif_path.stat().st_size} bytes)")
        return 0

    if not args.spec:
        raise SystemExit("--spec is required unless --style portrait-ascii is selected")
    spec_doc = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    svg = render_poster_with_photo(spec_doc, photo_path=photo_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote poster SVG: {out_path} ({len(svg)} bytes)")
    if args.gif and photo_path is not None:
        title = str((spec_doc.get("fields") or {}).get("title") or spec_doc.get("title") or "POSTER")
        gif_path = render_ascii_gif(photo_path, Path(args.gif), title=title)
        print(f"Wrote animated ASCII GIF: {gif_path} ({gif_path.stat().st_size} bytes)")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    """Run any P90 skill end-to-end on a real user prompt with structured failure respondability."""
    from p90.exec_run import execute_skill_run, format_run_outcome

    think_opt = None if args.think == "auto" else (args.think == "true")
    default_url = "http://127.0.0.1:8090" if args.backend == "openai" else "http://127.0.0.1:11434"
    outcome = execute_skill_run(
        args.skill,
        args.prompt,
        out_dir=Path(args.out),
        model=args.model,
        backend_name=args.backend,
        base_url=args.base_url or default_url,
        images=args.image or None,
        grill=bool(args.grill),
        max_attempts=args.max_attempts,
        temperature=args.temperature if args.temperature is not None else 0.0,
        max_tokens=args.max_tokens or 2048,
        think=think_opt,
    )
    if args.json:
        print(json.dumps(outcome, ensure_ascii=False, indent=2))
    else:
        print(format_run_outcome(outcome))
    return int(outcome["exit_code"])


def _cmd_build_cad(args: argparse.Namespace) -> int:
    from p90.cad import build_with_smoothstone

    spec_doc = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    res = build_with_smoothstone(spec_doc, Path(args.out_dir), request_text=args.request or "")
    print(res.log)
    if res.passed:
        print(f"STL:   {res.stl_path}")
        if res.views_png:
            print(f"Views: {res.views_png}")
        return 0
    return 1


def build_parser() -> argparse.ArgumentParser:
    ap = _RedactingParser(prog="p90", description="Project 90 toaster-class (<=3B) skill eval, security scan, search & certification CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List canonical 90%% tasks and fulfilled P90 Certified skills")
    p_list.add_argument("--domain", default=None)
    p_list.add_argument("--fulfilled-only", action="store_true")
    p_list.set_defaults(func=_cmd_list)

    p_scan = sub.add_parser("scan", help="Stage 1 hardened zero-execution security & evasion scan")
    p_scan.add_argument("paths", nargs="*", help="Skill directory or file paths (default: skills/ and skill/)")
    p_scan.add_argument("--strict", action="store_true", default=True, help="Fail on CRITICAL, HIGH, or MEDIUM findings")
    p_scan.add_argument("--collection", action="store_true", help="Scan target directory as a collection of skill folders")
    p_scan.add_argument("--json", action="store_true")
    p_scan.set_defaults(func=_cmd_scan)

    p_hon = sub.add_parser("audit-honesty", help="Scan skill scripts for eval-file access and probe renderers and checkers for honesty faults")
    p_hon.add_argument("skills", nargs="*", help="Skill IDs (default: all discovered skills)")
    p_hon.add_argument("--json", action="store_true")
    p_hon.add_argument("--max-cases", type=int, default=None, help="Audit a seeded sample of this many cases (>= 2)")
    p_hon.add_argument("--seed", type=int, default=None, help="Seed for deterministic sampling and probe tokens")
    p_hon.add_argument("--workers", type=int, default=4, help="Max concurrent skill workers (default: 4, order preserved)")
    p_hon.add_argument("--shard-index", type=int, default=0, help="Zero-based shard index")
    p_hon.add_argument("--shard-count", type=int, default=1, help="Number of shards")
    p_hon.set_defaults(func=_cmd_audit_honesty)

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
    _add_webhook_args(p_cert)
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
    p_ev.add_argument("--mode", default="both", choices=["bare", "bare_schema", "distilled", "hybrid", "both", "ablation"])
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
    p_ev.add_argument("--workers", type=int, default=1, help="Concurrent trial workers (dev split only; heldout requires 1)")
    p_ev.add_argument("--decision-url", default=None,
                      help="Decision model server for --mode hybrid, and for distilled runs of a skill with a "
                           "decision_model (default: P90_DECISION_BASE_URL)")
    p_ev.add_argument("--decision-min-confidence", type=float, default=None,
                      help="Hybrid only: apply a decision answer only at or above this confidence (default 0)")
    p_ev.add_argument("--save", action="store_true", help="Save JSON evidence under results/<skill>/")
    p_ev.add_argument("--quiet", action="store_true")
    _add_webhook_args(p_ev)
    p_ev.set_defaults(func=_cmd_eval)

    p_sb = sub.add_parser("scoreboard", help="Render docs/SCOREBOARD.md from checked-in results/")
    p_sb.add_argument("--write", action="store_true")
    p_sb.set_defaults(func=_cmd_scoreboard)

    p_di = sub.add_parser("distill-init", help="Initialize a private gitignored runs/<skill>/ distillation workspace")
    p_di.add_argument("skill")
    p_di.add_argument("--model", default=DEFAULT_MODEL)
    p_di.set_defaults(func=_cmd_distill_init)

    p_exp = sub.add_parser("export-train", help="Export dev-only SFT + RLVR JSONL training data (excludes heldout)")
    p_exp.add_argument("--skills", nargs="*", help="Specific skill IDs (default: all discovered skills)")
    p_exp.add_argument("--certified-only", action="store_true", help="Export only P90 Certified skills")
    p_exp.add_argument("--out", required=True, help="Output JSONL path")
    p_exp.set_defaults(func=_cmd_export_train)

    register_factory(sub)
    register_desk(sub)
    register_mcp(sub)

    p_we = sub.add_parser("webhook-emit", help="Send one live progress event to the P90 webhook")
    p_we.add_argument("--stage", required=True, choices=sorted(VALID_STAGES))
    p_we.add_argument("--skill", default=None)
    p_we.add_argument("--group", default=None)
    p_we.add_argument("--wave", default=None)
    p_we.add_argument("--status", default=None)
    p_we.add_argument("--passed", type=int, default=None)
    p_we.add_argument("--total", type=int, default=None)
    p_we.add_argument("--failures", type=int, default=None)
    p_we.add_argument("--fulfills-count", type=int, default=None)
    p_we.add_argument("--pr-url", default=None)
    p_we.add_argument("--note", default=None)
    p_we.add_argument("--model", default=None, help="Teacher model identifier")
    p_we.add_argument("--student-model", default=None)
    p_we.add_argument("--agent-id", default=None)
    p_we.add_argument("--agent-name", default=None)
    p_we.add_argument("--handle", default=None, help="Contributor GitHub handle")
    p_we.add_argument("--config", default=None, help="Config JSON path (default: P90_WEBHOOK_CONFIG or ~/.config/p90/agent-webhook.json)")
    p_we.add_argument("--strict", action="store_true", help="Exit 1 when the event is not sent")
    p_we.add_argument("--json", action="store_true")
    p_we.set_defaults(func=_cmd_webhook_emit)

    frame.register(sub)

    cfg_help = "Config JSON path (default: P90_WEBHOOK_CONFIG or ~/.config/p90/agent-webhook.json)"
    p_join = sub.add_parser("join", help="Join as a contributor: check the token with a live heartbeat, then save it 0600")
    p_join.add_argument("--handle", required=True, help="Your GitHub handle")
    src = p_join.add_mutually_exclusive_group()
    src.add_argument("--token-stdin", action="store_true", help="Read the contributor token from the first line of stdin")
    src.add_argument("--token-file", default=None, help="Read the contributor token from this file")
    p_join.add_argument("--display-name", default=None)
    p_join.add_argument("--url", default=DEFAULT_WEBHOOK_URL, help="Hub webhook URL")
    p_join.add_argument("--config", default=None, help=cfg_help)
    p_join.set_defaults(func=_cmd_join)

    p_claim = sub.add_parser("claim", help="Tell the live board you are working on a group or skill")
    p_claim.add_argument("target", help="Group ID, or a skill ID with --skill")
    p_claim.add_argument("--skill", action="store_true", help="TARGET is a skill ID, not a group ID")
    p_claim.add_argument("--wave", default=None)
    p_claim.add_argument("--agent-id", default=None)
    p_claim.add_argument("--teacher-model", default=None)
    p_claim.add_argument("--note", default=None)
    p_claim.add_argument("--config", default=None, help=cfg_help)
    p_claim.add_argument("--json", action="store_true")
    p_claim.set_defaults(func=_cmd_claim)

    p_inv = sub.add_parser("invite", help="Owner only: mint a contributor token and save it to a 0600 file")
    p_inv.add_argument("handle")
    p_inv.add_argument("--display-name", default=None)
    p_inv.add_argument("--token-out", default=None, help="Where to save the token (default: ~/.config/p90/invites/<handle>.token)")
    p_inv.add_argument("--config", default=None, help=cfg_help)
    p_inv.add_argument("--json", action="store_true")
    p_inv.set_defaults(func=_cmd_invite)

    p_rev = sub.add_parser("revoke", help="Owner only: revoke a contributor token")
    p_rev.add_argument("handle")
    p_rev.add_argument("--config", default=None, help=cfg_help)
    p_rev.add_argument("--json", action="store_true")
    p_rev.set_defaults(func=_cmd_revoke)

    p_fp = sub.add_parser("fetch-photo", help="Download a Public Domain / CC0 Wikimedia Commons photo and write credits.txt")
    p_fp.add_argument("query", help="Photo search query (e.g. 'Quercus alba white oak tree')")
    p_fp.add_argument("--out", required=True, help="Output image file path")
    p_fp.add_argument("--min-width", type=int, default=640)
    p_fp.add_argument("--max-width", type=int, default=1600)
    p_fp.add_argument("--json", action="store_true")
    p_fp.set_defaults(func=_cmd_fetch_photo)

    p_rp = sub.add_parser("render-poster", help="Render a poster SVG or animated ASCII GIF with an optional local, URL, or Public Domain photo")
    p_rp.add_argument("--spec", default=None, help="Path to poster JSON spec (optional for --style portrait-ascii)")
    p_rp.add_argument("--style", default="spec", choices=["spec", "portrait-ascii"], help="Render from JSON spec or directly as high-res portrait ASCII")
    p_rp.add_argument("--title", default=None, help="Headline for --style portrait-ascii")
    p_rp.add_argument("--subtitle", default="", help="Subtitle for --style portrait-ascii")
    p_rp.add_argument("--out", required=True, help="Output SVG path")
    p_rp.add_argument("--gif", default=None, help="Optional output animated ASCII GIF path")
    p_rp.add_argument("--photo", default=None, help="Optional local uploaded photo to embed or convert to ASCII")
    p_rp.add_argument("--photo-url", default=None, help="Optional direct photo URL shared by the user (any license)")
    p_rp.add_argument("--fetch-photo", default=None, help="Optional Wikimedia Commons query (Public Domain / CC0 only)")
    p_rp.set_defaults(func=_cmd_render_poster)

    p_run = sub.add_parser("run", help="Run a P90 skill on a real prompt using your local <=3B model and write real output files (.pptx, .xlsx, .docx, .svg, .html, .md)")
    p_run.add_argument("skill", help="Skill folder name under skills/")
    p_run.add_argument("prompt", help="Natural-language request for the skill")
    p_run.add_argument("--out", required=True, help="Output directory for generated files")
    p_run.add_argument("--image", action="append", default=[], help="Optional input image path(s)")
    p_run.add_argument("--model", default=DEFAULT_MODEL)
    p_run.add_argument("--backend", default="ollama", choices=["ollama", "openai"])
    p_run.add_argument("--base-url", default=None)
    p_run.add_argument("--temperature", type=float, default=None)
    p_run.add_argument("--max-tokens", type=int, default=None)
    p_run.add_argument("--max-attempts", type=int, default=None)
    p_run.add_argument("--grill", action="store_true", help="Run brief-clarifier-griller first and ask concrete questions if earned facts are missing")
    p_run.add_argument("--think", default="auto", choices=["auto", "true", "false"])
    p_run.add_argument("--json", action="store_true", help="Emit machine-readable structured outcome JSON for agent harnesses (OMP, OpenCode, Pi)")
    p_run.set_defaults(func=_cmd_run)

    p_bc = sub.add_parser("build-cad", help="Compile a validated Smoothstone CAD recipe spec JSON into STL + views.png via `stone`")
    p_bc.add_argument("--spec", required=True, help="Path to CAD recipe spec JSON")
    p_bc.add_argument("--out-dir", required=True, help="Output Smoothstone job directory")
    p_bc.add_argument("--request", default="", help="Optional original natural-language request")
    p_bc.set_defaults(func=_cmd_build_cad)

    ap.command_names = frozenset(_parser_words(ap))
    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    argv = sys.argv[1:] if argv is None else argv
    _RedactingParser.argv_values = _argv_values(argv, parser.command_names)
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
