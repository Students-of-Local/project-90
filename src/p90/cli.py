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
    build_site,
    evaluate_certification,
    fetch_remote_catalog,
    report_to_dict,
    search_catalog,
    sync_readme_counts,
)
from p90.catalog_v2 import (
    migrate_catalog,
    show_catalog_entry,
    validate_catalog_v2,
)
from p90.dist_configs import export_dist_configs, run_single_input
from p90.e2e import run_e2e
from p90.replicate import build_replication_package, replay_package
from p90.route_eval_gen import generate_routing_eval_sets
from p90.routing import BM25Router, build_catalog_index, load_catalog_index, run_route_eval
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


def _cmd_catalog_migrate(args: argparse.Namespace) -> int:
    root = repo_root()
    out_path = Path(args.out) if args.out else None
    doc = migrate_catalog(root, write=True, out_path=out_path)
    c = doc["counts"]
    target = out_path or (root / "registry" / "catalog.v2.json")
    print(
        f"Migrated catalog v2 -> {target} "
        f"({c['total_job_kinds']} job kinds across {c['domains']} domains: "
        f"{c['tested']} tested, {c['planned']} planned)."
    )
    if args.check_urls:
        errors = validate_catalog_v2(root, path=target, check_urls=True)
        if errors:
            print("URL/SCHEMA VALIDATION FAILED:")
            for e in errors[:20]:
                print(f"  - {e}")
            return 1
        print("Schema + standard URL resolution OK.")
    return 0


def _cmd_catalog_validate(args: argparse.Namespace) -> int:
    root = repo_root()
    target = Path(args.path) if args.path else None
    errors = validate_catalog_v2(root, path=target, check_urls=args.check_urls)
    if errors:
        print(f"CATALOG V2 VALIDATION FAILED ({len(errors)} error(s)):")
        for err in errors[:50]:
            print(f"  - {err}")
        return 1
    print("CATALOG V2 VALIDATION OK: all entries satisfy schemas/catalog-entry.v2.json.")
    return 0


def _cmd_catalog_show(args: argparse.Namespace) -> int:
    root = repo_root()
    target = Path(args.path) if args.path else None
    try:
        entry = show_catalog_entry(args.id, root, path=target)
    except KeyError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(entry, ensure_ascii=False, indent=2))
    return 0


def _cmd_catalog_index(args: argparse.Namespace) -> int:
    root = repo_root()
    stats = build_catalog_index(
        root,
        ctx_budget=args.ctx,
        endpoint=args.endpoint,
        write=True,
    )
    print(
        f"Wrote {stats['index_path']} ({stats['entries_count']} entries, {stats['bytes']} bytes, "
        f"{stats['tokens']} tokens via {stats['tokenizer']}). "
        f"Fits usable ctx ({stats['usable_ctx']}/{stats['assumed_ctx']}): {stats['fits_full_index']}. "
        f"Sharded into {stats['shards_count']} domain shards (max shard: {stats['max_shard_tokens']} tokens)."
    )
    return 0


def _cmd_catalog_export_configs(args: argparse.Namespace) -> int:
    root = repo_root()
    out_dir = Path(args.out_dir) if args.out_dir else None
    written = export_dist_configs(root, out_dir=out_dir)
    print(f"Exported {len(written)} runtime config file(s) under {out_dir or (root / 'dist-configs')}.")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    root = repo_root()
    input_path = Path(args.input)
    input_text = sys.stdin.read() if args.input == "-" else input_path.read_text(encoding="utf-8")
    gguf_path = Path(args.gguf_path) if args.gguf_path else None
    res = run_single_input(
        args.entry_id,
        input_text,
        endpoint=args.endpoint,
        gguf_path=gguf_path,
        skip_hash_check=args.skip_hash_check,
        include_sendback=args.include_sendback,
        max_attempts=args.max_attempts,
        root=root,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(res["output"])
        if not res["passed"]:
            print(f"CHECKER FAILED ({res['attempts']} attempt(s)): {res['diagnostics']}", file=sys.stderr)
    return 0 if res["passed"] else 2


def _cmd_route(args: argparse.Namespace) -> int:
    root = repo_root()
    entries = load_catalog_index(root)
    router = BM25Router(entries)
    query = " ".join(args.query).strip()
    res = router.route(query, k=args.k, threshold=args.threshold)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(f"Decision: {res['decision']} (top_score={res['top_score']}, threshold={res['threshold']})")
    for c in res["candidates"]:
        print(f"  - {c['id']:30s} [{c['status']:7s}] ({c['domain']}) score={c['score']} — {c['name']}")
    return 0


def _cmd_route_eval(args: argparse.Namespace) -> int:
    root = repo_root()
    if args.generate or not (root / "evals" / "routing" / "dev.jsonl").is_file():
        commit = generate_routing_eval_sets(root, in_catalog_per_split=args.in_catalog)
        print(
            f"Generated routing eval sets: dev={commit['dev_split']['total']} "
            f"(max 3-gram overlap={commit['dev_split']['max_3gram_overlap']}), "
            f"sealed={commit['counts']['total']} (sha256={commit['sha256'][:16]}...)"
        )
    result, saved = run_route_eval(
        root=root,
        endpoint=args.endpoint,
        k=args.k,
        verbose=not args.quiet,
        save=not args.no_save,
    )
    for split_name, sdata in result["splits"].items():
        print(f"\n=== Routing Eval ({split_name}, N={sdata['count']}) ===")
        for cond_name, cdata in sdata["conditions"].items():
            m = cdata["metrics"]
            print(
                f"  {cond_name:22s}: top1={m['top1_accuracy']:5.1f}% "
                f"in_cat={m['in_catalog_top1_accuracy']:5.1f}% "
                f"nm_prec={m['no_match_precision']:5.1f}% "
                f"nm_rec={m['no_match_recall']:5.1f}% "
                f"wrong_entry={m['wrong_entry_rate']:5.1f}%"
            )
    if saved:
        print(f"\nSaved routing eval result: {saved}")
    return 0


def _cmd_e2e(args: argparse.Namespace) -> int:
    root = repo_root()
    gguf_path = Path(args.gguf_path) if args.gguf_path else None
    args_file = Path(args.args_file).expanduser() if args.args_file else None
    pipeline = args.pipeline
    if pipeline is None:
        pipeline = "bare" if args.mode == "bare" else "code_plus_model"
    result, saved = run_e2e(
        args.entry_id,
        n=args.n,
        seeds=args.seeds,
        split=args.split,
        endpoint=args.endpoint,
        include_sendback=args.include_sendback,
        pipeline=pipeline,
        gguf_path=gguf_path,
        engine_override=args.engine,
        systemd_unit=args.systemd_unit,
        args_file=args_file,
        server_argv_actual=args.server_argv.split() if args.server_argv else None,
        concurrency=args.concurrency,
        allow_dirty=args.allow_dirty,
        max_attempts=args.max_attempts,
        verbose=not args.quiet,
        root=root,
        save=not args.no_save,
    )
    c = result["counts"]
    td = result["trial_design"]
    tp = result["throughput"]
    st = result["statistics"]
    cg = result["code_gate_metrics"]
    print(
        f"\nE2E SUMMARY [{args.entry_id} | split={args.split} ({result['evidence_status']}) | "
        f"pipeline={pipeline} | sendback={args.include_sendback} | conc={args.concurrency}]: "
        f"N={td['total_trials']} trials (K={td['total_unique_instances']} unique) | "
        f"pass={c['pass']} silent_wrong={c['silent_wrong']} abstain={c['abstain']} "
        f"format_error={c['format_error']} send_back_correct={c['send_back_correct']} "
        f"send_back_wrong={c['send_back_wrong']} tool_error={c.get('tool_error', 0)} | "
        f"CP95(K)={st['unique_instance_clopper_pearson_upper_95']} CP95(N)={st['per_trial_clopper_pearson_upper_95']} | "
        f"gate_fp={cg['gate_fired_on_complete_false_positives']}/{cg['complete_trials']} | "
        f"decode={tp['median_decode_tok_per_sec']} tok/s agg={tp['aggregate_tok_per_sec']} tok/s "
        f"wall={tp['wall_sec']}s"
    )
    if saved:
        print(f"Saved e2e result: {saved}")
    failures = c["silent_wrong"] + c["abstain"] + c["format_error"] + c["send_back_wrong"] + c.get("tool_error", 0)
    return 0 if failures == 0 else 2


def _cmd_replicate(args: argparse.Namespace) -> int:
    root = repo_root()
    if args.replay:
        pkg_path = Path(args.target)
        if not pkg_path.is_file():
            pkg_path = root / "replication" / args.target / "package.json"
        rep = replay_package(
            pkg_path,
            endpoint=args.endpoint,
            concurrency=args.concurrency,
            limit=args.limit,
            root=root,
        )
        print(
            f"REPLAY [{rep['cert_id']} | concurrency={rep['concurrency']} | {rep['backend_kind']}]: "
            f"replayed={rep['trials_replayed']} | "
            f"identical_outputs={rep['identical_outputs']}/{rep['trials_replayed']} ({rep['identical_output_rate']}%) | "
            f"checker_verdict_agreement={rep['verdict_agreements']}/{rep['trials_replayed']} ({rep['checker_verdict_agreement_rate']}%)"
        )
        if args.out:
            out_p = Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"Wrote replay diff: {out_p}")
        return 0 if rep["verdict_agreements"] == rep["trials_replayed"] else 2

    pkg, out_path = build_replication_package(args.target, root=root, write=True)
    print(
        f"Wrote replication package: {out_path} "
        f"(cert_id={pkg['cert_id']}, trials={pkg['trial_design']['total_trials']}, "
        f"CP95_UB={pkg['expected_clopper_pearson_upper_95']})"
    )
    print(f"Replay command: {pkg['replay_command']}")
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

    p_cat = sub.add_parser("catalog", help="Manage Project 90 agent-actionable catalog contract v2")
    cat_sub = p_cat.add_subparsers(dest="catalog_cmd", required=True)

    p_cm = cat_sub.add_parser("migrate", help="Generate registry/catalog.v2.json from tasks/domains/families")
    p_cm.add_argument("--out", default=None, help="Optional output path (default: registry/catalog.v2.json)")
    p_cm.add_argument("--check-urls", action="store_true", help="Also verify schema and standard URLs")
    p_cm.set_defaults(func=_cmd_catalog_migrate)

    p_cv = cat_sub.add_parser("validate", help="Validate registry/catalog.v2.json against schemas/catalog-entry.v2.json")
    p_cv.add_argument("--path", default=None, help="Optional catalog v2 JSON path")
    p_cv.add_argument("--check-urls", action="store_true", help="Verify non-null standard.url values resolve")
    p_cv.set_defaults(func=_cmd_catalog_validate)

    p_cs = cat_sub.add_parser("show", help="Print one catalog v2 entry by id")
    p_cs.add_argument("id", help="Catalog entry id")
    p_cs.add_argument("--path", default=None, help="Optional catalog v2 JSON path")
    p_cs.set_defaults(func=_cmd_catalog_show)

    p_ci = cat_sub.add_parser("index", help="Build compact registry/catalog-index.jsonl and measure LFM3-1.7B tokens")
    p_ci.add_argument("--ctx", type=int, default=8192, help="Assumed student context window (default: 8192)")
    p_ci.add_argument("--endpoint", default=None, help="Optional inference endpoint for /tokenize")
    p_ci.set_defaults(func=_cmd_catalog_index)

    p_ce = cat_sub.add_parser("export-configs", help="Generate dist-configs/<id>/ (Ollama, LM Studio, llama.cpp profiles)")
    p_ce.add_argument("--out-dir", default=None, help="Optional destination directory (default: dist-configs/)")
    p_ce.set_defaults(func=_cmd_catalog_export_configs)

    p_run = sub.add_parser("run", help="One-command verified execution of a certified catalog entry on an input file")
    p_run.add_argument("entry_id", help="Tested/certified catalog v2 entry id")
    p_run.add_argument("--input", required=True, help="Path to input file (or '-' for stdin)")
    p_run.add_argument("--endpoint", default=None, help="Local llama-server or Ollama endpoint URL")
    p_run.add_argument("--gguf-path", default=None, help="Explicit GGUF file path for SHA-256 verification")
    p_run.add_argument("--skip-hash-check", action="store_true", help="Skip local GGUF file hash check when using remote endpoint")
    p_run.add_argument("--include-sendback", action="store_true", help="Enable send-back contract for incomplete inputs")
    p_run.add_argument("--max-attempts", type=int, default=3)
    p_run.add_argument("--json", action="store_true", help="Print structured JSON result")
    p_run.set_defaults(func=_cmd_run)

    p_rt = sub.add_parser("route", help="Deterministic BM25 catalog router for <=3B models")
    p_rt.add_argument("query", nargs="+", help="Task description")
    p_rt.add_argument("-k", type=int, default=5, help="Top-k candidates to return (default: 5)")
    p_rt.add_argument("--threshold", type=float, default=None, help="Override no_match score threshold")
    p_rt.add_argument("--json", action="store_true", help="Output JSON")
    p_rt.set_defaults(func=_cmd_route)

    p_re = sub.add_parser("route-eval", help="Evaluate routing on dev + sealed splits across 3 conditions")
    p_re.add_argument("--endpoint", default=None, help="Existing LFM3-1.7B endpoint URL")
    p_re.add_argument("-k", type=int, default=5, help="Top-k retrieval depth (default: 5)")
    p_re.add_argument("--generate", action="store_true", help="Regenerate dev + sealed routing splits before eval")
    p_re.add_argument("--in-catalog", type=int, default=30, help="In-catalog queries per split when generating")
    p_re.add_argument("--no-save", action="store_true")
    p_re.add_argument("--quiet", action="store_true")
    p_re.set_defaults(func=_cmd_route_eval)

    p_e2e = sub.add_parser("e2e", help="Cold-start end-to-end verification driven solely by a catalog v2 entry")
    p_e2e.add_argument("entry_id", help="Tested catalog v2 entry id")
    p_e2e.add_argument("--n", type=int, default=100, help="Number of complete-instance trials when --seeds is not set (default: 100)")
    p_e2e.add_argument("--seeds", type=int, default=None, help="Run SEEDS x all unique cases in split (overrides --n)")
    p_e2e.add_argument(
        "--split",
        default="public_heldout_leaked",
        choices=["public_heldout_leaked", "fresh_dev", "fresh_sealed"],
        help="Evaluation split (default: public_heldout_leaked; only fresh_sealed is marked evidence)",
    )
    p_e2e.add_argument("--endpoint", default=None, help="Existing llama-server or Ollama endpoint URL")
    p_e2e.add_argument("--engine", default=None, choices=["ollama", "llama.cpp"], help="Override engine detection")
    p_e2e.add_argument("--systemd-unit", default=None, help="Optional systemd user unit name for read-only provenance")
    p_e2e.add_argument("--args-file", default=None, help="Optional server args file path for read-only provenance")
    p_e2e.add_argument("--concurrency", type=int, default=1, help="Concurrent request count (1..8, default: 1)")
    p_e2e.add_argument("--include-sendback", action="store_true", help="Include incomplete-input send-back trials")
    p_e2e.add_argument(
        "--pipeline",
        default=None,
        choices=["code_only", "bare", "skill", "code_plus_model", "tool_augmented"],
        help="Execution pipeline to run (default: code_plus_model)",
    )
    p_e2e.add_argument("--mode", default="distilled", choices=["distilled", "bare"])
    p_e2e.add_argument("--gguf-path", default=None, help="Explicit local GGUF path to hash-verify")
    p_e2e.add_argument("--server-argv", default=None, help="Actual server command line string for provenance")
    p_e2e.add_argument("--allow-dirty", action="store_true", help="Allow exploratory run on a dirty git worktree (default: refuse)")
    p_e2e.add_argument("--max-attempts", type=int, default=3)
    p_e2e.add_argument("--no-save", action="store_true")
    p_e2e.add_argument("--quiet", action="store_true")
    p_e2e.set_defaults(func=_cmd_e2e)

    p_rep = sub.add_parser("replicate", help="Generate or replay an external replication package")
    p_rep.add_argument("target", help="Cert entry id, e2e result JSON path, or replication package.json path")
    p_rep.add_argument("--replay", action="store_true", help="Replay package against endpoint and diff outputs/verdicts")
    p_rep.add_argument("--endpoint", default=None, help="Inference endpoint URL for replay")
    p_rep.add_argument("--concurrency", type=int, default=1, help="Concurrent request count during replay")
    p_rep.add_argument("--limit", type=int, default=None, help="Optional limit on replayed trials")
    p_rep.add_argument("--out", default=None, help="Optional JSON path to save replay diff")
    p_rep.set_defaults(func=_cmd_replicate)

    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
