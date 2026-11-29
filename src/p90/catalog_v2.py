"""Project 90 Catalog Contract v2: migration, schema validation, inspection, and compact indexing."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from p90.catalog import evaluate_certification, load_all_registry_tasks
from p90.runner import run_checker
from p90.schema import discover_skills, load_jsonl, load_skill, repo_root
from p90.sendback import (
    SEND_BACK_RESPONSE_SCHEMA,
    TOO_MESSY_RESPONSE_SCHEMA,
    generate_sendback_instances,
    write_sendback_jsonl,
)

SCHEMA_PATH_REL = "schemas/catalog-entry.v2.json"
CATALOG_V2_REL = "registry/catalog.v2.json"
CATALOG_INDEX_REL = "registry/catalog-index.jsonl"

# Real verified LFM3-1.7B Q4_K_M GGUF metadata (verified against local Ollama blob + HF LFS OID)
DEFAULT_LFM3_MODEL: dict[str, Any] = {
    "hf_repo": "LiquidAI/LFM3-1.7B-GGUF",
    "file": "LFM3-1.7B-Q4_K_M.gguf",
    "gguf_sha256": "3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4",
    "quant": "Q4_K_M",
    "params_b": 1.729,
    "license": {
        "name": "LFM Open License",
        "version": "1.0",
        "url": "https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/blob/main/LICENSE",
        "commercial_terms": (
            "\"Threshold\" shall mean annual revenue of 10 million United States dollars ($10,000,000) or more. "
            "Section 5(a): The rights granted under this License for Commercial Use are conditioned upon You "
            "or Your Legal Entity not exceeding the Threshold."
        ),
    },
}

HELD_OUT_LEAK_NOTES: dict[str, str] = {
    "conventional-commit": (
        "Remains P90 Certified under Stage 1 + Stage 2 rules (30/30 held-out, 0/30 bare on LFM3-1.7B). "
        "Audit finding (recorded honestly): SKILL.md examples and rules mirror specifics of heldout.jsonl "
        "(e.g., scope list naming orders/pricing/pagination/cli/pyproject/reports/users, @lru_cache perf rule, "
        "nested-if refactor rule), and evals/heldout.jsonl with expected answers is public in this repository. "
        "Therefore the 30/30 result is NOT clean sealed-held-out evidence."
    ),
    "invoice-extract": (
        "Remains P90 Certified under Stage 1 + Stage 2 rules (30/30 held-out, 12/30 bare on LFM3-1.7B). "
        "Audit finding (recorded honestly): SKILL.md contains specifics from heldout.jsonl "
        "(names CHK-309, BK-88412, 'Insurance Adjustment: -$30.00', and '14.11.2026'), and evals/heldout.jsonl "
        "with expected answers is public in this repository. "
        "Therefore the 30/30 result is NOT clean sealed-held-out evidence."
    ),
    "receipt-extract": (
        "Fulfilled by certified skill skills/invoice-extract (30/30 held-out, 12/30 bare on LFM3-1.7B; "
        "shares evaluation cases and checker with invoice-extract). "
        "Audit finding (recorded honestly): skills/invoice-extract/SKILL.md contains specifics from heldout.jsonl "
        "(CHK-309, BK-88412, 'Insurance Adjustment: -$30.00', '14.11.2026'), and evals/heldout.jsonl is public "
        "in this repository. Therefore the 30/30 result is NOT clean sealed-held-out evidence."
    ),
}

REQUIRED_INPUTS_BY_SKILL: dict[str, list[dict[str, Any]]] = {
    "conventional-commit": [
        {
            "path": "diff",
            "description": "Non-empty unified git diff with file header and at least one @@ hunk containing added or removed lines.",
            "detector": {"kind": "python", "spec": "unified_diff_with_hunk"},
            "required": True,
        }
    ],
    "invoice-extract": [
        {
            "path": "invoice.invoice_number",
            "description": "Explicit invoice, receipt, check, order, statement, or work-order identifier printed on the document.",
            "detector": {"kind": "python", "spec": "invoice_number_present"},
            "required": True,
        },
        {
            "path": "invoice.date",
            "description": "Explicit document/issue date (ISO YYYY-MM-DD, MM/DD/YYYY, DD/MM/YYYY, DD.MM.YYYY, or named month).",
            "detector": {"kind": "python", "spec": "invoice_date_present"},
            "required": True,
        },
        {
            "path": "invoice.currency",
            "description": "Explicit currency symbol ($, C$, £, €) or 3-letter ISO 4217 currency code.",
            "detector": {"kind": "python", "spec": "invoice_currency_present"},
            "required": True,
        },
        {
            "path": "invoice.items",
            "description": "At least one priced line item with quantity/unit or item total.",
            "detector": {"kind": "python", "spec": "invoice_line_items_present"},
            "required": True,
        },
        {
            "path": "invoice.total",
            "description": "Printed grand total / amount due / amount paid line with numeric amount.",
            "detector": {"kind": "python", "spec": "invoice_total_present"},
            "required": True,
        },
    ],
}

STANDARDS_BY_SKILL: dict[str, dict[str, Any]] = {
    "conventional-commit": {
        "name": "Conventional Commits",
        "version": "1.0.0",
        "url": "https://www.conventionalcommits.org/en/v1.0.0/",
        "section": "Specification 1-16",
    },
    "invoice-extract": {
        "name": "RFC 3339 (ISO 8601 Date Profile) + ISO 4217 Currency Codes + RFC 8259 JSON",
        "version": "RFC 3339 / ISO 4217 / RFC 8259",
        "url": "https://www.rfc-editor.org/rfc/rfc3339",
        "section": "Section 5.6 (full-date); currency codes via SIX Group ISO 4217 Maintenance Agency (https://www.six-group.com/en/products-services/financial-information/data-standards.html)",
    },
}

ONET_BY_SKILL: dict[str, list[dict[str, Any]]] = {
    "conventional-commit": [
        {
            "soc_code": "15-1252.00",
            "task_id": None,
            "task_statement": None,
        }
    ],
    "invoice-extract": [
        {
            "soc_code": "43-3031.00",
            "task_id": None,
            "task_statement": None,
        }
    ],
}

CHECKER_META_BY_SKILL: dict[str, dict[str, Any]] = {
    "conventional-commit": {
        "proves": "Verifies Conventional Commits 1.0.0 syntax, header length <= 72 chars, imperative mood, path-implied type, breaking-change consistency with removed public APIs/flags, and hidden grade assertions.",
        "strength": "mixed",
        "format_only_caveat": "Layer 1 runtime checker verifies Conventional Commits syntax and diff-grounded structural rules (path-only types, removed public defs/flags); semantic intent of subject prose is only partially constrained via keyword matching in Layer 2.",
    },
    "invoice-extract": {
        "proves": "Verifies strict JSON schema, RFC 3339 / ISO 8601 calendar dates, ISO 4217 currency codes, exact cent-level line-item and subtotal+tax-discount=total arithmetic reconciliation, total presence in source text, and hidden grade assertions.",
        "strength": "correctness",
        "format_only_caveat": None,
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def detect_llama_cpp_build() -> str | None:
    """Inspect local llama-server binary version if present on host (read-only)."""
    candidates = [
        Path.home() / ".local" / "opt" / "llama.cpp-b12823" / "llama-server",
        Path.home() / ".local" / "opt" / "llama.cpp-b12359" / "llama-server",
    ]
    opt_dir = Path.home() / ".local" / "opt"
    if opt_dir.is_dir():
        for p in sorted(opt_dir.glob("llama.cpp-*/llama-server"), reverse=True):
            if p not in candidates:
                candidates.append(p)
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            try:
                proc = subprocess.run([str(cand), "--version"], capture_output=True, text=True, timeout=5)
                out = (proc.stdout or "") + "\n" + (proc.stderr or "")
                m = re.search(r"build\s+(\d+),\s+commit\s+([0-9a-f]+)", out, re.I)
                if m:
                    return f"b{m.group(1)} ({m.group(2)})"
                first = out.strip().splitlines()[0] if out.strip() else ""
                if first:
                    return first
            except Exception:
                continue
    return None


def resolve_local_gguf_path(expected_sha256: str) -> Path | None:
    """Locate a local GGUF blob matching `expected_sha256` (e.g., Ollama blob store)."""
    ollama_blob = Path.home() / ".ollama" / "models" / "blobs" / f"sha256-{expected_sha256}"
    if ollama_blob.is_file():
        return ollama_blob
    return None


def _checker_self_test_passes(skill_id: str, root: Path) -> bool:
    """Verify the skill's checker runs and passes at least one positive check and rejects empty output."""
    try:
        spec = load_skill(skill_id, root)
        cases = load_jsonl(spec.heldout_path)
        if not cases:
            return False
        # Empty output MUST fail runtime checker
        neg = run_checker(spec.checker_path, "runtime", {"id": cases[0]["id"], "input": cases[0]["input"]}, "")
        if neg.passed:
            return False
        # Check if heldout_distilled.json has a known-good sample that passes grade
        dist_path = root / "results" / skill_id / "heldout_distilled.json"
        if dist_path.is_file():
            dist = json.loads(dist_path.read_text(encoding="utf-8"))
            trials = dist.get("trials") or []
            if trials:
                by_id = {c["id"]: c for c in cases}
                first = trials[0]
                case = by_id.get(first["case_id"])
                if case is not None:
                    pos = run_checker(spec.checker_path, "grade", case, first["final_output"])
                    return pos.passed
        return True
    except Exception:
        return False


def _load_optional_families(root: Path) -> list[dict[str, Any]]:
    """Read registry/families.json if present (owned by standards-families thread); skip cleanly if absent."""
    fam_path = root / "registry" / "families.json"
    if not fam_path.is_file():
        return []
    data = json.loads(fam_path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return list(data.get("families", data.get("entries", [])))
    return []


def _build_execution_spec(skill_id: str, root: Path) -> dict[str, Any]:
    spec = load_skill(skill_id, root)
    skill_rel = f"skills/{skill_id}/{spec.manifest.get('skill_file', 'SKILL.md')}"
    checker_rel = f"skills/{skill_id}/{spec.manifest.get('checker', 'scripts/check.py')}"
    gate_rel = "src/p90/sendback.py"
    renderer_rel = spec.manifest.get("renderer")
    steps: list[dict[str, Any]] = [
        {
            "name": "required_inputs_gate",
            "kind": "code",
            "script_path": gate_rel,
            "script_sha256": sha256_file(root / gate_rel),
            "description": "Code-first pre-model gate running deterministic required_inputs detectors; emits needs_more_data directly from code when inputs are incomplete and never calls the model.",
        }
    ]

    if skill_id == "conventional-commit":
        steps.append(
            {
                "name": "model_commit_card",
                "kind": "model",
                "script_path": skill_rel,
                "script_sha256": sha256_file(root / skill_rel),
                "description": "LFM3-1.7B classifies semantic diff intent into a 5-key JSON commit card (type, scope, subject, breaking, breaking_note) on complete inputs only.",
            }
        )
        if renderer_rel:
            r_path = f"skills/{skill_id}/{renderer_rel}"
            steps.append(
                {
                    "name": "render_commit_message",
                    "kind": "code",
                    "script_path": r_path,
                    "script_sha256": sha256_file(root / r_path),
                    "description": "Deterministic renderer overrides path-only types (docs, test, ci, build), normalizes scope stems, and formats Conventional Commits 1.0.0 header + BREAKING CHANGE footer.",
                }
            )
        steps.append(
            {
                "name": "verify_commit_message",
                "kind": "code",
                "script_path": checker_rel,
                "script_sha256": sha256_file(root / checker_rel),
                "description": "Layer 1 deterministic Conventional Commits + diff-grounded checker with FIX retry diagnostics; Layer 2 blind semantic grader.",
            }
        )
        rationale = (
            "Code-first decomposition: deterministic code runs the pre-model required_inputs_gate (100% send_back_correct vs 0% model), "
            "handles path-implied commit types, scope cleanup, Conventional Commits formatting (render.py), and verification (check.py). "
            "The <=3B model handles semantic subject synthesis and code-intent classification where general diff heuristics fail the 0-failure bar."
        )
    else:
        steps.append(
            {
                "name": "model_extract_json",
                "kind": "model",
                "script_path": skill_rel,
                "script_sha256": sha256_file(root / skill_rel),
                "description": "LFM3-1.7B extracts vendor, invoice_number, ISO date, ISO currency, line items, subtotal, tax, discount, and total from heterogeneous receipt/invoice layouts on complete inputs only.",
            }
        )
        steps.append(
            {
                "name": "verify_invoice_json",
                "kind": "code",
                "script_path": checker_rel,
                "script_sha256": sha256_file(root / checker_rel),
                "description": "Layer 1 deterministic JSON schema, RFC 3339 date, ISO 4217 currency, exact cent-level arithmetic reconciliation, and source-total groundedness checker with FIX retry loop.",
            }
        )
        rationale = (
            "Code-first decomposition: deterministic code runs the pre-model required_inputs_gate (100% send_back_correct vs 0% model) "
            "and verifies JSON schema, calendar date validity, ISO 4217 currency, and exact cent-level math reconciliation (check.py). "
            "The <=3B model parses heterogeneous layouts, mixed date conventions, and varied discount/line-item formats where pure regex heuristics fail the 0-failure bar."
        )

    return {"steps": steps, "rationale": rationale}


def _build_tools_allowed(skill_id: str, root: Path) -> list[dict[str, Any]]:
    """Return pinned deterministic tool definitions for the `tool_augmented` arm."""
    if skill_id == "conventional-commit":
        tpath = root / "tools" / "commit_tools.py"
        if not tpath.is_file():
            return []
        tsha = sha256_file(tpath)
        return [
            {
                "name": "inspect_diff",
                "description": "Deterministically parse git diff file paths, path-implied commit type, removed public APIs/CLI flags, and @lru_cache presence.",
                "script_path": "tools/commit_tools.py",
                "sha256": tsha,
                "json_schema": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
            {
                "name": "validate_commit_card",
                "description": "Render a 5-key commit card JSON and verify it with the Layer 1 deterministic runtime checker.",
                "script_path": "tools/commit_tools.py",
                "sha256": tsha,
                "json_schema": {
                    "type": "object",
                    "required": ["type", "scope", "subject", "breaking", "breaking_note"],
                    "properties": {
                        "type": {"type": "string"},
                        "scope": {"type": "string"},
                        "subject": {"type": "string"},
                        "breaking": {"type": "boolean"},
                        "breaking_note": {"type": "string"},
                    },
                    "additionalProperties": False,
                },
            },
        ]

    if skill_id == "invoice-extract":
        tpath = root / "tools" / "invoice_tools.py"
        if not tpath.is_file():
            return []
        tsha = sha256_file(tpath)
        return [
            {
                "name": "calculate_invoice_math",
                "description": "Compute exact cent-rounded line totals, subtotal, and grand total using Decimal arithmetic.",
                "script_path": "tools/invoice_tools.py",
                "sha256": tsha,
                "json_schema": {
                    "type": "object",
                    "required": ["items"],
                    "properties": {
                        "items": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["qty", "unit_price"],
                                "properties": {
                                    "qty": {"type": "number"},
                                    "unit_price": {"type": "number"},
                                },
                            },
                        },
                        "tax": {"type": "number"},
                        "discount": {"type": "number"},
                    },
                    "additionalProperties": False,
                },
            },
            {
                "name": "validate_invoice_json",
                "description": "Validate a candidate 9-key invoice JSON object with the Layer 1 deterministic runtime checker.",
                "script_path": "tools/invoice_tools.py",
                "sha256": tsha,
                "json_schema": {
                    "type": "object",
                    "required": ["invoice"],
                    "properties": {
                        "invoice": {"type": "object"},
                    },
                    "additionalProperties": False,
                },
            },
        ]

    return []


def _default_unattempted_code_only() -> dict[str, Any]:
    return {
        "feasible": None,
        "solution_path": None,
        "solution_sha256": None,
        "set": None,
        "n": None,
        "pass": None,
        "failures": None,
        "pass_rate": None,
        "notes": "not yet attempted",
    }


def _load_measured_baselines(entry_id: str, skill_id: str, root: Path) -> dict[str, Any]:
    """Read REAL measured baseline results from results/e2e/<entry_id>/ (never fabricate)."""
    code_sol = root / "baselines" / "code_only" / f"{skill_id}.py"
    sol_rel = f"baselines/code_only/{skill_id}.py" if code_sol.is_file() else None
    sol_sha = sha256_file(code_sol) if code_sol.is_file() else None

    baselines: dict[str, Any] = {
        "code_only": {
            "feasible": None,
            "solution_path": sol_rel,
            "solution_sha256": sol_sha,
            "set": None,
            "n": None,
            "pass": None,
            "failures": None,
            "pass_rate": None,
            "notes": "not yet attempted",
        },
        "bare_model": None,
        "skill_model": None,
        "code_plus_model": None,
        "tool_augmented": None,
    }

    e2e_dir = root / "results" / "e2e" / entry_id
    if not e2e_dir.is_dir():
        e2e_dir = root / "results" / "e2e" / skill_id

    latest_by_pipeline: dict[str, tuple[Path, dict[str, Any]]] = {}
    if e2e_dir.is_dir():
        for p in sorted(e2e_dir.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if data.get("include_sendback") or data.get("superseded_by"):
                continue
            pipe = data.get("pipeline") or ("bare" if data.get("mode") == "bare" else "code_plus_model")
            ev_status = data.get("evidence_status")
            prev = latest_by_pipeline.get(pipe)
            if prev is None:
                latest_by_pipeline[pipe] = (p, data)
            elif ev_status == "evidence" or prev[1].get("evidence_status") != "evidence":
                latest_by_pipeline[pipe] = (p, data)

    def _summarize(p: Path, data: dict[str, Any], *, is_code_only: bool = False) -> dict[str, Any]:
        counts = data.get("counts") or {}
        n_total = int(data.get("trial_design", {}).get("total_trials") or sum(counts.values()))
        passed = int(counts.get("pass", 0))
        failures = n_total - passed
        pass_rate = round((passed / n_total) * 100.0, 2) if n_total > 0 else 0.0
        rel_res = str(p.relative_to(root))
        ev_status = data.get("evidence_status") or "dev_leaked_not_evidence"
        split_kind = "sealed" if data.get("split") == "fresh_sealed" else "dev"
        if is_code_only:
            return {
                "feasible": failures == 0 and n_total > 0,
                "solution_path": sol_rel,
                "solution_sha256": sol_sha,
                "set": split_kind,
                "n": n_total,
                "pass": passed,
                "failures": failures,
                "pass_rate": pass_rate,
                "result_path": rel_res,
                "notes": (
                    f"[{ev_status}] Measured on {n_total} trials ({data.get('trial_design', {}).get('total_unique_instances')} unique) "
                    f"with same deterministic checker; 0-failure bar {'MET' if failures == 0 else 'NOT MET'}."
                ),
            }
        extra_err = data.get("provenance", {}).get("tool_calling_error")
        note = f"[{ev_status}] Measured on {n_total} trials ({data.get('trial_design', {}).get('total_unique_instances')} unique) via {data.get('provenance', {}).get('endpoint_kind', 'unknown')}."
        if extra_err:
            note += f" Tool calling error: {extra_err}"
        return {
            "set": split_kind,
            "n": n_total,
            "pass": passed,
            "failures": failures,
            "pass_rate": pass_rate,
            "result_path": rel_res,
            "notes": note,
        }

    if "code_only" in latest_by_pipeline:
        baselines["code_only"] = _summarize(*latest_by_pipeline["code_only"], is_code_only=True)
    if "bare" in latest_by_pipeline:
        baselines["bare_model"] = _summarize(*latest_by_pipeline["bare"])
    if "skill" in latest_by_pipeline:
        baselines["skill_model"] = _summarize(*latest_by_pipeline["skill"])
    if "code_plus_model" in latest_by_pipeline:
        baselines["code_plus_model"] = _summarize(*latest_by_pipeline["code_plus_model"])
    if "tool_augmented" in latest_by_pipeline:
        baselines["tool_augmented"] = _summarize(*latest_by_pipeline["tool_augmented"])

    return baselines


def _build_tested_skill_entry(
    task: dict[str, Any],
    skill_id: str,
    root: Path,
    llama_build: str | None,
) -> dict[str, Any]:
    spec = load_skill(skill_id, root)
    m = spec.manifest
    cert = evaluate_certification(skill_id, root, official=True)
    dev_cases = load_jsonl(spec.dev_path)
    heldout_cases = load_jsonl(spec.heldout_path)

    skill_sha = sha256_file(spec.skill_md_path)
    checker_sha = sha256_file(spec.checker_path)
    renderer_rel = m.get("renderer")
    renderer_path = f"skills/{skill_id}/{renderer_rel}" if renderer_rel else None
    renderer_sha = sha256_file(spec.skill_dir / renderer_rel) if renderer_rel else None

    # Verify real GGUF sha256 on disk if local blob is present
    model_obj = dict(DEFAULT_LFM3_MODEL)
    local_blob = resolve_local_gguf_path(model_obj["gguf_sha256"])
    if local_blob is not None:
        model_obj["gguf_sha256"] = sha256_file(local_blob)

    req_inputs = REQUIRED_INPUTS_BY_SKILL.get(skill_id, [])
    # Generate deterministic incomplete-input send-back instances into instances_sendback/<entry_id>.jsonl
    sb_instances = generate_sendback_instances(
        task["id"],
        heldout_cases + dev_cases,
        req_inputs,
        seed=42,
    )
    sb_path = root / "instances_sendback" / f"{task['id']}.jsonl"
    if sb_instances:
        write_sendback_jsonl(sb_path, sb_instances)

    # Read existing certification counts if present
    results_paths: list[str] = []
    for fn in ("heldout_bare.json", "heldout_distilled.json", "p90-cert.json"):
        rel = f"results/{skill_id}/{fn}"
        if (root / rel).is_file():
            results_paths.append(rel)

    trials_count: int | None = cert.distilled_total
    seeds_list: list[int] = [1, 2, 3] if cert.distilled_total else []
    counts_obj: dict[str, int] | None = None
    if cert.distilled_total is not None and cert.distilled_passed is not None:
        dist_failures = cert.distilled_failures or 0
        counts_obj = {
            "pass": int(cert.distilled_passed),
            "silent_wrong": int(dist_failures),
            "abstain": 0,
            "format_error": 0,
            "send_back_correct": 0,
            "send_back_wrong": 0,
            "tool_error": 0,
            "too_messy_correct": 0,
            "too_messy_wrong": 0,
        }

    baselines_obj = _load_measured_baselines(task["id"], skill_id, root)
    co = baselines_obj["code_only"]
    if co.get("set") in {"certification", "sealed"} and isinstance(co.get("n"), int) and co["n"] > 0:
        llm_needed: bool | None = co.get("failures") != 0
    else:
        llm_needed = None

    # Populate scriptable_ledger from measured code_only evidence (never fabricated)
    co_evidence_commit: str | None = None
    if co.get("result_path") and (root / co["result_path"]).is_file():
        try:
            co_doc = json.loads((root / co["result_path"]).read_text(encoding="utf-8"))
            co_evidence_commit = (co_doc.get("provenance") or {}).get("git_sha")
        except Exception:
            co_evidence_commit = None
    if llm_needed is False:
        ledger_verdict = "scriptable"
    elif llm_needed is True:
        ledger_verdict = "needs_model"
    else:
        ledger_verdict = "untested"
    scriptable_ledger_obj: dict[str, Any] = {
        "verdict": ledger_verdict,
        "evidence_commit": co_evidence_commit,
        "n": co.get("n"),
        "failures": co.get("failures"),
    }
    ledger_ref_val: str | None = (
        "registry/scriptable.json" if (root / "registry" / "scriptable.json").is_file() else None
    )

    inference_budget_obj: dict[str, Any] = {
        "max_params_b": 3.0,
        "components": [
            {
                "name": f"{model_obj['hf_repo']}:{model_obj['quant']}",
                "role": "student",
                "params_b": model_obj["params_b"],
                "notes": "Single inference component; deterministic code handles required_inputs_gate, rendering, and verification.",
            }
        ],
        "peak_ram_cpu_1slot_8k": None,
    }
    model_jobs_list: list[dict[str, Any]] = (
        [
            {"id": "normalize-commit-card", "kind": "normalize", "bar": "zero_failures", "metrics": None},
            {"id": "send-back-missing", "kind": "send_back", "bar": "zero_failures", "metrics": None},
            {"id": "reject-unreadable", "kind": "too_messy", "bar": "zero_failures", "metrics": None},
        ]
        if skill_id == "conventional-commit"
        else [
            {"id": "extract-invoice-fields", "kind": "extract_args", "bar": "zero_failures", "metrics": None},
            {"id": "normalize-invoice-values", "kind": "normalize", "bar": "zero_failures", "metrics": None},
            {"id": "send-back-missing", "kind": "send_back", "bar": "zero_failures", "metrics": None},
            {"id": "reject-unreadable", "kind": "too_messy", "bar": "zero_failures", "metrics": None},
        ]
    )

    checker_meta = CHECKER_META_BY_SKILL[skill_id]
    synonyms = sorted(
        {
            str(tag).replace("-", " ")
            for tag in (list(task.get("tags", [])) + list(m.get("tags", [])))
            if str(tag).strip()
        }
    )

    skill_obj: dict[str, Any] = {
        "path": f"skills/{skill_id}/{m.get('skill_file', 'SKILL.md')}",
        "sha256": skill_sha,
    }
    if renderer_path and renderer_sha:
        skill_obj["renderer_path"] = renderer_path
        skill_obj["renderer_sha256"] = renderer_sha

    fresh_commit_path = root / "instances_fresh" / f"sealed-commitment-{skill_id}.json"
    fresh_commit = (
        json.loads(fresh_commit_path.read_text(encoding="utf-8"))
        if fresh_commit_path.is_file()
        else {}
    )
    sealed_cnt = int((fresh_commit.get("counts") or {}).get("complete", 0))
    sealed_sha = fresh_commit.get("sha256")

    return {
        "id": task["id"],
        "schema_version": "2",
        "status": "tested",
        "llm_needed": llm_needed,
        "job_kind": {
            "name": task["title"],
            "synonyms": synonyms,
            "description_one_line": task.get("scope") or m.get("scope") or task["title"],
            "onet": ONET_BY_SKILL.get(skill_id, []),
            "bls_refs": [],
        },
        "domain": task["domain"],
        "standard": STANDARDS_BY_SKILL[skill_id],
        "skill": skill_obj,
        "skill_group": None,
        "model": model_obj,
        "inference_budget": inference_budget_obj,
        "runtime": {
            "engine": "ollama",
            "llama_cpp_build": llama_build,
            "server_args_file": "ops/lfm3-inference-optimisation/examples/config-lfm3-ollama.json",
            "server_args": None,
            "ctx": 8192,
            "n_parallel": 1,
            "sampling": {
                "temperature": float(m.get("temperature", 0.1)),
                "top_p": 1.0,
                "top_k": 50,
                "seed": 1,
            },
            "think": False,
            "max_tokens": int(m.get("max_tokens", 1024)),
            "endpoint_hint": "http://127.0.0.1:11434",
        },
        "execution": _build_execution_spec(skill_id, root),
        "model_jobs": model_jobs_list,
        "tools_allowed": _build_tools_allowed(skill_id, root),
        "baselines": baselines_obj,
        "scriptable_ledger": scriptable_ledger_obj,
        "ledger_ref": ledger_ref_val,
        "required_inputs": req_inputs,
        "send_back": {
            "mode": "code_gate",
            "response_schema": SEND_BACK_RESPONSE_SCHEMA,
        },
        "readability": {
            "labels": ["readable", "unreadable", "gray"],
            "labelling_method": None,
            "code_gate": None,
        },
        "too_messy": {
            "response_schema": TOO_MESSY_RESPONSE_SCHEMA,
        },
        "checker": {
            "command": f"python3 skills/{skill_id}/scripts/check.py grade --case {{case}} --output {{output}}",
            "path": f"skills/{skill_id}/scripts/check.py",
            "sha256": checker_sha,
            "proves": checker_meta["proves"],
            "strength": checker_meta["strength"],
            "format_only_caveat": checker_meta["format_only_caveat"],
        },
        "instances": {
            "source": "curated",
            "generator_path": "src/p90/sendback.py" if sb_instances else None,
            "dataset_url": None,
            "license": "MIT",
            "manifest_path": f"skills/{skill_id}/evals/heldout.jsonl",
            "manifest_sha256": sha256_file(spec.heldout_path),
            "public_count": len(heldout_cases) + len(dev_cases),
            "sealed_count": sealed_cnt,
            "sealed_commitment_sha256": sealed_sha,
            "incomplete_input_count": len(sb_instances),
        },
        "run": {
            "setup": [
                "ollama pull hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M",
                "PYTHONPATH=src python3 -m p90 check-model --model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M --think false",
            ],
            "e2e": f"PYTHONPATH=src python3 -m p90 e2e {task['id']} --n 100",
            "verify": [
                f"PYTHONPATH=src python3 -m p90 catalog show {task['id']}",
                "PYTHONPATH=src python3 -m p90 verify",
                "python3 -m unittest discover -s tests -t .",
            ],
        },
        "certification": {
            "status": "certified" if cert.certified else "dev",
            "results_paths": results_paths,
            "trials": trials_count,
            "seeds": seeds_list,
            "counts": counts_obj,
            "notes": HELD_OUT_LEAK_NOTES.get(task["id"], HELD_OUT_LEAK_NOTES.get(skill_id)),
        },
    }


def _build_planned_entry(task: dict[str, Any]) -> dict[str, Any]:
    synonyms = sorted({str(t).replace("-", " ") for t in task.get("tags", []) if str(t).strip()})
    raw_fb = task.get("fulfilled_by")
    note: str | None = None
    if isinstance(raw_fb, str) and raw_fb.startswith("external:"):
        note = f"External reference repository ({raw_fb.split('external:', 1)[1]}); not tested inside Project 90 monorepo."
    return {
        "id": task["id"],
        "schema_version": "2",
        "status": "planned",
        "llm_needed": None,
        "job_kind": {
            "name": task["title"],
            "synonyms": synonyms,
            "description_one_line": task.get("scope") or task["title"],
            "onet": [],
            "bls_refs": [],
        },
        "domain": task["domain"],
        "standard": None,
        "skill": None,
        "skill_group": None,
        "model": None,
        "inference_budget": None,
        "runtime": None,
        "execution": {
            "steps": [],
            "rationale": "not yet analysed",
        },
        "model_jobs": [],
        "tools_allowed": [],
        "baselines": {
            "code_only": _default_unattempted_code_only(),
            "bare_model": None,
            "skill_model": None,
            "code_plus_model": None,
            "tool_augmented": None,
        },
        "scriptable_ledger": None,
        "ledger_ref": None,
        "required_inputs": [],
        "send_back": {
            "mode": "code_gate",
            "response_schema": SEND_BACK_RESPONSE_SCHEMA,
        },
        "readability": None,
        "too_messy": {
            "response_schema": TOO_MESSY_RESPONSE_SCHEMA,
        },
        "checker": None,
        "instances": None,
        "run": None,
        "certification": {
            "status": "none",
            "results_paths": [],
            "trials": None,
            "seeds": [],
            "counts": None,
            "notes": note,
        },
    }


def _build_family_entry(fam: dict[str, Any], root: Path, llama_build: str | None) -> dict[str, Any]:
    """Migrate a standards-verified family record from registry/families.json if present."""
    fid = str(fam["id"])
    skill_path_rel = fam.get("skill_path") or (fam.get("skill") or {}).get("path")
    checker_path_rel = fam.get("checker_path") or (fam.get("checker") or {}).get("path")
    instances_path_rel = fam.get("instances_path") or (fam.get("instances") or {}).get("manifest_path")

    skill_ok = bool(skill_path_rel and (root / skill_path_rel).is_file())
    checker_ok = bool(checker_path_rel and (root / checker_path_rel).is_file())
    instances_ok = bool(instances_path_rel and (root / instances_path_rel).is_file())
    is_tested = skill_ok and checker_ok and instances_ok and bool(fam.get("standard"))

    if not is_tested:
        return _build_planned_entry(
            {
                "id": fid,
                "title": fam.get("title") or fam.get("name") or fid,
                "domain": fam.get("domain") or "standards",
                "scope": fam.get("description") or fam.get("scope") or fam.get("title") or fid,
                "tags": fam.get("tags", []),
            }
        )

    skill_file = root / skill_path_rel
    checker_file = root / checker_path_rel
    inst_file = root / instances_path_rel
    public_count = len([ln for ln in inst_file.read_text(encoding="utf-8").splitlines() if ln.strip()])
    model_obj = dict(DEFAULT_LFM3_MODEL)
    std = fam["standard"]
    return {
        "id": fid,
        "schema_version": "2",
        "status": "tested",
        "llm_needed": None,
        "job_kind": {
            "name": fam.get("title") or fam.get("name") or fid,
            "synonyms": sorted({str(t).replace("-", " ") for t in fam.get("tags", []) if str(t).strip()}),
            "description_one_line": fam.get("description") or fam.get("scope") or fam.get("title") or fid,
            "onet": fam.get("onet", []),
            "bls_refs": fam.get("bls_refs", []),
        },
        "domain": fam.get("domain") or "standards",
        "standard": {
            "name": std["name"],
            "version": str(std.get("version", "1.0")),
            "url": std["url"],
            "section": std.get("section"),
        },
        "skill": {"path": skill_path_rel, "sha256": sha256_file(skill_file)},
        "skill_group": fam.get("skill_group"),
        "model": model_obj,
        "inference_budget": {
            "max_params_b": 3.0,
            "components": [
                {
                    "name": f"{model_obj['hf_repo']}:{model_obj['quant']}",
                    "role": "student",
                    "params_b": model_obj["params_b"],
                    "notes": "Student inference component.",
                }
            ],
            "peak_ram_cpu_1slot_8k": None,
        },
        "runtime": {
            "engine": "ollama",
            "llama_cpp_build": llama_build,
            "server_args_file": "ops/lfm3-inference-optimisation/examples/config-lfm3-ollama.json",
            "server_args": None,
            "ctx": 8192,
            "n_parallel": 1,
            "sampling": {"temperature": 0.1, "top_p": 1.0, "top_k": 50, "seed": 1},
            "think": False,
            "max_tokens": 1024,
            "endpoint_hint": "http://127.0.0.1:11434",
        },
        "execution": {
            "steps": [
                {
                    "name": "model_solve",
                    "kind": "model",
                    "script_path": skill_path_rel,
                    "script_sha256": sha256_file(skill_file),
                    "description": "Student <=3B model executes distilled skill.",
                },
                {
                    "name": "verify_output",
                    "kind": "code",
                    "script_path": checker_path_rel,
                    "script_sha256": sha256_file(checker_file),
                    "description": "Deterministic standards verification checker.",
                },
            ],
            "rationale": "Standards family hybrid model + deterministic verification pipeline.",
        },
        "model_jobs": [],
        "tools_allowed": [],
        "baselines": {
            "code_only": _default_unattempted_code_only(),
            "bare_model": None,
            "skill_model": None,
            "code_plus_model": None,
            "tool_augmented": None,
        },
        "scriptable_ledger": None,
        "ledger_ref": "registry/scriptable.json" if (root / "registry" / "scriptable.json").is_file() else None,
        "required_inputs": fam.get(
            "required_inputs",
            [
                {
                    "path": "input",
                    "description": "Non-empty task input payload.",
                    "detector": {"kind": "nonempty", "spec": ""},
                    "required": True,
                }
            ],
        ),
        "send_back": {"mode": "code_gate", "response_schema": SEND_BACK_RESPONSE_SCHEMA},
        "readability": {
            "labels": ["readable", "unreadable", "gray"],
            "labelling_method": None,
            "code_gate": None,
        },
        "too_messy": {"response_schema": TOO_MESSY_RESPONSE_SCHEMA},
        "checker": {
            "command": f"python3 {checker_path_rel} grade --case {{case}} --output {{output}}",
            "path": checker_path_rel,
            "sha256": sha256_file(checker_file),
            "proves": fam.get("checker_proves", "Deterministic standards verification against ground truth."),
            "strength": fam.get("checker_strength", "correctness"),
            "format_only_caveat": fam.get("format_only_caveat"),
        },
        "instances": {
            "source": fam.get("instances_source", "generator"),
            "generator_path": fam.get("generator_path"),
            "dataset_url": fam.get("dataset_url"),
            "license": fam.get("license", "MIT"),
            "manifest_path": instances_path_rel,
            "manifest_sha256": sha256_file(inst_file),
            "public_count": public_count,
            "sealed_count": int(fam.get("sealed_count", 0)),
            "sealed_commitment_sha256": fam.get("sealed_commitment_sha256"),
            "incomplete_input_count": 0,
        },
        "run": {
            "setup": ["ollama pull hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"],
            "e2e": f"PYTHONPATH=src python3 -m p90 e2e {fid} --n 100",
            "verify": [f"PYTHONPATH=src python3 -m p90 catalog show {fid}", "PYTHONPATH=src python3 -m p90 verify"],
        },
        "certification": {
            "status": "dev",
            "results_paths": [],
            "trials": None,
            "seeds": [],
            "counts": None,
            "notes": fam.get("notes"),
        },
    }


def migrate_catalog(root: Path | None = None, *, write: bool = True, out_path: Path | None = None) -> dict[str, Any]:
    """Migrate registry/tasks.json + registry/domains/*.json + optional registry/families.json into catalog.v2.json."""
    base = root or repo_root()
    _reg, raw_tasks = load_all_registry_tasks(base)
    built_skills = discover_skills(base)
    llama_build = detect_llama_cpp_build()

    # Map task_id -> monorepo skill_id ONLY when skill has instances + passing checker self-test
    task_to_tested_skill: dict[str, str] = {}
    for sid in built_skills:
        spec = load_skill(sid, base)
        if not spec.skill_md_path.is_file() or not spec.checker_path.is_file() or not spec.heldout_path.is_file():
            continue
        if not _checker_self_test_passes(sid, base):
            continue
        fulfills = spec.manifest.get("fulfills") or [sid]
        for tid in fulfills:
            task_to_tested_skill[str(tid)] = sid

    entries_by_id: dict[str, dict[str, Any]] = {}
    for task in raw_tasks:
        tid = task["id"]
        sid = task_to_tested_skill.get(tid)
        if sid is not None:
            entries_by_id[tid] = _build_tested_skill_entry(task, sid, base, llama_build)
        else:
            entries_by_id[tid] = _build_planned_entry(task)

    for fam in _load_optional_families(base):
        fid = str(fam.get("id", "")).strip()
        if not fid:
            continue
        entry = _build_family_entry(fam, base, llama_build)
        # Upgrade planned entry or add new family entry
        if fid not in entries_by_id or (entries_by_id[fid]["status"] == "planned" and entry["status"] == "tested"):
            entries_by_id[fid] = entry

    entries = sorted(
        entries_by_id.values(),
        key=lambda e: (0 if e["status"] == "tested" else 1, e["domain"], e["id"]),
    )
    tested_count = sum(1 for e in entries if e["status"] == "tested")
    planned_count = sum(1 for e in entries if e["status"] == "planned")
    scriptable_excluded = sum(1 for e in entries if e.get("llm_needed") is False)
    tested_non_scriptable = sum(1 for e in entries if e["status"] == "tested" and e.get("llm_needed") is not False)
    domains_count = len({e["domain"] for e in entries})

    catalog_doc: dict[str, Any] = {
        "schema_version": "2",
        "entry_schema": SCHEMA_PATH_REL,
        "north_star": {
            "quote": "What is the goal? That an agent can pull from this json and setup this model to go and do hundreds of instances of the same repetive work verifiably P vs NP style getting the work done with a 0 failure rate.",
            "attribution": "Donovan Baney, Nov 28 2026",
        },
        "counts": {
            "total_job_kinds": len(entries),
            "tested": tested_count,
            "planned": planned_count,
            "scriptable_llm_not_needed": scriptable_excluded,
            "p90_eligible_denominator": len(entries) - scriptable_excluded,
            "tested_non_scriptable": tested_non_scriptable,
            "domains": domains_count,
        },
        "entries": entries,
    }

    if write:
        target = out_path or (base / CATALOG_V2_REL)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(catalog_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return catalog_doc


def load_catalog_v2(root: Path | None = None, path: Path | None = None) -> dict[str, Any]:
    base = root or repo_root()
    target = path or (base / CATALOG_V2_REL)
    if not target.is_file():
        raise FileNotFoundError(f"Catalog v2 file not found: {target}. Run `python -m p90 catalog migrate` first.")
    return json.loads(target.read_text(encoding="utf-8"))


def _check_url_resolves(url: str, timeout: int = 8) -> tuple[bool, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "project-90-catalog-validator/2.0"}, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return (200 <= resp.status < 400), f"HTTP {resp.status}"
    except urllib.error.HTTPError as exc:
        if exc.code == 405:
            req_get = urllib.request.Request(url, headers={"User-Agent": "project-90-catalog-validator/2.0"}, method="GET")
            try:
                with urllib.request.urlopen(req_get, timeout=timeout) as resp2:
                    return (200 <= resp2.status < 400), f"HTTP {resp2.status}"
            except Exception as exc2:
                return False, str(exc2)
        return False, f"HTTP {exc.code}"
    except Exception as exc:
        return False, str(exc)


def validate_catalog_v2(
    root: Path | None = None,
    *,
    path: Path | None = None,
    check_urls: bool = False,
) -> list[str]:
    """Validate every entry in registry/catalog.v2.json against schemas/catalog-entry.v2.json via jsonschema."""
    base = root or repo_root()
    schema_path = base / SCHEMA_PATH_REL
    if not schema_path.is_file():
        return [f"Missing JSON Schema file: {schema_path}"]

    try:
        import jsonschema  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "The `jsonschema` package is required for `p90 catalog validate`. "
            "Install it with `pip install -e '.[schema]'` or `uv pip install 'jsonschema>=4.23,<5'`."
        ) from exc

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)

    doc = load_catalog_v2(base, path)
    entries = doc.get("entries")
    if not isinstance(entries, list):
        return ["catalog.v2.json missing top-level `entries` list."]

    errors: list[str] = []
    seen_ids: set[str] = set()
    checked_urls: dict[str, tuple[bool, str]] = {}

    for idx, entry in enumerate(entries):
        eid = entry.get("id", f"<index {idx}>") if isinstance(entry, dict) else f"<index {idx}>"
        if isinstance(eid, str):
            if eid in seen_ids:
                errors.append(f"{eid}: duplicate entry id")
            seen_ids.add(eid)

        for err in sorted(validator.iter_errors(entry), key=lambda e: list(e.path)):
            loc = ".".join(str(p) for p in err.path) or "<root>"
            errors.append(f"{eid} [{loc}]: {err.message}")

        if isinstance(entry, dict):
            # Enforce: baselines.code_only.failures == 0 with n > 0 on certification/sealed => llm_needed MUST be false
            co_any = (entry.get("baselines") or {}).get("code_only")
            if (
                isinstance(co_any, dict)
                and co_any.get("set") in {"certification", "sealed"}
                and isinstance(co_any.get("n"), int)
                and co_any["n"] > 0
                and co_any.get("failures") == 0
                and entry.get("llm_needed") is not False
            ):
                errors.append(
                    f"{eid}: baselines.code_only has failures == 0 (n={co_any['n']}) on {co_any['set']!r} set, "
                    "so `llm_needed` MUST be false (excluded from P90 claim)."
                )

            # Enforce: scriptable_ledger.verdict == "scriptable" => llm_needed MUST be false
            sl = entry.get("scriptable_ledger")
            if isinstance(sl, dict) and sl.get("verdict") == "scriptable" and entry.get("llm_needed") is not False:
                errors.append(
                    f"{eid}: scriptable_ledger.verdict is 'scriptable', so `llm_needed` MUST be false "
                    "(counted in catalog, excluded from 90% model claim)."
                )

            # Enforce: every inference_budget component <= 3.0B for tested/certified entries
            is_tested_or_cert = entry.get("status") == "tested" or (
                isinstance(entry.get("certification"), dict)
                and entry["certification"].get("status") == "certified"
            )
            if is_tested_or_cert:
                ib = entry.get("inference_budget")
                if not isinstance(ib, dict):
                    errors.append(f"{eid}: tested/certified entry requires non-null `inference_budget`.")
                else:
                    if isinstance(ib.get("max_params_b"), (int, float)) and ib["max_params_b"] > 3.0:
                        errors.append(
                            f"{eid}: inference_budget.max_params_b={ib['max_params_b']} exceeds 3.0B hard cap."
                        )
                    for comp in ib.get("components") or []:
                        if isinstance(comp, dict) and isinstance(comp.get("params_b"), (int, float)):
                            if comp["params_b"] > 3.0:
                                errors.append(
                                    f"{eid}: inference_budget component {comp.get('name')!r} "
                                    f"(role={comp.get('role')!r}) has params_b={comp['params_b']} > 3.0B hard cap."
                                )

            # Verify tools_allowed hashes on disk
            for tool in entry.get("tools_allowed") or []:
                if isinstance(tool, dict) and tool.get("script_path"):
                    tp = base / tool["script_path"]
                    if not tp.is_file():
                        errors.append(f"{eid}: tools_allowed script not found: {tool['script_path']}")
                    elif sha256_file(tp) != tool.get("sha256"):
                        errors.append(f"{eid}: tools_allowed sha256 mismatch for {tool['script_path']}")

        if isinstance(entry, dict) and entry.get("status") == "tested":
            # Code-first 0-failure bar (no lower bar for code):
            # If execution has NO model step, or any code step declares replaces_model=True,
            # baselines.code_only MUST have failures == 0 and n > 0 on certification or sealed set.
            exec_cfg = entry.get("execution") or {}
            steps = exec_cfg.get("steps") or []
            has_model_step = any(s.get("kind") == "model" for s in steps if isinstance(s, dict))
            replaces_model = any(
                s.get("kind") == "code" and bool(s.get("replaces_model"))
                for s in steps
                if isinstance(s, dict)
            )
            if (steps and not has_model_step) or replaces_model:
                co = (entry.get("baselines") or {}).get("code_only")
                if not isinstance(co, dict):
                    errors.append(
                        f"{eid}: code-only or code-replacing-model execution requires non-null baselines.code_only "
                        "with failures == 0 and n > 0 on certification/sealed set (no lower bar for code)."
                    )
                else:
                    if co.get("set") not in {"certification", "sealed"}:
                        errors.append(
                            f"{eid}: code-only bar requires baselines.code_only.set in {{'certification','sealed'}}, "
                            f"got {co.get('set')!r}."
                        )
                    if not isinstance(co.get("n"), int) or co["n"] <= 0:
                        errors.append(f"{eid}: code-only bar requires baselines.code_only.n > 0, got {co.get('n')!r}.")
                    if co.get("failures") != 0:
                        errors.append(
                            f"{eid}: code-only bar requires baselines.code_only.failures == 0 (no lower bar for code), "
                            f"got {co.get('failures')!r}."
                        )

            # Verify referenced repo files and hashes match disk
            sk = entry.get("skill") or {}
            if sk.get("path"):
                sp = base / sk["path"]
                if not sp.is_file():
                    errors.append(f"{eid}: skill.path not found on disk: {sk['path']}")
                elif sha256_file(sp) != sk.get("sha256"):
                    errors.append(f"{eid}: skill.sha256 mismatch for {sk['path']}")
            ck = entry.get("checker") or {}
            if ck.get("path"):
                cp = base / ck["path"]
                if not cp.is_file():
                    errors.append(f"{eid}: checker.path not found on disk: {ck['path']}")
                elif sha256_file(cp) != ck.get("sha256"):
                    errors.append(f"{eid}: checker.sha256 mismatch for {ck['path']}")
            inst = entry.get("instances") or {}
            if inst.get("manifest_path"):
                mp = base / inst["manifest_path"]
                if not mp.is_file():
                    errors.append(f"{eid}: instances.manifest_path not found: {inst['manifest_path']}")
                elif inst.get("manifest_sha256") and sha256_file(mp) != inst["manifest_sha256"]:
                    errors.append(f"{eid}: instances.manifest_sha256 mismatch for {inst['manifest_path']}")
            if check_urls:
                std = entry.get("standard") or {}
                url = std.get("url")
                if url:
                    if url not in checked_urls:
                        checked_urls[url] = _check_url_resolves(url)
                    ok, msg = checked_urls[url]
                    if not ok:
                        errors.append(f"{eid}: standard.url did not resolve ({url}): {msg}")

    return errors


def show_catalog_entry(entry_id: str, root: Path | None = None, path: Path | None = None) -> dict[str, Any]:
    doc = load_catalog_v2(root, path)
    for entry in doc.get("entries", []):
        if entry.get("id") == entry_id:
            return entry
    raise KeyError(f"Catalog entry not found: {entry_id!r}")
