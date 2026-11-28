#!/usr/bin/env python3
"""Render SWEEP.md summary tables from sweep_runner.py results.jsonl."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def render_sweep_md(results_path: Path, baseline_json: Path | None = None) -> str:
    records = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    lines: list[str] = ["# Parish1 LFM3-1.7B & Liquid Comparators Inference Sweep", ""]

    # Provenance header from first record with provenance
    prov = next((r["provenance"] for r in records if r.get("provenance")), {})
    if prov:
        lines.append("## Provenance")
        lines.append(f"- **Timestamp (UTC):** `{prov.get('timestamp_utc')}`")
        lines.append(f"- **project-90 git SHA:** `{prov.get('project90_git_sha')}` (dirty=`{prov.get('project90_dirty')}`)")
        lines.append(f"- **llama.cpp:** `{prov.get('llama_cpp_version')}`")
        lines.append(f"- **CUDA / Driver:** CUDA `{prov.get('cuda_version')}`, NVIDIA Driver `{prov.get('nvidia_driver')}`")
        for g in prov.get("all_gpus") or []:
            lines.append(f"- **GPU {g['index']}:** `{g['name']}` ({g['memory_total']})")
        lines.append("")

    # Unique GGUFs & sha256
    ggufs: dict[str, str] = {}
    for r in records:
        p = r.get("provenance") or {}
        if p.get("gguf_path") and p.get("gguf_sha256"):
            ggufs[Path(p["gguf_path"]).name] = p["gguf_sha256"]
    if ggufs:
        lines.append("## Model GGUF Checksums (SHA-256)")
        lines.append("| File | SHA-256 |")
        lines.append("| --- | --- |")
        for name, digest in sorted(ggufs.items()):
            lines.append(f"| `{name}` | `{digest}` |")
        lines.append("")

    # 1. llama-bench quant x -fa grid
    bench_recs = [r for r in records if r.get("kind") == "llama_bench" and "_bench_" in r.get("label", "")]
    if bench_recs:
        lines.append("## 1. Kernel Grid (`llama-bench`, `-r 3`, `pp512` & `tg128`)")
        lines.append("| GPU | Label | Quant | FA | KV (K/V) | ubatch | pp512 (tok/s) | tg128 (tok/s) |")
        lines.append("| --- | --- | --- | --- | --- | ---: | ---: | ---: |")
        # Group rows by (gpu, label, fa, ctk, ctv, ub)
        grouped: dict[tuple[Any, ...], dict[str, Any]] = {}
        for r in bench_recs:
            gidx = r["gpu_index"]
            lbl = r["label"]
            for row in r.get("rows") or []:
                key = (
                    gidx, lbl, row.get("model_type") or Path(row.get("model_filename", "")).name,
                    row.get("flash_attn"), f"{row.get('type_k', 'f16')}/{row.get('type_v', 'f16')}",
                    row.get("n_ubatch"),
                )
                ent = grouped.setdefault(key, {"pp512": None, "tg128": None})
                if row.get("n_prompt") == 512 and row.get("n_gen") == 0:
                    ent["pp512"] = row.get("avg_ts")
                elif row.get("n_gen") == 128 and row.get("n_prompt") == 0:
                    ent["tg128"] = row.get("avg_ts")
        for (gidx, lbl, mtype, fa, kv, ub), vals in grouped.items():
            pp = f"{vals['pp512']:.1f}" if vals["pp512"] is not None else "-"
            tg = f"{vals['tg128']:.1f}" if vals["tg128"] is not None else "-"
            lines.append(f"| GPU {gidx} | `{lbl}` | `{mtype}` | {fa} | `{kv}` | {ub} | {pp} | {tg} |")
        lines.append("")

    # 2. llama-batched-bench
    batched_recs = [r for r in records if r.get("kind") == "llama_batched_bench"]
    if batched_recs:
        lines.append("## 2. Batched Scaling (`llama-batched-bench`, `-npp 512 -ntg 128`)")
        lines.append("| GPU | Label | B (-npl) | S_PP (tok/s) | S_TG agg (tok/s) | T_PP (s) |")
        lines.append("| --- | --- | ---: | ---: | ---: | ---: |")
        for r in batched_recs:
            for row in r.get("table") or []:
                lines.append(
                    f"| GPU {r['gpu_index']} | `{r['label']}` | {row['B']} | "
                    f"{row['S_PP_tps']:.1f} | {row['S_TG_tps']:.1f} | {row['T_PP_s']:.3f} |"
                )
        lines.append("")

    # 3. End-to-end HTTP load test
    http_recs = [r for r in records if r.get("kind") == "http_load_test"]
    if http_recs:
        lines.append("## 3. End-to-End HTTP Load Test (`/v1/chat/completions`, real P90 prompts, thinking off)")
        lines.append("| GPU | Config | c (-np) | ok | Agg Visible (tok/s) | Agg Total (tok/s) | c1/stream med (tok/s) | Lat p50 (ms) | Lat p95 (ms) | TTFT p50 (ms) | Leaks | Peak VRAM (MiB) |")
        lines.append("| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
        for r in http_recs:
            m = r["metrics"]
            vram = ", ".join(f"g{k}:{v}" for k, v in sorted(m.get("peak_vram_mib", {}).items()))
            lines.append(
                f"| GPU {r['gpu_index']} | `{r['label']}` | {m['concurrency']} | {m['succeeded']}/{m['num_requests']} | "
                f"{m['agg_tps_visible']:.1f} | {m['agg_tps_total']:.1f} | {m['per_stream_med_tps_visible']:.1f} | "
                f"{m['latency_p50_ms']:.0f} | {m['latency_p95_ms']:.0f} | {m['ttft_p50_ms']:.0f} | "
                f"{m['reasoning_leaks']} | `{vram}` |"
            )
        lines.append("")

    # Multi-instance comparison
    multi_recs = [r for r in records if r.get("kind") == "multi_instance_compare"]
    if multi_recs:
        lines.append("## 3b. Same-GPU Multi-Instance vs Single High-`-np` Comparison")
        for r in multi_recs:
            lines.append(
                f"- `{r['label']}` (GPU {r['gpu_index']}): wall={r['wall_s']}s, "
                f"combined agg_vis=**{r['agg_tps_visible']} tok/s** (agg_tot={r['agg_tps_total']} tok/s), "
                f"peak_vram={r['peak_vram_mib']}"
            )
        lines.append("")

    # 4. Speculative decoding
    spec_recs = [r for r in records if r.get("kind") in ("spec_bench", "spec_error")]
    if spec_recs:
        lines.append("## 4. Speculative Decoding (`none` vs `ngram-mod` vs `draft-dspark`)")
        lines.append("| GPU | Config | c | Agg Vis (tok/s) | Stream Med (tok/s) | Lat p50 (ms) | TTFT p50 (ms) | Draft Acc | Greedy Eq (5 prompts) |")
        lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |")
        for r in spec_recs:
            if r["kind"] == "spec_error":
                lines.append(f"| GPU {r['gpu_index']} | `{r['label']}` | - | ERROR | - | - | - | - | `{r['error'][:80]}` |")
                continue
            m = r["metrics"]
            dstr = f"{m['draft_n_accepted']}/{m['draft_n']} ({m['draft_accept_pct']:.1f}%)" if m.get("draft_n") else "0/0"
            gstr = f"{r['greedy_match_pct_vs_none']}%" if r.get("greedy_match_pct_vs_none") is not None else "-"
            lines.append(
                f"| GPU {r['gpu_index']} | `{r['label']}` | {m['concurrency']} | {m['agg_tps_visible']:.1f} | "
                f"{m['per_stream_med_tps_visible']:.1f} | {m['latency_p50_ms']:.0f} | {m['ttft_p50_ms']:.0f} | "
                f"{dstr} | {gstr} |"
            )
        lines.append("")

    # 5. Determinism
    det_recs = [r for r in records if r.get("kind") == "determinism_check"]
    if det_recs:
        lines.append("## 5. Batched Determinism Check (`-np 1` vs `-np 16`, temp=0, seed=42)")
        for r in det_recs:
            lines.append(
                f"- GPU {r['gpu_index']}: **{r['identical_count']}/{r['num_prompts']} ({r['byte_identical_pct']}%) byte-identical** replies."
            )
        lines.append("")

    # 6. Comparators
    comp_recs = [r for r in records if r.get("kind") == "llama_bench" and r.get("label", "").startswith("comparator_")]
    if comp_recs:
        lines.append("## 6. Comparator Models (`llama-bench`, `Q4_K_M`, `-fa 1`, no sweep)")
        lines.append("| GPU | Comparator | pp512 (tok/s) | tg128 (tok/s) |")
        lines.append("| --- | --- | ---: | ---: |")
        for r in comp_recs:
            pp = next((row["avg_ts"] for row in r.get("rows", []) if row.get("n_prompt") == 512 and row.get("n_gen") == 0), None)
            tg = next((row["avg_ts"] for row in r.get("rows", []) if row.get("n_gen") == 128 and row.get("n_prompt") == 0), None)
            pp_s = f"{pp:.1f}" if pp is not None else "-"
            tg_s = f"{tg:.1f}" if tg is not None else "-"
            lines.append(f"| GPU {r['gpu_index']} | `{r['label']}` | {pp_s} | {tg_s} |")
        lines.append("")

    # 7. Before vs After (if baseline_json provided)
    if baseline_json and baseline_json.is_file():
        b = json.loads(baseline_json.read_text(encoding="utf-8"))
        lines.append("## 7. Before vs After (Ollama Baseline vs Tuned `llama-server`)")
        lines.append(f"- **Before (Ollama LFM3-1.7B, c=1, 3-run median):** decode `{b.get('median_eval_tps')}` tok/s, prompt eval `{b.get('median_prompt_tps')}` tok/s (Theon active: `{b.get('theon_active')}`).")
        best_c1 = max((r for r in http_recs if r["metrics"]["concurrency"] == 1), key=lambda x: x["metrics"]["per_stream_med_tps_visible"], default=None)
        best_agg = max(http_recs, key=lambda x: x["metrics"]["agg_tps_visible"], default=None)
        if best_c1:
            m = best_c1["metrics"]
            lines.append(f"- **After best c=1 (`{best_c1['label']}`):** stream median `{m['per_stream_med_tps_visible']}` tok/s (agg `{m['agg_tps_visible']}` tok/s).")
        if best_agg:
            m = best_agg["metrics"]
            lines.append(f"- **After peak aggregate (`{best_agg['label']}`):** `{m['agg_tps_visible']}` visible tok/s at c={m['concurrency']} (p50 lat `{m['latency_p50_ms']}` ms, p95 `{m['latency_p95_ms']}` ms).")
        lines.append("")

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results_jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--baseline-json", default=None)
    args = ap.parse_args(argv)
    md = render_sweep_md(Path(args.results_jsonl), Path(args.baseline_json) if args.baseline_json else None)
    Path(args.out).write_text(md, encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
