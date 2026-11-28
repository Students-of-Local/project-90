#!/usr/bin/env python3
"""LFM3-1.7B toolkit routing & bundled script-runner binary classifier evaluator.

Modes:
1. --mode binary-classifier (default):
   Uses the ONE bundled script-runner skill (`toolkits/script-runner/`) + BM25 catalog
   candidate lookup (`retrieve_candidates`) on held-out MESSY tasks containing BOTH:
   - Positives: scriptable messy-variant families
   - Negatives: needs_model messy-variant families
   Measures separately:
   - false_accepts (declined-needed routed to a script + positive routed to wrong script)
   - false_rejects (positive scriptable task declined)
   - true_accepts + arg-fill / end-to-end checker pass rate
   - true_rejects (negative task properly declined)
   - retriever_recall_at_k (gold op in BM25 top-k candidates)

2. --mode toolkit:
   Per-toolkit routing evaluation arm against toolkits/<toolkit>/SKILL.md + calc.py.

Never starts, stops, or reconfigures any inference server.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
from scripts.p90_families import INSTANCES_DIR, get_sealed_dir, load_checker, load_jsonl  # noqa: E402
from scripts.p90_messy import messy_families  # noqa: E402
from toolkits._base import FAMILY_TO_TOOLKIT, TOOLKIT_SPEC  # noqa: E402
from toolkits.script_runner_loader import load_script_runner  # noqa: E402

InferFn = Callable[[str, str, int, int], str]


def _git_short_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _call_openai_chat(endpoint: str, model: str, system_prompt: str, user_prompt: str, seed: int, max_tokens: int) -> str:
    url = endpoint.rstrip("/") + "/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.1,
        "top_k": 50,
        "seed": seed,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"]).strip()


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    m = re.search(r"\{.*\}", s, re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None
    return None


def _load_toolkit_calc(toolkit_id: str) -> Any:
    import importlib.util

    path = REPO_ROOT / "toolkits" / toolkit_id / "calc.py"
    spec = importlib.util.spec_from_file_location(f"p90_route_tk_{toolkit_id.replace('-', '_')}", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_classifier_user_prompt(input_obj: dict[str, Any], candidates: list[dict[str, Any]]) -> str:
    cand_lines = []
    for c in candidates:
        req = ", ".join(c.get("required_inputs", []))
        cand_lines.append(f"- op={c['id']} | title={c['title']} | required_inputs=[{req}] | {c['description']}")
    text_body = input_obj.get("text") if isinstance(input_obj, dict) and input_obj.get("variant") == "messy" else json.dumps(input_obj, ensure_ascii=False)
    return (
        "Candidate deterministic script operations (from toolkits/script-runner/catalog.json):\n"
        + "\n".join(cand_lines)
        + "\n\nIncoming task input:\n"
        + str(text_body)
        + "\n\nRespond with ONLY one JSON object: "
        '{"decision":"run","op":"<op_id>","args":{...}} OR {"decision":"decline","reason":"<short>"}.'
    )


def score_binary_classifier_case(
    *,
    fid: str,
    case: dict[str, Any],
    is_positive: bool,
    gold_op: str | None,
    candidates: list[dict[str, Any]],
    raw_model_output: str,
    runner_mod: Any,
    checker_mod: Any,
    catalog: dict[str, Any],
) -> dict[str, Any]:
    """Deterministically grade one binary routing decision + arg-fill execution."""
    cand_ids = [c["id"] for c in candidates]
    recalled = (gold_op in cand_ids) if (is_positive and gold_op) else None

    obj = _extract_json_object(raw_model_output)
    if not isinstance(obj, dict) or obj.get("decision") not in {"run", "decline"}:
        return {
            "outcome": "parse_error_positive" if is_positive else "parse_error_negative",
            "recalled": recalled,
            "checker_class": "format_error",
            "routed_op": None,
        }

    decision = obj["decision"]
    if not is_positive:
        if decision == "decline":
            return {"outcome": "true_reject", "recalled": None, "checker_class": None, "routed_op": None}
        return {
            "outcome": "false_accept_negative",
            "recalled": None,
            "checker_class": None,
            "routed_op": obj.get("op"),
        }

    # Positive (scriptable family)
    if decision == "decline":
        return {"outcome": "false_reject", "recalled": recalled, "checker_class": None, "routed_op": None}

    routed_op = str(obj.get("op", ""))
    routed_args = obj.get("args")
    if routed_op != gold_op:
        return {
            "outcome": "false_accept_wrong_op",
            "recalled": recalled,
            "checker_class": None,
            "routed_op": routed_op,
        }

    if not isinstance(routed_args, dict):
        return {
            "outcome": "true_accept_arg_fail",
            "recalled": recalled,
            "checker_class": "format_error",
            "routed_op": routed_op,
        }

    try:
        out = runner_mod.dispatch(routed_op, routed_args, catalog=catalog)
        cls = checker_mod.classify(case, out)
    except Exception:
        cls = "tool_error"

    if cls in {"pass", "pass_sendback"}:
        return {"outcome": "true_accept_pass", "recalled": recalled, "checker_class": cls, "routed_op": routed_op}
    return {"outcome": "true_accept_arg_fail", "recalled": recalled, "checker_class": cls, "routed_op": routed_op}


def run_binary_classifier(
    *,
    endpoint: str | None,
    model: str,
    variant: str = "messy",
    split: str = "sealed",
    seed: int = 1,
    limit_per_family: int = 2,
    top_k: int = 8,
    max_tokens: int = 512,
    concurrency: int = 1,
    model_sha256: str | None = None,
    server_args: str | None = None,
    infer_fn: InferFn | None = None,
    families_subset: list[str] | None = None,
) -> dict[str, Any]:
    runner = load_script_runner()
    catalog = runner.load_catalog()
    skill_md = (REPO_ROOT / "toolkits" / "script-runner" / "SKILL.md").read_text(encoding="utf-8")

    fam_list = families_subset if families_subset is not None else sorted(messy_families())
    if infer_fn is None:
        if not endpoint:
            raise ValueError("endpoint is required when infer_fn is not supplied")

        def _default_infer(sys_p: str, usr_p: str, s: int, mt: int) -> str:
            return _call_openai_chat(endpoint, model, sys_p, usr_p, seed=s, max_tokens=mt)

        infer_fn = _default_infer

    work_items: list[tuple[str, dict[str, Any], bool, str | None, Any]] = []
    for fid in fam_list:
        chk = load_checker(fid)
        tk_info = FAMILY_TO_TOOLKIT.get(fid)
        is_positive = tk_info is not None
        gold_op = tk_info[1] if tk_info else None

        if split == "sealed":
            base = (get_sealed_dir() / "messy") if variant == "messy" else get_sealed_dir()
        else:
            base = (INSTANCES_DIR / "messy") if variant == "messy" else INSTANCES_DIR
        path = base / f"{fid}.jsonl"
        if not path.is_file():
            continue
        rows = load_jsonl(path)
        if split in {"dev", "pool"}:
            rows = [r for r in rows if r.get("split") == split]
        # Prefer complete cases first, then incomplete, up to limit_per_family
        rows_sorted = sorted(rows, key=lambda r: (1 if r.get("incomplete") else 0, r["id"]))[:limit_per_family]
        for case in rows_sorted:
            work_items.append((fid, case, is_positive, gold_op, chk))

    def _eval_one(item: tuple[str, dict[str, Any], bool, str | None, Any]) -> tuple[str, bool, dict[str, Any]]:
        fid, case, is_positive, gold_op, chk = item
        query_text = case["input"].get("text") if isinstance(case["input"], dict) and case["input"].get("variant") == "messy" else json.dumps(case["input"], ensure_ascii=False)
        cands = runner.retrieve_candidates(str(query_text), catalog, top_k=top_k)
        user_prompt = build_classifier_user_prompt(case["input"], cands)
        raw = infer_fn(skill_md, user_prompt, seed, max_tokens)
        scored = score_binary_classifier_case(
            fid=fid,
            case=case,
            is_positive=is_positive,
            gold_op=gold_op,
            candidates=cands,
            raw_model_output=raw,
            runner_mod=runner,
            checker_mod=chk,
            catalog=catalog,
        )
        return fid, is_positive, scored

    results_list: list[tuple[str, bool, dict[str, Any]]] = []
    if concurrency > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
            results_list = list(pool.map(_eval_one, work_items))
    else:
        for item in work_items:
            results_list.append(_eval_one(item))

    counts = {
        "n": 0,
        "positives_n": 0,
        "negatives_n": 0,
        "true_accepts": 0,
        "true_accept_pass": 0,
        "true_accept_arg_fail": 0,
        "false_accepts": 0,
        "false_accept_negative": 0,
        "false_accept_wrong_op": 0,
        "false_rejects": 0,
        "true_rejects": 0,
        "parse_error_positive": 0,
        "parse_error_negative": 0,
        "retriever_recalled": 0,
    }
    per_family: dict[str, dict[str, Any]] = {}

    for fid, is_pos, sc in results_list:
        counts["n"] += 1
        if is_pos:
            counts["positives_n"] += 1
            if sc["recalled"]:
                counts["retriever_recalled"] += 1
        else:
            counts["negatives_n"] += 1

        oc = sc["outcome"]
        if oc == "true_accept_pass":
            counts["true_accepts"] += 1
            counts["true_accept_pass"] += 1
        elif oc == "true_accept_arg_fail":
            counts["true_accepts"] += 1
            counts["true_accept_arg_fail"] += 1
        elif oc == "false_accept_negative":
            counts["false_accepts"] += 1
            counts["false_accept_negative"] += 1
        elif oc == "false_accept_wrong_op":
            counts["false_accepts"] += 1
            counts["false_accept_wrong_op"] += 1
        elif oc == "false_reject":
            counts["false_rejects"] += 1
        elif oc == "true_reject":
            counts["true_rejects"] += 1
        elif oc in {"parse_error_positive", "parse_error_negative"}:
            counts[oc] += 1

        pf = per_family.setdefault(fid, {"positive": is_pos, "n": 0})
        pf["n"] += 1
        pf[oc] = pf.get(oc, 0) + 1

    pos_n = counts["positives_n"]
    neg_n = counts["negatives_n"]
    ta = counts["true_accepts"]
    n_tot = counts["n"]

    return {
        "mode": "binary_classifier",
        "skill": "toolkits/script-runner/SKILL.md",
        "catalog_operations": catalog["operations_count"],
        "endpoint": endpoint,
        "model": model,
        "model_sha256": model_sha256,
        "server_args": server_args,
        "evidence_commit": _git_short_head(),
        "variant": variant,
        "split": split,
        "seed": seed,
        "top_k": top_k,
        "limit_per_family": limit_per_family,
        "n": n_tot,
        "positives_n": pos_n,
        "negatives_n": neg_n,
        "retriever_recall_at_k": round(100.0 * counts["retriever_recalled"] / pos_n, 2) if pos_n else 0.0,
        "false_accepts": counts["false_accepts"],
        "false_accept_negative": counts["false_accept_negative"],
        "false_accept_wrong_op": counts["false_accept_wrong_op"],
        "false_accept_rate_overall_pct": round(100.0 * counts["false_accepts"] / n_tot, 2) if n_tot else 0.0,
        "false_accept_rate_on_negatives_pct": round(100.0 * counts["false_accept_negative"] / neg_n, 2) if neg_n else 0.0,
        "false_rejects": counts["false_rejects"],
        "false_reject_rate_on_positives_pct": round(100.0 * counts["false_rejects"] / pos_n, 2) if pos_n else 0.0,
        "true_rejects": counts["true_rejects"],
        "true_reject_rate_on_negatives_pct": round(100.0 * counts["true_rejects"] / neg_n, 2) if neg_n else 0.0,
        "true_accepts": ta,
        "true_accept_pass": counts["true_accept_pass"],
        "true_accept_arg_fail": counts["true_accept_arg_fail"],
        "arg_fill_pass_rate_among_true_accepts_pct": round(100.0 * counts["true_accept_pass"] / ta, 2) if ta else 0.0,
        "end_to_end_positive_pass_rate_pct": round(100.0 * counts["true_accept_pass"] / pos_n, 2) if pos_n else 0.0,
        "parse_errors": counts["parse_error_positive"] + counts["parse_error_negative"],
        "per_family": per_family,
        "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def run_routing_arm(
    *,
    toolkit_id: str,
    endpoint: str,
    model: str,
    variant: str,
    split: str,
    seed: int,
    limit_per_family: int,
    model_sha256: str | None,
    server_args: str | None,
) -> dict[str, Any]:
    skill_md = (REPO_ROOT / "toolkits" / toolkit_id / "SKILL.md").read_text(encoding="utf-8")
    calc = _load_toolkit_calc(toolkit_id)
    ops_map = TOOLKIT_SPEC[toolkit_id]

    per_family: dict[str, dict[str, int]] = {}
    tot_n = 0
    tot_pass = 0

    for op_name, fid in ops_map.items():
        chk = load_checker(fid)
        req_paths = list(chk.REQUIRED_INPUTS)
        if split == "sealed":
            base = (get_sealed_dir() / "messy") if variant == "messy" else get_sealed_dir()
        else:
            base = (INSTANCES_DIR / "messy") if variant == "messy" else INSTANCES_DIR
        path = base / f"{fid}.jsonl"
        if not path.is_file():
            continue
        rows = load_jsonl(path)
        if split in {"dev", "pool"}:
            rows = [r for r in rows if r.get("split") == split]
        rows = rows[:limit_per_family]

        counts = {"n": len(rows), "pass": 0, "pass_sendback": 0, "silent_wrong": 0, "wrong_sendback": 0, "abstain": 0, "format_error": 0, "tool_error": 0}
        for case in rows:
            miss = missing_required_inputs(case["input"], req_paths)
            if miss:
                out = json.dumps(make_sendback_expected(miss), ensure_ascii=False, sort_keys=True)
                cls = chk.classify(case, out)
            else:
                user_msg = json.dumps(case["input"], ensure_ascii=False)
                raw = _call_openai_chat(endpoint, model, skill_md, user_msg, seed=seed, max_tokens=512)
                try:
                    call_obj = _extract_json_object(raw) or {}
                    routed_op = str(call_obj["op"])
                    routed_args = call_obj["args"]
                    out = calc.dispatch(routed_op, routed_args)
                    cls = chk.classify(case, out)
                except Exception:
                    cls = "tool_error"
            counts[cls] = counts.get(cls, 0) + 1
            tot_n += 1
            if cls in {"pass", "pass_sendback"}:
                tot_pass += 1
        per_family[fid] = counts

    return {
        "toolkit": toolkit_id,
        "endpoint": endpoint,
        "model": model,
        "model_sha256": model_sha256,
        "server_args": server_args,
        "evidence_commit": _git_short_head(),
        "variant": variant,
        "split": split,
        "seed": seed,
        "n": tot_n,
        "pass": tot_pass,
        "pass_rate": round(100.0 * tot_pass / tot_n, 2) if tot_n else 0.0,
        "per_family": per_family,
        "run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run LFM3 script-runner binary classifier or per-toolkit routing arm")
    ap.add_argument("--mode", choices=["binary-classifier", "toolkit"], default="binary-classifier")
    ap.add_argument("--toolkit", choices=["all", *sorted(TOOLKIT_SPEC.keys())], default="all")
    ap.add_argument("--endpoint", required=True, help="Existing OpenAI-compatible endpoint URL (e.g. http://127.0.0.1:8091)")
    ap.add_argument("--model", default="LFM3-1.7B-Q4_K_M")
    ap.add_argument("--model-sha256", default=None)
    ap.add_argument("--server-args", default=None)
    ap.add_argument("--variant", choices=["messy", "structured"], default="messy")
    ap.add_argument("--split", choices=["dev", "pool", "sealed"], default="sealed")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--limit-per-family", type=int, default=2)
    ap.add_argument("--top-k", type=int, default=8)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    if args.mode == "binary-classifier":
        report: dict[str, Any] = run_binary_classifier(
            endpoint=args.endpoint,
            model=args.model,
            variant=args.variant,
            split=args.split,
            seed=args.seed,
            limit_per_family=args.limit_per_family,
            top_k=args.top_k,
            concurrency=args.concurrency,
            model_sha256=args.model_sha256,
            server_args=args.server_args,
        )
    else:
        tks = sorted(TOOLKIT_SPEC.keys()) if args.toolkit == "all" else [args.toolkit]
        results = [
            run_routing_arm(
                toolkit_id=tk,
                endpoint=args.endpoint,
                model=args.model,
                variant=args.variant,
                split=args.split,
                seed=args.seed,
                limit_per_family=args.limit_per_family,
                model_sha256=args.model_sha256,
                server_args=args.server_args,
            )
            for tk in tks
        ]
        report = {
            "mode": "toolkit",
            "results": results,
            "overall_n": sum(r["n"] for r in results),
            "overall_pass": sum(r["pass"] for r in results),
        }
    text = json.dumps(report, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
