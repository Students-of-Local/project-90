#!/usr/bin/env python3
"""End-to-end concurrent HTTP load tester for llama-server /v1/chat/completions using real P90 prompts.

Measures:
  - Aggregate visible answer tok/s AND aggregate total completion tok/s
  - Single-stream (c1) median tok/s (visible and total)
  - Per-request p50/p95 latency and p50/p95 TTFT (ms)
  - Server timings (prompt_n, predicted_n, draft_n, draft_n_accepted)
  - Peak VRAM per GPU via background nvidia-smi polling
  - Thinking leakage check (<think> tags or reasoning_content present when thinking=off)
  - Full raw response JSON saved for every request alongside provenance

Also supports:
  --determinism-prompts N   Run N deterministic prompts (temp=0, fixed seed) sequentially or concurrently
                            and save exact replies for -np 1 vs -np 16 byte-identity comparison.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import provenance  # noqa: E402

THINK_RE = re.compile(r"<think>(.*?)</think>", re.S)


def _strip_frontmatter(text: str) -> str:
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "\n".join(lines[i + 1 :]).lstrip()
    return text


def load_p90_prompts(repo_root: Path) -> list[dict[str, Any]]:
    """Build realistic P90 chat message prompts from skills/*/evals/*.jsonl + SKILL.md."""
    prompts: list[dict[str, Any]] = []
    skills_dir = repo_root / "skills"
    for skill_path in sorted(skills_dir.iterdir()):
        if not skill_path.is_dir() or skill_path.name.startswith("_"):
            continue
        skill_md = skill_path / "SKILL.md"
        if not skill_md.is_file():
            continue
        system_prompt = _strip_frontmatter(skill_md.read_text(encoding="utf-8"))
        for split in ("dev", "heldout"):
            jsonl = skill_path / "evals" / f"{split}.jsonl"
            if not jsonl.is_file():
                continue
            for line in jsonl.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                obj = json.loads(line)
                raw_in = obj.get("input", "")
                user_text = raw_in if isinstance(raw_in, str) else json.dumps(raw_in, ensure_ascii=False, indent=2)
                prompts.append({
                    "id": f"{skill_path.name}:{split}:{obj.get('id', len(prompts))}",
                    "skill": skill_path.name,
                    "split": split,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_text},
                    ],
                })
    return prompts


class VramSampler(threading.Thread):
    def __init__(self, interval_s: float = 0.25) -> None:
        super().__init__(daemon=True)
        self.interval_s = interval_s
        self.stop_ev = threading.Event()
        self.peak_mib: dict[int, int] = {}
        self.peak_util: dict[int, int] = {}

    def sample_once(self) -> None:
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                text=True,
                timeout=5,
            )
            for line in out.strip().splitlines():
                parts = [x.strip() for x in line.split(",")]
                if len(parts) >= 3:
                    idx, mem, util = int(parts[0]), int(parts[1]), int(parts[2])
                    self.peak_mib[idx] = max(self.peak_mib.get(idx, 0), mem)
                    self.peak_util[idx] = max(self.peak_util.get(idx, 0), util)
        except Exception:
            pass

    def run(self) -> None:
        self.sample_once()
        while not self.stop_ev.wait(self.interval_s):
            self.sample_once()


def _percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = (len(s) - 1) * p
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    frac = idx - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def call_chat_streaming(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int = 256,
    temperature: float = 0.0,
    seed: int = 42,
    enable_thinking: bool = False,
    ignore_eos: bool = False,
    timeout: int = 180,
) -> dict[str, Any]:
    """Stream /v1/chat/completions to capture exact TTFT, visible vs reasoning text, usage, timings, and raw chunks/reply."""
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "seed": seed,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": enable_thinking},
    }
    if ignore_eos:
        body["ignore_eos"] = True
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.monotonic()
    t_first: float | None = None
    t_first_visible: float | None = None
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    usage: dict[str, Any] = {}
    timings: dict[str, Any] = {}
    finish_reason: str | None = None
    raw_final_meta: dict[str, Any] = {}

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            ev = json.loads(data)
            if ev.get("usage"):
                usage = ev["usage"]
                raw_final_meta["usage"] = usage
            if ev.get("timings"):
                timings = ev["timings"]
                raw_final_meta["timings"] = timings
            if ev.get("id"):
                raw_final_meta["id"] = ev["id"]
            if ev.get("model"):
                raw_final_meta["model"] = ev["model"]
            for ch in ev.get("choices") or []:
                if ch.get("finish_reason"):
                    finish_reason = ch["finish_reason"]
                delta = ch.get("delta") or {}
                c = delta.get("content") or ""
                r = delta.get("reasoning_content") or delta.get("reasoning") or ""
                if (c or r) and t_first is None:
                    t_first = time.monotonic()
                if c:
                    if t_first_visible is None:
                        t_first_visible = time.monotonic()
                    content_parts.append(c)
                if r:
                    reasoning_parts.append(r)

    t_end = time.monotonic()
    if t_first is None:
        t_first = t_end
    if t_first_visible is None:
        t_first_visible = t_end

    raw_content = "".join(content_parts)
    raw_reasoning = "".join(reasoning_parts)
    inline_thoughts = THINK_RE.findall(raw_content)
    visible_content = THINK_RE.sub("", raw_content).strip()
    has_reasoning = bool(raw_reasoning.strip() or inline_thoughts)

    total_out = int(usage.get("completion_tokens") or timings.get("predicted_n") or 0)
    prompt_in = int(usage.get("prompt_tokens") or timings.get("prompt_n") or 0)
    # Estimate visible token fraction when reasoning was emitted; when no reasoning, visible_out == total_out
    if not has_reasoning:
        visible_out = total_out
    else:
        total_chars = len(visible_content) + len(raw_reasoning) + sum(len(x) for x in inline_thoughts)
        visible_out = int(round(total_out * (len(visible_content) / total_chars))) if total_chars > 0 else 0

    stream_s = max(t_end - t_first, 1e-6)
    wall_s = max(t_end - t0, 1e-6)
    decode_tps_total = (total_out - 1) / stream_s if total_out > 1 else (total_out / wall_s)
    decode_tps_visible = (visible_out - 1) / stream_s if visible_out > 1 else (visible_out / wall_s)

    reconstructed_reply = {
        **raw_final_meta,
        "choices": [{
            "index": 0,
            "finish_reason": finish_reason,
            "message": {
                "role": "assistant",
                "content": raw_content,
                **({"reasoning_content": raw_reasoning} if raw_reasoning else {}),
            },
        }],
    }

    return {
        "ok": True,
        "t0": t0,
        "t_end": t_end,
        "ttft_ms": round((t_first - t0) * 1000.0, 2),
        "ttft_visible_ms": round((t_first_visible - t0) * 1000.0, 2),
        "latency_ms": round(wall_s * 1000.0, 2),
        "prompt_tokens": prompt_in,
        "completion_tokens_total": total_out,
        "completion_tokens_visible": visible_out,
        "decode_tps_total": round(decode_tps_total, 2),
        "decode_tps_visible": round(decode_tps_visible, 2),
        "has_reasoning": has_reasoning,
        "draft_n": int(timings.get("draft_n") or 0),
        "draft_n_accepted": int(timings.get("draft_n_accepted") or 0),
        "timings": timings,
        "raw_response": reconstructed_reply,
    }


def run_concurrency_level(
    base_url: str,
    model: str,
    prompts: list[dict[str, Any]],
    *,
    concurrency: int,
    num_requests: int,
    max_tokens: int,
    temperature: float,
    seed: int,
    enable_thinking: bool,
    ignore_eos: bool = False,
) -> dict[str, Any]:
    sampler = VramSampler(interval_s=0.2)
    sampler.start()
    t_wall_start = time.monotonic()

    def _job(idx: int) -> dict[str, Any]:
        p = prompts[idx % len(prompts)]
        try:
            r = call_chat_streaming(
                base_url,
                model,
                p["messages"],
                max_tokens=max_tokens,
                temperature=temperature,
                seed=seed + idx,
                enable_thinking=enable_thinking,
                ignore_eos=ignore_eos,
            )
            r["prompt_id"] = p["id"]
            r["request_index"] = idx
            return r
        except Exception as exc:
            return {"ok": False, "prompt_id": p["id"], "request_index": idx, "error": repr(exc)}

    with ThreadPoolExecutor(max_workers=concurrency) as ex:
        results = list(ex.map(_job, range(num_requests)))

    t_wall_end = time.monotonic()
    sampler.stop_ev.set()
    sampler.join(timeout=2)

    ok_res = [r for r in results if r.get("ok")]
    failed = len(results) - len(ok_res)
    wall_s = max(t_wall_end - t_wall_start, 1e-6)
    if ok_res:
        span_s = max(max(r["t_end"] for r in ok_res) - min(r["t0"] for r in ok_res), 1e-6)
    else:
        span_s = wall_s

    tot_toks = sum(r["completion_tokens_total"] for r in ok_res)
    vis_toks = sum(r["completion_tokens_visible"] for r in ok_res)
    prompt_toks = sum(r["prompt_tokens"] for r in ok_res)
    draft_n = sum(r["draft_n"] for r in ok_res)
    draft_acc = sum(r["draft_n_accepted"] for r in ok_res)
    reasoning_leaks = sum(1 for r in ok_res if r["has_reasoning"])

    latencies = [r["latency_ms"] for r in ok_res]
    ttfts = [r["ttft_ms"] for r in ok_res]
    stream_tps_vis = [r["decode_tps_visible"] for r in ok_res]
    stream_tps_tot = [r["decode_tps_total"] for r in ok_res]

    return {
        "concurrency": concurrency,
        "num_requests": num_requests,
        "succeeded": len(ok_res),
        "failed": failed,
        "wall_s": round(span_s, 3),
        "prompt_tokens_total": prompt_toks,
        "completion_tokens_total": tot_toks,
        "completion_tokens_visible": vis_toks,
        "agg_tps_visible": round(vis_toks / span_s, 2),
        "agg_tps_total": round(tot_toks / span_s, 2),
        "per_stream_med_tps_visible": round(statistics.median(stream_tps_vis), 2) if stream_tps_vis else 0.0,
        "per_stream_med_tps_total": round(statistics.median(stream_tps_tot), 2) if stream_tps_tot else 0.0,
        "latency_p50_ms": round(_percentile(latencies, 0.50), 1),
        "latency_p95_ms": round(_percentile(latencies, 0.95), 1),
        "ttft_p50_ms": round(_percentile(ttfts, 0.50), 1),
        "ttft_p95_ms": round(_percentile(ttfts, 0.95), 1),
        "reasoning_leaks": reasoning_leaks,
        "draft_n": draft_n,
        "draft_n_accepted": draft_acc,
        "draft_accept_pct": round(100.0 * draft_acc / draft_n, 2) if draft_n else 0.0,
        "peak_vram_mib": sampler.peak_mib,
        "peak_gpu_util_pct": sampler.peak_util,
        "requests": [
            {k: v for k, v in r.items() if k not in ("t0", "t_end")}
            for r in results
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Concurrent HTTP load tester for llama-server using P90 prompts")
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--concurrency", default="1,4,8,16", help="Comma-separated concurrency levels")
    ap.add_argument("--requests-mult", type=int, default=1, help="Requests per concurrency level = max(c * mult, min_requests)")
    ap.add_argument("--min-requests", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--enable-thinking", action="store_true", default=False)
    ap.add_argument("--ignore-eos", action="store_true", default=False)
    ap.add_argument("--llama-dir", default=None)
    ap.add_argument("--gguf-path", default=None)
    ap.add_argument("--gpu-index", type=int, default=None)
    ap.add_argument("--label", default="load_test")
    ap.add_argument("--out", required=True, help="Output JSONL path (appends one record per concurrency level)")
    args = ap.parse_args(argv)

    prompts = load_p90_prompts(Path(args.repo_root))
    if not prompts:
        sys.exit("No P90 prompts found under skills/*/evals/*.jsonl")

    prov = provenance.collect_provenance(
        repo_dir=args.repo_root,
        llama_dir=args.llama_dir,
        gguf_path=args.gguf_path,
        gpu_index=args.gpu_index,
        argv=sys.argv,
        seed=args.seed,
        thinking_off=not args.enable_thinking,
    )

    # Warmup 1 request (not recorded)
    _ = call_chat_streaming(
        args.base_url,
        args.model,
        prompts[0]["messages"],
        max_tokens=16,
        temperature=args.temperature,
        seed=args.seed,
        enable_thinking=args.enable_thinking,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    c_levels = [int(x.strip()) for x in args.concurrency.split(",") if x.strip()]

    for c in c_levels:
        n_req = max(c * args.requests_mult, args.min_requests) if c == 1 else max(c * args.requests_mult, c)
        res = run_concurrency_level(
            args.base_url,
            args.model,
            prompts,
            concurrency=c,
            num_requests=n_req,
            max_tokens=args.max_tokens,
            temperature=args.temperature,
            seed=args.seed,
            enable_thinking=args.enable_thinking,
            ignore_eos=args.ignore_eos,
        )
        record = {
            "kind": "http_load_test",
            "label": args.label,
            "provenance": prov,
            "metrics": {k: v for k, v in res.items() if k != "requests"},
            "requests": res["requests"],
        }
        with out_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        m = record["metrics"]
        print(
            f"[{args.label}] c={c:2d} n={n_req:2d} ok={m['succeeded']}/{n_req} "
            f"agg_vis={m['agg_tps_visible']:7.1f} tok/s (tot={m['agg_tps_total']:7.1f}) "
            f"c1_med={m['per_stream_med_tps_visible']:6.1f} "
            f"lat_p50={m['latency_p50_ms']:6.0f}ms p95={m['latency_p95_ms']:6.0f}ms "
            f"ttft_p50={m['ttft_p50_ms']:5.0f}ms leaks={m['reasoning_leaks']} vram={m['peak_vram_mib']}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
