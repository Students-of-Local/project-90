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
from p90.publish_gate import (
    TRUSTED_LOGIN,
    approval_status,
    auto_merge_action,
    classify,
    load_json_file,
    merge_eligibility,
    write_github_output,
)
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


def _cmd_publish_gate(args: argparse.Namespace) -> int:
    try:
        event = load_json_file(Path(args.event))
    except Exception as exc:
        if getattr(args, "github_output", None):
            write_github_output(
                Path(args.github_output),
                {
                    "trust": "gated",
                    "auto_merge_action": "none",
                    "passed": "false",
                    "reason": f"failed to read event JSON: {exc}",
                },
            )
        if args.json:
            print(json.dumps({"error": f"failed to read event JSON: {exc}", "trust": "gated"}, ensure_ascii=False))
        else:
            print(f"PUBLISH-GATE ERROR: failed to read event JSON: {exc}", file=sys.stderr)
        return 2

    action = args.gate_action
    if action == "classify":
        cls = classify(event, repository=args.repo, trusted_login=args.trusted_login)
        am = auto_merge_action(event, repository=args.repo, trusted_login=args.trusted_login)
        payload = {"classification": cls.to_dict(), "auto_merge": am.to_dict()}
        if args.github_output:
            write_github_output(
                Path(args.github_output),
                {
                    "trust": cls.trust,
                    "auto_merge_action": am.action,
                    "reason": cls.reason,
                    "untrusted_sender_push": "true" if cls.untrusted_sender_push else "false",
                },
            )
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"trust={cls.trust} auto_merge_action={am.action} ({cls.reason})")
        return 0

    if action == "approval":
        reviews = None
        if args.reviews:
            try:
                reviews = load_json_file(Path(args.reviews))
            except Exception as exc:
                if args.github_output:
                    write_github_output(
                        Path(args.github_output),
                        {"passed": "false", "trust": "gated", "reason": f"failed to read reviews JSON: {exc}"},
                    )
                if args.json:
                    print(
                        json.dumps(
                            {"error": f"failed to read reviews JSON: {exc}", "passed": False, "trust": "gated"},
                            ensure_ascii=False,
                        )
                    )
                else:
                    print(f"PUBLISH-GATE ERROR: failed to read reviews JSON: {exc}", file=sys.stderr)
                return 2
        res = approval_status(event, reviews, repository=args.repo, trusted_login=args.trusted_login)
        if args.github_output:
            write_github_output(
                Path(args.github_output),
                {
                    "passed": "true" if res.passed else "false",
                    "trust": res.trust,
                    "reason": res.reason,
                },
            )
        if args.json:
            print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        else:
            status = "PASS" if res.passed else "FAIL"
            print(f"[{status}] trust={res.trust}: {res.reason}")
        return 0 if res.passed else 1

    if action == "auto-merge":
        checks = None
        if args.checks:
            try:
                checks = load_json_file(Path(args.checks))
            except Exception as exc:
                print(f"PUBLISH-GATE ERROR: failed to read checks JSON: {exc}", file=sys.stderr)
                return 2
        am = auto_merge_action(event, checks, repository=args.repo, trusted_login=args.trusted_login)
        if args.github_output:
            write_github_output(
                Path(args.github_output),
                {
                    "auto_merge_action": am.action,
                    "trust": am.trust,
                    "reason": am.reason,
                },
            )
        if args.json:
            print(json.dumps(am.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(f"auto_merge_action={am.action} trust={am.trust}: {am.reason}")
        return 0

    if action == "eligibility":
        try:
            checks = load_json_file(Path(args.checks))
            reviews = load_json_file(Path(args.reviews)) if args.reviews else None
        except Exception as exc:
            print(f"PUBLISH-GATE ERROR: failed to read input JSON: {exc}", file=sys.stderr)
            return 2
        elig = merge_eligibility(
            event,
            checks,
            reviews,
            repository=args.repo,
            trusted_login=args.trusted_login,
        )
        if args.json:
            print(json.dumps(elig.to_dict(), ensure_ascii=False, indent=2))
        else:
            status = "AUTO-MERGE-ELIGIBLE" if elig.eligible else "BLOCKED"
            print(f"[{status}] trust={elig.trust} manual_ready={elig.manual_merge_ready}")
            for reason in elig.blocking_reasons:
                print(f"  - {reason}")
        return 0 if elig.eligible else 1

    print(f"PUBLISH-GATE ERROR: unknown sub-action {action!r}", file=sys.stderr)
    return 2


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

    p_pg = sub.add_parser("publish-gate", help="Evaluate PR trust, Donovan approval gate, and auto-merge policy")
    pg_sub = p_pg.add_subparsers(dest="gate_action", required=True)

    for sub_name, sub_help in (
        ("classify", "Classify a PR event as trusted or gated and compute auto-merge action"),
        ("approval", "Evaluate needs-donovan-approval status from event + reviews JSON"),
        ("auto-merge", "Compute auto-merge action (enable, disable, none) for a PR event"),
        ("eligibility", "Evaluate final auto-merge eligibility from event + checks + reviews JSON"),
    ):
        sp = pg_sub.add_parser(sub_name, help=sub_help)
        sp.add_argument("--event", required=True, help="Path to GitHub event payload JSON file")
        sp.add_argument("--repo", default=None, help="Expected repository full_name (OWNER/REPO)")
        sp.add_argument("--trusted-login", default=TRUSTED_LOGIN, help="Trusted GitHub login (default: baney75)")
        sp.add_argument("--json", action="store_true", help="Output machine-readable JSON")
        if sub_name in {"classify", "approval", "auto-merge"}:
            sp.add_argument("--github-output", default=None, help="Append outputs to a GITHUB_OUTPUT file")
        if sub_name in {"approval", "eligibility"}:
            sp.add_argument("--reviews", default=None, help="Path to PR reviews JSON array file")
        if sub_name == "auto-merge":
            sp.add_argument("--checks", default=None, help="Optional path to required checks JSON object file")
        if sub_name == "eligibility":
            sp.add_argument("--checks", required=True, help="Path to required checks JSON object file")
        sp.set_defaults(func=_cmd_publish_gate)

    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
