#!/usr/bin/env python3
"""LFM3-1.7B toolkit routing arm evaluator for Project 90 calculator toolkits.

Protocol:
1. Detector-first gate (families/_detector.py): if any required_input is absent,
   returns v2 needs_more_data send-back BEFORE invoking any model.
2. Otherwise prompts an OpenAI-compatible local LFM3 endpoint to route messy/structured
   input to {"op": "<op_name>", "args": {...}} for the target toolkit.
3. Executes toolkits/<toolkit>/calc.py deterministically on the routed op+args.
4. Grades the toolkit output through families/<family>/check.py.

Never starts, stops, or reconfigures any inference server.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402
from scripts.p90_families import INSTANCES_DIR, get_sealed_dir, load_checker, load_jsonl  # noqa: E402
from toolkits._base import TOOLKIT_SPEC  # noqa: E402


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
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"]).strip()


def _load_toolkit_calc(toolkit_id: str) -> Any:
    import importlib.util

    path = REPO_ROOT / "toolkits" / toolkit_id / "calc.py"
    spec = importlib.util.spec_from_file_location(f"p90_route_tk_{toolkit_id.replace('-', '_')}", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
        rows = load_jsonl(base / f"{fid}.jsonl")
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
                    call_obj = json.loads(raw)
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
    ap = argparse.ArgumentParser(description="Run LFM3 toolkit routing evaluation arm")
    ap.add_argument("--toolkit", choices=["all", *sorted(TOOLKIT_SPEC.keys())], default="all")
    ap.add_argument("--endpoint", required=True, help="Existing OpenAI-compatible endpoint URL (e.g. http://127.0.0.1:8090)")
    ap.add_argument("--model", default="LFM3-1.7B-Q4_K_M")
    ap.add_argument("--model-sha256", default=None)
    ap.add_argument("--server-args", default=None)
    ap.add_argument("--variant", choices=["messy", "structured"], default="messy")
    ap.add_argument("--split", choices=["dev", "pool", "sealed"], default="dev")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--limit-per-family", type=int, default=20)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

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
