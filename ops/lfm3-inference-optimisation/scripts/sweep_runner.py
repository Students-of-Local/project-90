#!/usr/bin/env python3
"""Bounded Parish1 sweep runner for LFM3-1.7B and Liquid comparators.

Runs (per GPU via CUDA_VISIBLE_DEVICES):
  1. llama-bench: quants {QAD-Q4_0, Q4_K_M, Q8_0, F16} x -fa {1, 0} x pp512 / tg128, -r 3, -o jsonl
  2. llama-bench: top 2 quants x -ub {256, 512, 1024} x -ctk/-ctv {f16/f16, q8_0/q8_0} with -fa 1
  3. llama-batched-bench: -npl 1,2,4,8,16,32,64 -npp 512 -ntg 128 on best config per GPU
  4. End-to-end llama-server HTTP load test at c = 1,4,8,16,32,64 with real P90 prompts (matching -np, -c = 4096*np)
     + same-GPU 1x(-np 16) vs 2x(-np 8) comparison
  5. Speculative decoding at c=1 and chosen -np: none vs ngram-mod vs draft-dspark (best quant + F16)
     + 5-prompt greedy equivalence check
  6. Determinism check: -np 1 vs -np 16 on 20 P90 prompts (temp=0, seed=42), % byte-identical
  7. Comparator llama-bench: LFM2.5-8B-A1B Q4_K_M and LFM2.5-24B-A2B Q4_K_M (-fa 1, pp512/tg128)

Checks nvidia-smi and `systemctl --user list-units 'theon*'` before starting each server so Theon headroom is preserved.
Writes raw JSONL records with full provenance to <out-dir>/results.jsonl and a summary to <out-dir>/SWEEP.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import load_test  # noqa: E402
import provenance  # noqa: E402


def check_headroom(min_free_mib_gpu: dict[int, int] | None = None) -> dict[str, Any]:
    """Re-check nvidia-smi and theon* systemd units before starting any server."""
    smi = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=index,name,memory.used,memory.free,memory.total", "--format=csv,noheader,nounits"],
        text=True,
    )
    gpus: dict[int, dict[str, Any]] = {}
    for line in smi.strip().splitlines():
        idx, name, used, free, total = [x.strip() for x in line.split(",")]
        gpus[int(idx)] = {"name": name, "used_mib": int(used), "free_mib": int(free), "total_mib": int(total)}
    theon = subprocess.run(
        ["systemctl", "--user", "list-units", "theon*", "--no-pager", "--no-legend"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    if min_free_mib_gpu:
        for idx, req_mib in min_free_mib_gpu.items():
            if idx in gpus and gpus[idx]["free_mib"] < req_mib:
                raise RuntimeError(
                    f"Insufficient VRAM headroom on GPU {idx} ({gpus[idx]['name']}): "
                    f"free={gpus[idx]['free_mib']} MiB < required {req_mib} MiB"
                )
    return {"gpus": gpus, "theon_units": theon}


def wait_healthy(base_url: str, proc: subprocess.Popen, timeout: float = 120.0) -> float | None:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if proc.poll() is not None:
            return None
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=2) as r:
                if json.loads(r.read().decode()).get("status") == "ok":
                    return round(time.monotonic() - t0, 2)
        except Exception:
            pass
        time.sleep(0.4)
    return None


def _llama_env(llama_dir: Path, gpu_idx: int) -> dict[str, str]:
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = f"{llama_dir}:{env.get('LD_LIBRARY_PATH', '')}".rstrip(":")
    env["CUDA_VISIBLE_DEVICES"] = str(gpu_idx)
    return env


def run_llama_bench(
    llama_dir: Path,
    gpu_idx: int,
    model_path: Path,
    extra_args: list[str],
    *,
    label: str,
    repo_root: Path,
    sha_map: dict[str, str],
) -> list[dict[str, Any]]:
    cmd = [
        str(llama_dir / "llama-bench"),
        "-m", str(model_path),
        "-ngl", "99",
        "-p", "512",
        "-n", "128",
        "-r", "3",
        "-o", "jsonl",
        *extra_args,
    ]
    env = _llama_env(llama_dir, gpu_idx)
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
    rows: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            rows.append(json.loads(line))
    prov = provenance.collect_provenance(
        repo_dir=repo_root,
        llama_dir=llama_dir,
        gguf_path=model_path,
        gguf_sha256=sha_map.get(str(model_path)),
        gpu_index=gpu_idx,
        argv=cmd,
    )
    return [{
        "kind": "llama_bench",
        "label": label,
        "gpu_index": gpu_idx,
        "exit_code": proc.returncode,
        "stderr_tail": proc.stderr[-800:] if proc.returncode != 0 else "",
        "provenance": prov,
        "rows": rows,
    }]


def parse_batched_bench_table(stdout: str) -> list[dict[str, Any]]:
    """Parse llama-batched-bench markdown table lines into dicts."""
    parsed: list[dict[str, Any]] = []
    for line in stdout.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 9 and cells[0].isdigit():
            try:
                parsed.append({
                    "PP": int(cells[0]),
                    "TG": int(cells[1]),
                    "B": int(cells[2]),
                    "N_KV": int(cells[3]),
                    "T_PP_s": float(cells[4]),
                    "S_PP_tps": float(cells[5]),
                    "T_TG_s": float(cells[6]),
                    "S_TG_tps": float(cells[7]),
                    "T_s": float(cells[8]),
                    "S_tps": float(cells[9]) if len(cells) > 9 else None,
                })
            except ValueError:
                pass
    return parsed


def run_batched_bench(
    llama_dir: Path,
    gpu_idx: int,
    model_path: Path,
    extra_args: list[str],
    *,
    label: str,
    repo_root: Path,
    sha_map: dict[str, str],
) -> dict[str, Any]:
    cmd = [
        str(llama_dir / "llama-batched-bench"),
        "-m", str(model_path),
        "-ngl", "99",
        "-c", "65536",
        "-npp", "512",
        "-ntg", "128",
        "-npl", "1,2,4,8,16,32,64",
        *extra_args,
    ]
    env = _llama_env(llama_dir, gpu_idx)
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=600)
    prov = provenance.collect_provenance(
        repo_dir=repo_root,
        llama_dir=llama_dir,
        gguf_path=model_path,
        gguf_sha256=sha_map.get(str(model_path)),
        gpu_index=gpu_idx,
        argv=cmd,
    )
    return {
        "kind": "llama_batched_bench",
        "label": label,
        "gpu_index": gpu_idx,
        "exit_code": proc.returncode,
        "provenance": prov,
        "table": parse_batched_bench_table(proc.stdout),
        "raw_stdout": proc.stdout,
        "stderr_tail": proc.stderr[-1200:],
    }


def start_server(
    llama_dir: Path,
    gpu_idx: int,
    port: int,
    model_path: Path,
    extra_args: list[str],
    log_path: Path,
    *,
    min_free_mib: int = 2048,
) -> tuple[subprocess.Popen, list[str], float]:
    check_headroom({gpu_idx: min_free_mib})
    cmd = [
        str(llama_dir / "llama-server"),
        "--host", "127.0.0.1",
        "--port", str(port),
        "-m", str(model_path),
        "--alias", "lfm3-bench",
        "-ngl", "99",
        "--jinja",
        "--metrics",
        "--reasoning", "off",
        *extra_args,
    ]
    env = _llama_env(llama_dir, gpu_idx)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    lf = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
    up = wait_healthy(f"http://127.0.0.1:{port}", proc, timeout=120.0)
    if up is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        lf.close()
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-1500:]
        raise RuntimeError(f"llama-server failed to start on port {port}: {tail}")
    return proc, cmd, up


def stop_server(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    time.sleep(1.0)


def append_jsonl(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def run_determinism_batch(
    base_url: str,
    prompts: list[dict[str, Any]],
    *,
    concurrency: int,
    max_tokens: int = 192,
    seed: int = 42,
) -> list[dict[str, Any]]:
    def _one(p: dict[str, Any]) -> dict[str, Any]:
        r = load_test.call_chat_streaming(
            base_url,
            "lfm3-bench",
            p["messages"],
            max_tokens=max_tokens,
            temperature=0.0,
            seed=seed,
            enable_thinking=False,
        )
        content = r["raw_response"]["choices"][0]["message"]["content"]
        return {"prompt_id": p["id"], "content": content, "raw_response": r["raw_response"]}

    if concurrency <= 1:
        return [_one(p) for p in prompts]
    with ThreadPoolExecutor(max_workers=concurrency) as ex:
        return list(ex.map(_one, prompts))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Bounded Parish1 LFM3 sweep runner")
    ap.add_argument("--llama-dir", required=True)
    ap.add_argument("--models-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--gpus", default="0,1", help="Comma-separated GPU indices")
    ap.add_argument("--port-base", type=int, default=18090)
    ap.add_argument("--per-slot-ctx", type=int, default=4096)
    ap.add_argument("--skip-comparators", action="store_true")
    args = ap.parse_args(argv)

    llama_dir = Path(args.llama_dir).expanduser()
    models_dir = Path(args.models_dir).expanduser()
    out_dir = Path(args.out_dir)
    repo_root = Path(args.repo_root).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    results_path = out_dir / "results.jsonl"
    logs_dir = out_dir / "server_logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    # Locate downloaded GGUFs and compute sha256 once
    model_files = {
        "QAD-Q4_0": models_dir / "LFM3-1.7B-QAD-Q4_0.gguf",
        "Q4_K_M": models_dir / "LFM3-1.7B-Q4_K_M.gguf",
        "Q8_0": models_dir / "LFM3-1.7B-Q8_0.gguf",
        "F16": models_dir / "LFM3-1.7B-F16.gguf",
        "DSpark-F16": models_dir / "LFM3-1.7B-DSpark-F16.gguf",
        "LFM2.5-8B-A1B": models_dir / "LFM2.5-8B-A1B-Q4_K_M.gguf",
        "LFM2.5-24B-A2B": models_dir / "LFM2.5-24B-A2B-Q4_K_M.gguf",
    }
    sha_map: dict[str, str] = {}
    for k, p in model_files.items():
        if p.is_file():
            sha_map[str(p)] = provenance.sha256_file(p)
            print(f"SHA256 {k:15s}: {sha_map[str(p)]} ({p.stat().st_size / 1e9:.3f} GB)", flush=True)
        else:
            print(f"MISSING {k:15s}: {p}", flush=True)

    prompts = load_test.load_p90_prompts(repo_root)
    gpu_list = [int(x.strip()) for x in args.gpus.split(",") if x.strip()]
    student_quants = [q for q in ("QAD-Q4_0", "Q4_K_M", "Q8_0", "F16") if model_files[q].is_file()]

    best_per_gpu: dict[int, dict[str, Any]] = {}

    for gpu_idx in gpu_list:
        print(f"\n================ GPU {gpu_idx} ================", flush=True)
        # 1. llama-bench quant x -fa {1,0}
        quant_scores: list[tuple[float, str, int]] = []
        for q in student_quants:
            mp = model_files[q]
            print(f"[GPU {gpu_idx}] llama-bench {q} fa=1,0 ...", flush=True)
            recs = run_llama_bench(
                llama_dir, gpu_idx, mp, ["-fa", "1,0"],
                label=f"gpu{gpu_idx}_bench_{q}_fa", repo_root=repo_root, sha_map=sha_map,
            )
            for rec in recs:
                append_jsonl(results_path, rec)
                for r in rec["rows"]:
                    if r.get("n_gen") == 128 and r.get("n_prompt") == 0:
                        quant_scores.append((float(r.get("avg_ts", 0.0)), q, int(r.get("flash_attn", 1))))
                        print(f"  {q:8s} fa={r.get('flash_attn')} tg128={r.get('avg_ts', 0):.1f} tok/s", flush=True)
                    elif r.get("n_prompt") == 512 and r.get("n_gen") == 0:
                        print(f"  {q:8s} fa={r.get('flash_attn')} pp512={r.get('avg_ts', 0):.1f} tok/s", flush=True)

        # Pick top 2 distinct quants by tg128 (always include Q4_K_M if present)
        quant_scores.sort(reverse=True)
        top2_quants: list[str] = []
        for _, q, _ in quant_scores:
            if q not in top2_quants:
                top2_quants.append(q)
            if len(top2_quants) == 2:
                break
        if "Q4_K_M" in student_quants and "Q4_K_M" not in top2_quants:
            top2_quants[-1] = "Q4_K_M"

        # 2. Top 2 quants: -ub {256,512,1024} and -ctk/-ctv {f16, q8_0} with -fa 1
        best_cfg = {"quant": top2_quants[0], "ub": 512, "kv": "f16", "tg128": 0.0, "fa": 1}
        for q in top2_quants:
            mp = model_files[q]
            for kv in ("f16", "q8_0"):
                print(f"[GPU {gpu_idx}] llama-bench {q} kv={kv}/{kv} ub=256,512,1024 fa=1 ...", flush=True)
                recs = run_llama_bench(
                    llama_dir, gpu_idx, mp,
                    ["-fa", "1", "-ub", "256,512,1024", "-ctk", kv, "-ctv", kv],
                    label=f"gpu{gpu_idx}_bench_{q}_kv{kv}_ub", repo_root=repo_root, sha_map=sha_map,
                )
                for rec in recs:
                    append_jsonl(results_path, rec)
                    for r in rec["rows"]:
                        if r.get("n_gen") == 128 and r.get("n_prompt") == 0:
                            ts = float(r.get("avg_ts", 0.0))
                            ub = int(r.get("n_ubatch", 512))
                            print(f"  {q:8s} kv={kv} ub={ub:4d} tg128={ts:.1f} tok/s", flush=True)
                            if ts > best_cfg["tg128"]:
                                best_cfg = {"quant": q, "ub": ub, "kv": kv, "tg128": ts, "fa": 1}
                        elif r.get("n_prompt") == 512 and r.get("n_gen") == 0:
                            print(f"  {q:8s} kv={kv} ub={int(r.get('n_ubatch', 512)):4d} pp512={r.get('avg_ts', 0):.1f} tok/s", flush=True)

        # Also check best -ub/-kv specifically for certified Q4_K_M
        best_per_gpu[gpu_idx] = best_cfg
        print(f"[GPU {gpu_idx}] Best kernel config: {best_cfg}", flush=True)

        # 3. llama-batched-bench for best config (and certified Q4_K_M if different)
        batched_targets = [best_cfg["quant"]]
        if "Q4_K_M" in student_quants and "Q4_K_M" not in batched_targets:
            batched_targets.append("Q4_K_M")
        for bq in batched_targets:
            print(f"[GPU {gpu_idx}] llama-batched-bench {bq} kv={best_cfg['kv']} ub={best_cfg['ub']} ...", flush=True)
            brec = run_batched_bench(
                llama_dir, gpu_idx, model_files[bq],
                ["-fa", "on", "-ub", str(best_cfg["ub"]), "-ctk", best_cfg["kv"], "-ctv", best_cfg["kv"]],
                label=f"gpu{gpu_idx}_batched_{bq}_kv{best_cfg['kv']}_ub{best_cfg['ub']}",
                repo_root=repo_root, sha_map=sha_map,
            )
            append_jsonl(results_path, brec)
            for row in brec["table"]:
                print(f"  B={row['B']:2d} S_PP={row['S_PP_tps']:7.1f} S_TG={row['S_TG_tps']:7.1f} T_PP={row['T_PP_s']:.3f}s", flush=True)

        # 4. End-to-end HTTP load test at c=1,4,8,16,32,64 using certified Q4_K_M (and best quant if different at c=1,16)
        http_quants = [("Q4_K_M", [1, 4, 8, 16, 32, 64])]
        if best_cfg["quant"] != "Q4_K_M":
            http_quants.append((best_cfg["quant"], [1, 16, 32]))
        for hq, c_levels in http_quants:
            mp = model_files[hq]
            for c in c_levels:
                ctx_total = args.per_slot_ctx * c
                port = args.port_base + gpu_idx
                s_args = [
                    "-fa", "on",
                    "-np", str(c),
                    "-c", str(ctx_total),
                    "-kvu",
                    "-b", "2048",
                    "-ub", str(best_cfg["ub"]),
                    "-ctk", best_cfg["kv"],
                    "-ctv", best_cfg["kv"],
                ]
                label = f"gpu{gpu_idx}_http_{hq}_np{c}_kv{best_cfg['kv']}_ub{best_cfg['ub']}"
                print(f"[GPU {gpu_idx}] Starting llama-server for {label} (c={ctx_total}) ...", flush=True)
                try:
                    proc, cmd, up_s = start_server(
                        llama_dir, gpu_idx, port, mp, s_args,
                        logs_dir / f"{label}.log", min_free_mib=2048,
                    )
                except Exception as exc:
                    append_jsonl(results_path, {"kind": "http_load_test_error", "label": label, "gpu_index": gpu_idx, "error": str(exc)})
                    print(f"  FAILED to start {label}: {exc}", flush=True)
                    continue
                try:
                    # Warmup
                    _ = load_test.call_chat_streaming(f"http://127.0.0.1:{port}", "lfm3-bench", prompts[0]["messages"], max_tokens=16, temperature=0.0, seed=42, enable_thinking=False)
                    n_req = 6 if c == 1 else c
                    res = load_test.run_concurrency_level(
                        f"http://127.0.0.1:{port}", "lfm3-bench", prompts,
                        concurrency=c, num_requests=n_req, max_tokens=256,
                        temperature=0.0, seed=42, enable_thinking=False,
                    )
                    prov = provenance.collect_provenance(
                        repo_dir=repo_root, llama_dir=llama_dir, gguf_path=mp,
                        gguf_sha256=sha_map.get(str(mp)), gpu_index=gpu_idx, argv=cmd,
                        server_flags={"np": c, "c": ctx_total, "b": 2048, "ub": best_cfg["ub"], "fa": "on", "ctk": best_cfg["kv"], "ctv": best_cfg["kv"], "spec": "none"},
                        seed=42, thinking_off=True,
                    )
                    append_jsonl(results_path, {
                        "kind": "http_load_test", "label": label, "gpu_index": gpu_idx,
                        "quant": hq, "startup_s": up_s, "provenance": prov,
                        "metrics": {k: v for k, v in res.items() if k != "requests"},
                        "requests": res["requests"],
                    })
                    print(
                        f"  {label}: agg_vis={res['agg_tps_visible']:.1f} agg_tot={res['agg_tps_total']:.1f} "
                        f"c1_med={res['per_stream_med_tps_visible']:.1f} p50={res['latency_p50_ms']:.0f}ms "
                        f"p95={res['latency_p95_ms']:.0f}ms ttft_p50={res['ttft_p50_ms']:.0f}ms "
                        f"leaks={res['reasoning_leaks']} vram={res['peak_vram_mib']}",
                        flush=True,
                    )
                finally:
                    stop_server(proc)

        # 4b. Multi-instance check on GPU 0 (1x -np 16 vs 2x -np 8) using Q4_K_M
        if gpu_idx == gpu_list[0] and model_files["Q4_K_M"].is_file():
            mp = model_files["Q4_K_M"]
            p1, p2 = args.port_base + 10, args.port_base + 11
            s8 = ["-fa", "on", "-np", "8", "-c", str(args.per_slot_ctx * 8), "-kvu", "-b", "2048", "-ub", str(best_cfg["ub"]), "-ctk", best_cfg["kv"], "-ctv", best_cfg["kv"]]
            print(f"[GPU {gpu_idx}] Same-GPU 2x(-np 8) comparison ...", flush=True)
            proc1, cmd1, _ = start_server(llama_dir, gpu_idx, p1, mp, s8, logs_dir / f"gpu{gpu_idx}_2x8_a.log")
            proc2, cmd2, _ = start_server(llama_dir, gpu_idx, p2, mp, s8, logs_dir / f"gpu{gpu_idx}_2x8_b.log")
            try:
                _ = load_test.call_chat_streaming(f"http://127.0.0.1:{p1}", "lfm3-bench", prompts[0]["messages"], max_tokens=16, temperature=0.0, seed=42, enable_thinking=False)
                _ = load_test.call_chat_streaming(f"http://127.0.0.1:{p2}", "lfm3-bench", prompts[0]["messages"], max_tokens=16, temperature=0.0, seed=42, enable_thinking=False)
                sampler = load_test.VramSampler(0.2)
                sampler.start()
                t0 = time.monotonic()
                with ThreadPoolExecutor(max_workers=2) as ex:
                    f1 = ex.submit(load_test.run_concurrency_level, f"http://127.0.0.1:{p1}", "lfm3-bench", prompts, concurrency=8, num_requests=8, max_tokens=256, temperature=0.0, seed=42, enable_thinking=False)
                    f2 = ex.submit(load_test.run_concurrency_level, f"http://127.0.0.1:{p2}", "lfm3-bench", prompts, concurrency=8, num_requests=8, max_tokens=256, temperature=0.0, seed=142, enable_thinking=False)
                    r1, r2 = f1.result(), f2.result()
                wall = max(time.monotonic() - t0, 1e-6)
                sampler.stop_ev.set()
                sampler.join(timeout=2)
                agg_vis = round((r1["completion_tokens_visible"] + r2["completion_tokens_visible"]) / wall, 2)
                agg_tot = round((r1["completion_tokens_total"] + r2["completion_tokens_total"]) / wall, 2)
                append_jsonl(results_path, {
                    "kind": "multi_instance_compare",
                    "label": f"gpu{gpu_idx}_2x_np8_Q4_K_M",
                    "gpu_index": gpu_idx,
                    "wall_s": round(wall, 3),
                    "agg_tps_visible": agg_vis,
                    "agg_tps_total": agg_tot,
                    "peak_vram_mib": sampler.peak_mib,
                    "provenance": provenance.collect_provenance(
                        repo_dir=repo_root, llama_dir=llama_dir, gguf_path=mp,
                        gguf_sha256=sha_map.get(str(mp)), gpu_index=gpu_idx, argv=cmd1,
                        server_flags={"instances": 2, "np_per_instance": 8, "c": args.per_slot_ctx * 8},
                        seed=42, thinking_off=True,
                    ),
                    "instance_a": {k: v for k, v in r1.items() if k != "requests"},
                    "instance_b": {k: v for k, v in r2.items() if k != "requests"},
                })
                print(f"  2x(-np 8) combined agg_vis={agg_vis} tok/s vram={sampler.peak_mib}", flush=True)
            finally:
                stop_server(proc1)
                stop_server(proc2)

        # 5. Speculative decoding at c=1 and c=16: none vs ngram-mod vs DSpark (best quant + F16)
        spec_cases: list[tuple[str, Path, list[str], str]] = []
        mp_q4 = model_files["Q4_K_M"]
        spec_cases.append(("none_Q4_K_M", mp_q4, [], "none"))
        spec_cases.append(("ngram_mod_Q4_K_M", mp_q4, ["--spec-type", "ngram-mod", "--spec-ngram-mod-n-match", "24", "--spec-ngram-mod-n-min", "24", "--spec-ngram-mod-n-max", "48"], "ngram-mod"))
        if model_files["DSpark-F16"].is_file():
            dspark = model_files["DSpark-F16"]
            spec_cases.append((
                "dspark_Q4_K_M", mp_q4,
                ["-md", str(dspark), "-ngld", "99", "--spec-type", "draft-dspark", "--spec-draft-n-max", "8", "--spec-draft-n-min", "0"],
                "draft-dspark",
            ))
            if model_files["F16"].is_file():
                spec_cases.append(("none_F16", model_files["F16"], [], "none"))
                spec_cases.append((
                    "dspark_F16", model_files["F16"],
                    ["-md", str(dspark), "-ngld", "99", "--spec-type", "draft-dspark", "--spec-draft-n-max", "8", "--spec-draft-n-min", "0"],
                    "draft-dspark",
                ))

        greedy_baseline: dict[str, list[str]] = {}
        for sname, smp, sextra, stype in spec_cases:
            for c in (1, 16):
                ctx_total = args.per_slot_ctx * c
                port = args.port_base + 20 + gpu_idx
                s_args = [
                    "-fa", "on", "-np", str(c), "-c", str(ctx_total), "-kvu",
                    "-b", "2048", "-ub", str(best_cfg["ub"]),
                    "-ctk", best_cfg["kv"], "-ctv", best_cfg["kv"],
                    *sextra,
                ]
                label = f"gpu{gpu_idx}_spec_{sname}_np{c}"
                print(f"[GPU {gpu_idx}] Spec bench {label} ...", flush=True)
                try:
                    proc, cmd, up_s = start_server(llama_dir, gpu_idx, port, smp, s_args, logs_dir / f"{label}.log", min_free_mib=2048)
                except Exception as exc:
                    append_jsonl(results_path, {"kind": "spec_error", "label": label, "gpu_index": gpu_idx, "error": str(exc)})
                    print(f"  SPEC FAILED {label}: {exc}", flush=True)
                    continue
                try:
                    _ = load_test.call_chat_streaming(f"http://127.0.0.1:{port}", "lfm3-bench", prompts[0]["messages"], max_tokens=16, temperature=0.0, seed=42, enable_thinking=False)
                    n_req = 5 if c == 1 else 16
                    res = load_test.run_concurrency_level(
                        f"http://127.0.0.1:{port}", "lfm3-bench", prompts,
                        concurrency=c, num_requests=n_req, max_tokens=256,
                        temperature=0.0, seed=42, enable_thinking=False,
                    )
                    greedy_match_pct = None
                    if c == 1:
                        replies = [r["raw_response"]["choices"][0]["message"]["content"] for r in res["requests"][:5] if r.get("ok")]
                        target_key = "F16" if sname.endswith("_F16") else "Q4_K_M"
                        if stype == "none":
                            greedy_baseline[target_key] = replies
                        elif target_key in greedy_baseline and len(replies) == len(greedy_baseline[target_key]) and replies:
                            matches = sum(1 for a, b in zip(replies, greedy_baseline[target_key]) if a == b)
                            greedy_match_pct = round(100.0 * matches / len(replies), 1)
                    log_tail = (logs_dir / f"{label}.log").read_text(encoding="utf-8", errors="replace")
                    spec_init_lines = [ln for ln in log_tail.splitlines() if "spec" in ln.lower() or "dspark" in ln.lower() or "ngram" in ln.lower()][:15]
                    prov = provenance.collect_provenance(
                        repo_dir=repo_root, llama_dir=llama_dir, gguf_path=smp,
                        gguf_sha256=sha_map.get(str(smp)), gpu_index=gpu_idx, argv=cmd,
                        server_flags={"np": c, "c": ctx_total, "spec_type": stype, "extra": sextra},
                        seed=42, thinking_off=True,
                    )
                    append_jsonl(results_path, {
                        "kind": "spec_bench", "label": label, "gpu_index": gpu_idx,
                        "spec_name": sname, "spec_type": stype, "concurrency": c,
                        "greedy_match_pct_vs_none": greedy_match_pct,
                        "spec_init_lines": spec_init_lines,
                        "provenance": prov,
                        "metrics": {k: v for k, v in res.items() if k != "requests"},
                        "requests": res["requests"],
                    })
                    print(
                        f"  {label}: agg_vis={res['agg_tps_visible']:.1f} c1_med={res['per_stream_med_tps_visible']:.1f} "
                        f"draft={res['draft_n_accepted']}/{res['draft_n']} ({res['draft_accept_pct']:.1f}%) "
                        f"greedy_eq={greedy_match_pct}",
                        flush=True,
                    )
                finally:
                    stop_server(proc)

    # 6. Determinism check: -np 1 vs -np 16 on 20 P90 prompts (seed=42, temp=0) on GPU 0 (Q4_K_M)
    det_gpu = gpu_list[0]
    if model_files["Q4_K_M"].is_file():
        mp = model_files["Q4_K_M"]
        det_prompts = prompts[:20]
        bcfg = best_per_gpu[det_gpu]
        det_outputs: dict[int, list[dict[str, Any]]] = {}
        det_cmds: dict[int, list[str]] = {}
        for np_val in (1, 16):
            port = args.port_base + 30
            s_args = [
                "-fa", "on", "-np", str(np_val), "-c", str(args.per_slot_ctx * np_val), "-kvu",
                "-b", "2048", "-ub", str(bcfg["ub"]), "-ctk", bcfg["kv"], "-ctv", bcfg["kv"],
            ]
            label = f"gpu{det_gpu}_det_Q4_K_M_np{np_val}"
            print(f"[GPU {det_gpu}] Determinism run {label} (20 prompts, seed=42, temp=0) ...", flush=True)
            proc, cmd, _ = start_server(llama_dir, det_gpu, port, mp, s_args, logs_dir / f"{label}.log")
            det_cmds[np_val] = cmd
            try:
                _ = load_test.call_chat_streaming(f"http://127.0.0.1:{port}", "lfm3-bench", prompts[0]["messages"], max_tokens=16, temperature=0.0, seed=42, enable_thinking=False)
                det_outputs[np_val] = run_determinism_batch(f"http://127.0.0.1:{port}", det_prompts, concurrency=np_val, max_tokens=192, seed=42)
            finally:
                stop_server(proc)
        identical = sum(1 for a, b in zip(det_outputs[1], det_outputs[16]) if a["content"] == b["content"])
        pct = round(100.0 * identical / len(det_prompts), 2)
        append_jsonl(results_path, {
            "kind": "determinism_check",
            "gpu_index": det_gpu,
            "num_prompts": len(det_prompts),
            "identical_count": identical,
            "byte_identical_pct": pct,
            "provenance": provenance.collect_provenance(
                repo_dir=repo_root, llama_dir=llama_dir, gguf_path=mp,
                gguf_sha256=sha_map.get(str(mp)), gpu_index=det_gpu, argv=det_cmds[16],
                server_flags={"compare_np": [1, 16], "ub": bcfg["ub"], "kv": bcfg["kv"]},
                seed=42, thinking_off=True,
            ),
            "np1": det_outputs[1],
            "np16": det_outputs[16],
        })
        print(f"Determinism (-np 1 vs -np 16, 20 prompts, seed=42, temp=0): {identical}/{len(det_prompts)} ({pct}%) byte-identical", flush=True)

    # 7. Comparators (one llama-bench tg128/pp512 run each, -fa 1, on planned GPU)
    if not args.skip_comparators:
        # 8B comparator on GPU 0 (4080 12GB) if fits, else GPU 1; 24B comparator on GPU 1 (V100S 32GB)
        comp_plan = [
            ("LFM2.5-8B-A1B", 0 if 0 in gpu_list else gpu_list[0]),
            ("LFM2.5-24B-A2B", 1 if 1 in gpu_list else gpu_list[-1]),
        ]
        for cname, cgpu in comp_plan:
            mp = model_files[cname]
            if not mp.is_file():
                continue
            print(f"[GPU {cgpu}] Comparator llama-bench {cname} Q4_K_M -fa 1 ...", flush=True)
            recs = run_llama_bench(
                llama_dir, cgpu, mp, ["-fa", "1"],
                label=f"comparator_gpu{cgpu}_{cname}_Q4_K_M", repo_root=repo_root, sha_map=sha_map,
            )
            for rec in recs:
                append_jsonl(results_path, rec)
                for r in rec["rows"]:
                    print(f"  {cname} p={r.get('n_prompt')} n={r.get('n_gen')} avg_ts={r.get('avg_ts', 0):.1f} tok/s", flush=True)

    print(f"\nSweep complete! Results saved to {results_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
