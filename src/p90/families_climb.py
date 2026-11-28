"""Family adapter (`p90 family-skill`, `p90 climb --family`) and teacher-only distillation (`p90 distill`).

Bridges the 50 standards-verified families (`families/`, `instances/`, `registry/families.json`)
into `p90 climb` without ever touching the sealed split (`~/.p90-sealed/**`).
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.climb import (
    ClimbStudentClient,
    SealedSplitAccess,
    SealedSplitGuard,
    _parse_openai_teacher_spec,
    assert_no_sealed_instances,
    get_sealed_roots,
    is_heldout_path,
    make_guarded_checker,
    probe_endpoint,
    resolve_gguf_sha256,
    strip_leaked_think,
)
from p90.schema import load_jsonl, repo_root

MODEL_NEEDED_FAMILIES: tuple[str, ...] = (
    "openapi-path-item",
    "spdx-expression-normalize",
    "email-addr-extract",
    "bibtex-from-crossref",
    "cron-posix-schedule",
    "e164-phone-normalize",
    "iso8601-date-normalize",
    "iso8601-duration",
    "country-code-normalize",
    "currency-minor-units",
)

LONG_OUTPUT_FAMILIES = {"openapi-path-item", "bibtex-from-crossref"}
MAX_DISTILL_SKILL_LINES = 120


def load_family_record(family_id: str, root: Path | None = None) -> dict[str, Any]:
    base = root or repo_root()
    reg_path = base / "registry" / "families.json"
    if not reg_path.is_file():
        raise FileNotFoundError(f"Missing registry/families.json at {reg_path}")
    data = json.loads(reg_path.read_text(encoding="utf-8"))
    rows = data["families"] if isinstance(data, dict) and "families" in data else data
    for row in rows:
        if row.get("id") == family_id or row.get("family_id") == family_id:
            return dict(row)
    raise KeyError(f"Unknown family id: {family_id!r}")


def _collect_family_frozen_files(family_id: str, base: Path) -> list[str]:
    frozen: list[Path] = []
    fam_checker = (base / "families" / family_id / "check.py").resolve()
    common_py = (base / "families" / "_common.py").resolve()
    for p in (fam_checker, common_py):
        if p.is_file():
            frozen.append(p)
    data_dir = base / "families" / "_data"
    if data_dir.is_dir():
        for dirpath, dirnames, filenames in os.walk(data_dir):
            dirnames.sort()
            for fname in sorted(filenames):
                full = (Path(dirpath) / fname).resolve()
                if full.is_file():
                    frozen.append(full)
    return [str(p) for p in frozen]


def _render_checker_wrapper(family_id: str, base: Path) -> str:
    target = (base / "families" / family_id / "check.py").resolve()
    return (
        "#!/usr/bin/env python3\n"
        f'"""Frozen thin checker wrapper delegating to families/{family_id}/check.py (families._common.checker_cli)."""\n'
        "import runpy, sys\n"
        f"REPO_ROOT = {str(base.resolve())!r}\n"
        f"FAMILY_CHECKER = {str(target)!r}\n"
        "if REPO_ROOT not in sys.path:\n"
        "    sys.path.insert(0, REPO_ROOT)\n"
        "sys.argv[0] = FAMILY_CHECKER\n"
        "runpy.run_path(FAMILY_CHECKER, run_name='__main__')\n"
    )


def _render_solver_wrapper(family_id: str, base: Path) -> str:
    target = (base / "families" / family_id / "solve_code.py").resolve()
    return (
        "#!/usr/bin/env python3\n"
        f'"""Thin code-only probe wrapper delegating to families/{family_id}/solve_code.py."""\n'
        "import argparse, runpy, sys\n"
        f"REPO_ROOT = {str(base.resolve())!r}\n"
        f"FAMILY_SOLVER = {str(target)!r}\n"
        "ap = argparse.ArgumentParser()\n"
        "ap.add_argument('--input', default=None)\n"
        "ap.add_argument('--case', required=True)\n"
        "args = ap.parse_args()\n"
        "if REPO_ROOT not in sys.path:\n"
        "    sys.path.insert(0, REPO_ROOT)\n"
        "sys.argv = [FAMILY_SOLVER, '--case', args.case]\n"
        "runpy.run_path(FAMILY_SOLVER, run_name='__main__')\n"
    )


def default_family_skill_dir(family_id: str, root: Path | None = None) -> Path:
    base = root or repo_root()
    return (base / "runs" / "climb-families" / family_id / "skill").resolve()


def materialize_family_skill(
    family_id: str,
    out_dir: Path | str | None = None,
    *,
    root: Path | None = None,
    overwrite_skill_md: bool = False,
    sealed_roots: list[Path] | None = None,
) -> Path:
    """Materialize a climb-ready skill directory from the PUBLIC split of a standards family.

    - DEV = ALL public lines of `instances/<family_id>.jsonl` (`split` dev + pool; never sealed).
    - Writes NO heldout.jsonl and NO sealed file.
    - Freezes `scripts/check.py` wrapper + `families/<id>/check.py` + `families/_common.py` + `families/_data/**`.
    """
    base = (root or repo_root()).resolve()
    skill_dir = Path(out_dir).resolve() if out_dir is not None else default_family_skill_dir(family_id, base)
    eff_sealed_roots = get_sealed_roots(sealed_roots)
    if is_heldout_path(str(skill_dir), sealed_roots=eff_sealed_roots):
        raise SealedSplitAccess(f"Refusing to materialize family skill into sealed/heldout path: {skill_dir}")

    with SealedSplitGuard(sealed_roots=sealed_roots):
        rec = load_family_record(family_id, base)
        pub_path = (base / "instances" / f"{family_id}.jsonl").resolve()
        if not pub_path.is_file():
            raise FileNotFoundError(f"Missing public instances file: {pub_path}")

        cases = load_jsonl(pub_path)
        assert_no_sealed_instances(cases, str(pub_path))
        if not cases:
            raise ValueError(f"No public instances found in {pub_path}")

        (skill_dir / "evals").mkdir(parents=True, exist_ok=True)
        (skill_dir / "scripts").mkdir(parents=True, exist_ok=True)

        # Write ONLY evals/dev.jsonl (all public dev+pool rows). Never write heldout/sealed.
        dev_out = skill_dir / "evals" / "dev.jsonl"
        dev_out.write_text(
            "\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n",
            encoding="utf-8",
        )

        # Thin frozen checker wrapper & code-first probe wrapper
        checker_wrapper = skill_dir / "scripts" / "check.py"
        checker_wrapper.write_text(_render_checker_wrapper(family_id, base), encoding="utf-8")

        solver_path = base / "families" / family_id / "solve_code.py"
        solver_rel: str | None = None
        if solver_path.is_file():
            solver_wrapper = skill_dir / "scripts" / "solve_code.py"
            solver_wrapper.write_text(_render_solver_wrapper(family_id, base), encoding="utf-8")
            solver_rel = "scripts/solve_code.py"

        frozen_files = _collect_family_frozen_files(family_id, base)

        std = rec.get("standard") or {}
        standard_ref = f"{std.get('name', '')} {std.get('version', '')}".strip()
        if std.get("sections"):
            standard_ref = f"{standard_ref} ({std['sections']})"
        req_inputs = list(rec.get("required_inputs") or [])
        bare_prompt = (
            f"{rec.get('title', family_id)}. {rec.get('scope', '')} "
            "Output ONLY the exact final answer with no markdown fences or extra commentary."
        ).strip()

        manifest: dict[str, Any] = {
            "id": family_id,
            "family_id": family_id,
            "title": rec.get("title", family_id),
            "domain": rec.get("domain", "standards"),
            "version": "0.1.0",
            "scope": rec.get("scope", ""),
            "standard_ref": standard_ref,
            "required_inputs": req_inputs,
            "max_params_b": 3.0,
            "max_attempts": 3,
            "temperature": 0.1,
            "max_tokens": 768 if family_id in LONG_OUTPUT_FAMILIES else 384,
            "think": False,
            "skill_file": "SKILL.md",
            "checker": "scripts/check.py",
            "frozen_files": frozen_files,
            "bare_prompt": bare_prompt,
        }
        if solver_rel:
            manifest["solver"] = solver_rel

        (skill_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        # Preserve any teacher-distilled SKILL.md unless overwrite_skill_md is requested
        skill_md = skill_dir / "SKILL.md"
        if overwrite_skill_md or not skill_md.is_file():
            skill_md.write_text(f"# {family_id}\n", encoding="utf-8")

    return skill_dir


def _pick_dev_examples(cases: list[dict[str, Any]], max_examples: int = 6) -> list[dict[str, Any]]:
    """Select up to 6 PUBLIC dev-split examples (prioritizing split=='dev', including 1-2 incomplete send-backs)."""
    dev_only = [c for c in cases if str(c.get("split", "")).lower() == "dev"]
    pool = dev_only if dev_only else list(cases)
    complete = [c for c in pool if not c.get("incomplete")]
    incomplete = [c for c in pool if c.get("incomplete")]
    picked: list[dict[str, Any]] = []
    # 4 complete + up to 2 incomplete (fill from complete if fewer incomplete)
    n_inc = min(2, len(incomplete), max(1, max_examples // 3))
    n_comp = min(len(complete), max_examples - n_inc)
    picked.extend(complete[:n_comp])
    picked.extend(incomplete[:n_inc])
    if len(picked) < max_examples:
        seen = {c["id"] for c in picked}
        for c in pool:
            if c["id"] not in seen:
                picked.append(c)
                seen.add(c["id"])
            if len(picked) >= max_examples:
                break
    return picked[:max_examples]


def _collect_typical_fix_messages(
    checker_path: Path,
    examples: list[dict[str, Any]],
    *,
    sealed_roots: tuple[str, ...],
) -> list[str]:
    """Run the frozen runtime checker on typical synthetic bad outputs to surface crisp FIX lines."""
    checker_fn = make_guarded_checker(frozenset(), sealed_roots)
    complete_case = next((c for c in examples if not c.get("incomplete")), examples[0])
    incomplete_case = next((c for c in examples if c.get("incomplete")), None)

    probes: list[tuple[dict[str, Any], str]] = [
        (complete_case, ""),
        (complete_case, "```json\n{}\n```"),
        (complete_case, "Here is the answer: invalid prose"),
        (complete_case, '{"wrong_key": 123}'),
        (complete_case, '{"status": "needs_more_data", "missing": ["unknown_field"]}'),
    ]
    if incomplete_case is not None:
        probes.append((incomplete_case, '{"status": "needs_more_data", "missing": ["wrong_field"]}'))

    seen: set[str] = set()
    fixes: list[str] = []
    for case, bad_out in probes:
        runtime_payload = {"id": case["id"], "input": case["input"]}
        res = checker_fn(checker_path, "runtime", runtime_payload, bad_out)
        if not res.passed and res.output:
            first = res.output.splitlines()[0].strip()
            if first and first not in seen:
                seen.add(first)
                fixes.append(first[:180])
    return fixes[:6]


def _unwrap_outer_fence(text: str) -> str:
    raw = text.strip()
    lines = raw.splitlines()
    if len(lines) >= 3 and lines[0].strip().startswith("```") and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip()
    return raw


def distill_family_skill(
    family_id: str,
    *,
    teacher_spec: str,
    out_dir: Path | str | None = None,
    root: Path | None = None,
    max_tokens: int = 1200,
    temperature: float = 0.2,
    timeout: float = 180.0,
    sealed_roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Use ONLY the teacher endpoint to distill a starting SKILL.md (<= 120 lines) for a standards family."""
    if not teacher_spec.strip().startswith("openai:"):
        raise ValueError(f"p90 distill requires --teacher openai:http://HOST:PORT[:model] (got {teacher_spec!r})")

    base = (root or repo_root()).resolve()
    eff_sealed_roots = get_sealed_roots(sealed_roots)
    skill_dir = materialize_family_skill(
        family_id,
        out_dir=out_dir,
        root=base,
        overwrite_skill_md=False,
        sealed_roots=sealed_roots,
    )

    with SealedSplitGuard(sealed_roots=sealed_roots):
        rec = load_family_record(family_id, base)
        dev_path = skill_dir / "evals" / "dev.jsonl"
        cases = load_jsonl(dev_path)
        assert_no_sealed_instances(cases, str(dev_path))

        examples = _pick_dev_examples(cases, max_examples=6)
        fix_msgs = _collect_typical_fix_messages(
            skill_dir / "scripts" / "check.py",
            examples,
            sealed_roots=eff_sealed_roots,
        )

        template_path = base / "skills" / "_template" / "SKILL.md"
        template_text = template_path.read_text(encoding="utf-8") if template_path.is_file() else ""

        std = rec.get("standard") or {}
        standard_ref = f"{std.get('name', '')} {std.get('version', '')}".strip()
        if std.get("sections"):
            standard_ref = f"{standard_ref} — {std['sections']}"
        req_inputs = list(rec.get("required_inputs") or [])
        checker_detail = (rec.get("checker_detail") or {}).get("verifies", "")
        model_value = rec.get("model_value", "")

        # Compact examples so total prompt stays well under ~2200 tokens on 4096-ctx slots
        ex_blocks: list[str] = []
        for ex in examples:
            inp_s = json.dumps(ex["input"], ensure_ascii=False)
            exp_s = ex["expected"] if isinstance(ex["expected"], str) else json.dumps(ex["expected"], ensure_ascii=False)
            ex_blocks.append(
                f"- id={ex['id']} incomplete={bool(ex.get('incomplete'))}\n"
                f"  input: {inp_s[:320]}\n"
                f"  expected: {exp_s[:320]}"
            )

        system_prompt = (
            "You are a technical writer authoring a Markdown instruction document (`SKILL.md`) for a 1.7B AI model.\n"
            "DO NOT solve or answer any of the sample inputs below. Instead, write the reusable Markdown guide that teaches a 1.7B model how to solve ANY input in this task family.\n"
            f"Hard requirements:\n"
            f"- Start immediately with `# {family_id}` (plain Markdown, NO outer code fence, NO triple-backtick code fences anywhere in the file).\n"
            f"- Total length: 40 to {MAX_DISTILL_SKILL_LINES} lines.\n"
            "- Include sections: `## Output Format`, `## Rules`, `## Send-Back Rule`, `## Traps`, `## Examples`.\n"
            "- In `## Send-Back Rule`, instruct the 1.7B model: when any required input field is absent, null, or empty, output the exact send-back JSON object `{\"status\": \"needs_more_data\", \"missing\": [<missing field names>]}`; otherwise never send back and never abstain.\n"
            "- Include 2-3 short worked examples (2 complete + 1 send-back) formatted inline without triple backticks."
        )

        user_prompt = (
            f"Author the Markdown `SKILL.md` guide for task family `{family_id}`.\n\n"
            f"Task title: {rec.get('title', '')}\n"
            f"Standard reference: {standard_ref}\n"
            f"Required input fields: {json.dumps(req_inputs)}\n"
            f"Scope & output contract: {rec.get('scope', '')}\n"
            f"Deterministic checker verifies: {checker_detail}\n"
            f"Key disambiguation needed: {model_value}\n\n"
            "Typical checker FIX diagnostics on wrong student outputs:\n"
            + "\n".join(f"- {m}" for m in fix_msgs)
            + "\n\nReference public DEV examples (for crafting rules and examples — DO NOT just answer one):\n"
            + "\n".join(ex_blocks)
            + "\n\nReference template structure (skills/_template/SKILL.md):\n"
            + template_text[:900]
            + f"\n\nWrite the complete Markdown `SKILL.md` document now, starting with `# {family_id}` (<= {MAX_DISTILL_SKILL_LINES} lines, no triple-backtick fences)."
        )

        endpoint, model_opt = _parse_openai_teacher_spec(teacher_spec)
        probed = probe_endpoint(endpoint, timeout=10.0)
        eff_model = model_opt or probed.get("model_alias") or (probed["models"][0] if probed.get("models") else "default")
        teacher_sha = resolve_gguf_sha256(None, probed.get("model_path"))

        prompt_blob = json.dumps({"system": system_prompt, "user": user_prompt}, ensure_ascii=False, sort_keys=True)
        prompt_sha256 = hashlib.sha256(prompt_blob.encode("utf-8")).hexdigest()

        client = ClimbStudentClient(endpoint, timeout=timeout)
        resp = client.chat(
            model=str(eff_model),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            seed=1,
            temperature=temperature,
            max_tokens=max_tokens,
            think=False,
        )

        cleaned, leaked = strip_leaked_think(resp.content)
        leaked = leaked or bool(resp.thinking.strip())
        skill_text = _unwrap_outer_fence(cleaned)

        # If teacher mistakenly emitted a single JSON answer instead of a Markdown SKILL.md, re-prompt once.
        if skill_text.lstrip().startswith("{") and len(skill_text.splitlines()) < 10:
            retry_resp = client.chat(
                model=str(eff_model),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                    {"role": "assistant", "content": skill_text},
                    {
                        "role": "user",
                        "content": (
                            f"You answered a single example with JSON instead of writing the Markdown SKILL.md guide. "
                            f"Output the complete Markdown SKILL.md document starting with `# {family_id}` (40-{MAX_DISTILL_SKILL_LINES} lines, no triple backticks)."
                        ),
                    },
                ],
                seed=2,
                temperature=temperature,
                max_tokens=max_tokens,
                think=False,
            )
            c_retry, l_retry = strip_leaked_think(retry_resp.content)
            leaked = leaked or l_retry or bool(retry_resp.thinking.strip())
            cand_retry = _unwrap_outer_fence(c_retry)
            if cand_retry.strip():
                skill_text = cand_retry
                resp = retry_resp

        # If teacher exceeded 120 lines, ask teacher once to condense; never hand-author.
        if len(skill_text.splitlines()) > MAX_DISTILL_SKILL_LINES:
            cond_resp = client.chat(
                model=str(eff_model),
                messages=[
                    {
                        "role": "system",
                        "content": f"Condense this SKILL.md to <= {MAX_DISTILL_SKILL_LINES} lines keeping all rules and 2 examples. Output ONLY the raw markdown with no triple-backtick fences.",
                    },
                    {"role": "user", "content": skill_text[:4500]},
                ],
                seed=2,
                temperature=0.1,
                max_tokens=max_tokens,
                think=False,
            )
            c2, l2 = strip_leaked_think(cond_resp.content)
            leaked = leaked or l2
            cand = _unwrap_outer_fence(c2)
            if cand.strip():
                skill_text = cand

        lines = skill_text.splitlines()
        if len(lines) > MAX_DISTILL_SKILL_LINES:
            skill_text = "\n".join(lines[:MAX_DISTILL_SKILL_LINES])
        if not skill_text.strip():
            raise RuntimeError(f"Teacher returned empty SKILL.md for {family_id}")

        final_text = skill_text.rstrip() + "\n"
        skill_md_path = skill_dir / "SKILL.md"
        skill_md_path.write_text(final_text, encoding="utf-8")
        output_sha256 = hashlib.sha256(final_text.encode("utf-8")).hexdigest()

        record = {
            "family_id": family_id,
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "teacher_endpoint": endpoint,
            "teacher_model": str(eff_model),
            "teacher_sha": teacher_sha,
            "prompt_sha256": prompt_sha256,
            "output_sha256": output_sha256,
            "lines": len(final_text.splitlines()),
            "example_ids": [ex["id"] for ex in examples],
            "tokens_in": resp.tokens_in,
            "tokens_out": resp.tokens_out,
            "tok_per_sec": resp.tok_per_sec,
            "latency_ms": resp.latency_ms,
            "leaked_think": leaked,
            "skill_md_path": str(skill_md_path),
        }
        (skill_dir / "distill.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return record
