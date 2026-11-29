"""External replication packaging and one-command replay/diff (`python -m p90 replicate`)."""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from p90.catalog_v2 import sha256_file, show_catalog_entry
from p90.e2e import (
    _detect_endpoint_and_model,
    _ollama_chat_with_timings,
    _openai_chat_with_timings,
    _run_entry_checker,
    _select_trials,
    verify_gguf_hash,
)
from p90.runner import _format_case_input, _strip_frontmatter, run_renderer
from p90.schema import load_jsonl, repo_root
from p90.sendback import classify_trial
from p90.stats import clopper_pearson_upper


def _find_latest_cert_e2e(cert_id: str, root: Path) -> Path:
    e2e_dir = root / "results" / "e2e" / cert_id
    if not e2e_dir.is_dir():
        raise FileNotFoundError(f"No e2e results directory found for {cert_id!r} at {e2e_dir}")
    candidates = sorted(
        p
        for p in e2e_dir.glob("*.json")
        if p.name.endswith("-code_plus_model.json")
    )
    if not candidates:
        candidates = sorted(e2e_dir.glob("*.json"))
    if not candidates:
        raise FileNotFoundError(f"No e2e JSON results found in {e2e_dir}")
    return candidates[-1]


def build_replication_package(
    target: str,
    *,
    root: Path | None = None,
    write: bool = True,
) -> tuple[dict[str, Any], Path]:
    """Generate `replication/<cert-id>/package.json` from a cert id or e2e result JSON path."""
    base = root or repo_root()
    p = Path(target)
    if p.is_file():
        res_path = p.resolve()
        data = json.loads(res_path.read_text(encoding="utf-8"))
        cert_id = str(data["entry_id"])
    else:
        cert_id = target
        res_path = _find_latest_cert_e2e(cert_id, base)
        data = json.loads(res_path.read_text(encoding="utf-8"))

    entry = show_catalog_entry(cert_id, base)
    prov = data["provenance"]
    counts = data["counts"]
    td = data["trial_design"]
    n_tot = int(td["total_trials"])
    ok_cnt = int(counts.get("pass", 0)) + int(counts.get("send_back_correct", 0))
    failures = n_tot - ok_cnt

    per_inst = data.get("per_instance") or []
    uniq_all = {r["case_id"] for r in per_inst}
    uniq_failed = {r["case_id"] for r in per_inst if r.get("outcome_class") not in {"pass", "send_back_correct"}}
    k_uniq = len(uniq_all) or int(td.get("total_unique_instances") or 0)
    k_fail = len(uniq_failed)
    expected_records = [
        {
            "trial_index": r["trial_index"],
            "case_id": r["case_id"],
            "seed": r["seed"],
            "outcome_class": r["outcome_class"],
            "final_output_sha256": (
                str(r["output_sha256"])
                if r.get("output_sha256")
                else hashlib.sha256(str(r.get("final_output", "")).encode("utf-8")).hexdigest()
            ),
        }
        for r in per_inst
    ]

    try:
        rel_res = str(res_path.relative_to(base))
    except ValueError:
        rel_res = str(res_path)

    home_str = str(Path.home())
    clean_argv = [str(a).replace(home_str, "~") for a in (prov.get("argv") or [])]

    pkg: dict[str, Any] = {
        "schema_version": "1.0",
        "cert_id": cert_id,
        "split_label": td.get("split_label", "public held-out (leaked), not sealed"),
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_result_path": rel_res,
        "source_result_sha256": sha256_file(res_path),
        "git_sha": prov.get("git_sha"),
        "git_dirty": prov.get("git_dirty"),
        "model": {
            "hf_repo": entry["model"]["hf_repo"],
            "file": entry["model"]["file"],
            "quant": entry["model"]["quant"],
            "params_b": entry["model"]["params_b"],
            "gguf_sha256": prov.get("gguf_sha256") or entry["model"]["gguf_sha256"],
            "license": entry["model"]["license"],
        },
        "runtime": {
            "endpoint_kind": prov.get("endpoint_kind"),
            "llama_cpp_build": prov.get("llama_cpp_build"),
            "server_build": prov.get("server_build"),
            "server_argv_actual": prov.get("server_argv_actual"),
            "server_argv_backfill_note": prov.get("server_argv_backfill_note"),
            "server_launch_script": prov.get("server_launch_script"),
            "server_launch_script_sha256": prov.get("server_launch_script_sha256"),
            "server_args_file": prov.get("server_args_file"),
            "server_args_file_contents": prov.get("server_args_file_contents"),
            "server_args": prov.get("server_args"),
            "argv": clean_argv,
            "ctx": prov.get("ctx"),
            "n_parallel": prov.get("n_parallel"),
            "sampling": prov.get("sampling"),
            "seeds": prov.get("seeds"),
        },
        "artifacts": {
            "skill": entry["skill"],
            "checker": entry["checker"],
            "instances_manifest_path": entry["instances"]["manifest_path"],
            "instances_manifest_sha256": entry["instances"]["manifest_sha256"],
            "sealed_commitment_sha256": entry["instances"]["sealed_commitment_sha256"],
            "sealed_reveal_procedure": "REPLICATION.md#sealed-held-out-reveal-procedure",
        },
        "hardware": {
            "gpus": prov.get("gpus"),
            "host": prov.get("host"),
        },
        "pipeline": data.get("pipeline", "code_plus_model"),
        "trial_design": td,
        "expected_counts": counts,
        "expected_unique_instance_clopper_pearson_upper_95": (
            round(clopper_pearson_upper(k_fail, k_uniq, 0.05), 6) if k_uniq > 0 else None
        ),
        "expected_per_trial_clopper_pearson_upper_95": (
            round(clopper_pearson_upper(failures, n_tot, 0.05), 6) if n_tot > 0 else None
        ),
        "expected_clopper_pearson_upper_95": (
            round(clopper_pearson_upper(k_fail, k_uniq, 0.05), 6) if k_uniq > 0 else None
        ),
        "expected_per_instance": expected_records,
        "replay_command": f"PYTHONPATH=src python3 -m p90 replicate replication/{cert_id}/package.json --replay",
    }

    out_path = base / "replication" / cert_id / "package.json"
    if write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(pkg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return pkg, out_path


def replay_package(
    pkg_path: Path,
    *,
    endpoint: str | None = None,
    concurrency: int = 1,
    limit: int | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    """Replay a replication package against an endpoint and diff outputs + checker verdicts."""
    base = root or repo_root()
    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    cert_id = pkg["cert_id"]
    entry = show_catalog_entry(cert_id, base)

    # Verify GGUF, skill, checker, and manifest hashes
    _, verified_gguf = verify_gguf_hash(entry)
    if verified_gguf != pkg["model"]["gguf_sha256"]:
        raise ValueError(f"Package GGUF hash mismatch: expected {pkg['model']['gguf_sha256']}, got {verified_gguf}")

    skill_path = base / entry["skill"]["path"]
    checker_path = base / entry["checker"]["path"]
    renderer_path = (base / entry["skill"]["renderer_path"]) if entry["skill"].get("renderer_path") else None
    manifest_path = base / entry["instances"]["manifest_path"]

    if sha256_file(skill_path) != pkg["artifacts"]["skill"]["sha256"]:
        raise ValueError("Skill SHA-256 mismatch vs replication package.")
    if sha256_file(checker_path) != pkg["artifacts"]["checker"]["sha256"]:
        raise ValueError("Checker SHA-256 mismatch vs replication package.")
    if sha256_file(manifest_path) != pkg["artifacts"]["instances_manifest_sha256"]:
        raise ValueError("Instance manifest SHA-256 mismatch vs replication package.")

    eff_endpoint = endpoint or entry["runtime"]["endpoint_hint"]
    backend_kind, api_model, server_build, probe = _detect_endpoint_and_model(entry, eff_endpoint)

    cases_by_id = {c["id"]: c for c in load_jsonl(manifest_path)}
    expected_list = pkg["expected_per_instance"][:limit] if limit else pkg["expected_per_instance"]

    skill_text = _strip_frontmatter(skill_path.read_text(encoding="utf-8"))
    sampling = pkg["runtime"]["sampling"] or {}
    temperature = float(sampling.get("temperature", 0.1))
    top_p = sampling.get("top_p")
    top_k = sampling.get("top_k")
    think = bool(sampling.get("think", False))
    max_tokens = int(sampling.get("max_tokens", 1024))
    max_attempts = int(sampling.get("max_attempts", 3))
    ctx = int(pkg["runtime"].get("ctx") or 8192)

    def _run_one(exp_rec: dict[str, Any]) -> dict[str, Any]:
        case = cases_by_id[exp_rec["case_id"]]
        seed = int(exp_rec["seed"])
        input_text = _format_case_input(case["input"])
        runtime_payload = {"id": case["id"], "input": case["input"]}
        messages = [
            {"role": "system", "content": skill_text},
            {"role": "user", "content": input_text},
        ]
        final_output = ""
        runtime_ok = False
        runtime_log = ""
        for attempt in range(1, max_attempts + 1):
            call_seed = seed + (attempt - 1) * 1000
            if backend_kind == "ollama":
                resp = _ollama_chat_with_timings(
                    eff_endpoint,
                    api_model,
                    messages,
                    seed=call_seed,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    ctx=ctx,
                    top_p=top_p,
                    top_k=top_k,
                    think=think,
                )
            else:
                resp = _openai_chat_with_timings(
                    eff_endpoint,
                    api_model,
                    messages,
                    seed=call_seed,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    top_p=top_p,
                    top_k=top_k,
                    think=think,
                )
            raw_reply = resp["content"]
            if renderer_path is not None:
                rendered = run_renderer(renderer_path, raw_reply, runtime_payload)
                if not rendered.passed:
                    final_output = raw_reply
                    runtime_ok = False
                    runtime_log = rendered.output
                else:
                    final_output = rendered.output
                    runtime_ok, runtime_log = _run_entry_checker(
                        entry["checker"]["command"], checker_path, "runtime", runtime_payload, final_output
                    )
            else:
                final_output = raw_reply
                runtime_ok, runtime_log = _run_entry_checker(
                    entry["checker"]["command"], checker_path, "runtime", runtime_payload, final_output
                )
            if runtime_ok or attempt == max_attempts:
                break
            messages.append({"role": "assistant", "content": raw_reply})
            messages.append(
                {
                    "role": "user",
                    "content": f"The deterministic checker rejected your output:\n{runtime_log}\n\nFix every FIX line above and output ONLY the corrected final result.",
                }
            )

        grade_ok, _ = _run_entry_checker(entry["checker"]["command"], checker_path, "grade", case, final_output)
        outcome, _ = classify_trial(
            required_inputs=[],
            raw_input=case["input"],
            output_text=final_output,
            runtime_passed=runtime_ok,
            grade_passed=grade_ok,
            expected_missing=[],
        )
        out_sha = hashlib.sha256(final_output.encode("utf-8")).hexdigest()
        return {
            "trial_index": exp_rec["trial_index"],
            "case_id": exp_rec["case_id"],
            "seed": seed,
            "expected_outcome": exp_rec["outcome_class"],
            "replayed_outcome": outcome,
            "verdict_match": outcome == exp_rec["outcome_class"],
            "expected_output_sha256": exp_rec["final_output_sha256"],
            "replayed_output_sha256": out_sha,
            "output_identical": out_sha == exp_rec["final_output_sha256"],
        }

    if concurrency > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
            diffs = list(ex.map(_run_one, expected_list))
    else:
        diffs = [_run_one(rec) for rec in expected_list]

    n = len(diffs)
    ident = sum(1 for d in diffs if d["output_identical"])
    verdict_ok = sum(1 for d in diffs if d["verdict_match"])
    return {
        "cert_id": cert_id,
        "package_path": str(pkg_path),
        "endpoint": eff_endpoint,
        "backend_kind": backend_kind,
        "server_build": server_build,
        "concurrency": concurrency,
        "trials_replayed": n,
        "identical_outputs": ident,
        "identical_output_rate": round((ident / n) * 100.0, 2) if n else 0.0,
        "verdict_agreements": verdict_ok,
        "checker_verdict_agreement_rate": round((verdict_ok / n) * 100.0, 2) if n else 0.0,
        "diffs": diffs,
    }
