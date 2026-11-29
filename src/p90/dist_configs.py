"""Generate end-user configs (`dist-configs/<entry-id>/`) and one-command `p90 run` from Catalog v2 entries."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from p90.catalog_v2 import load_catalog_v2, sha256_file, show_catalog_entry
from p90.e2e import (
    _detect_endpoint_and_model,
    _ollama_chat_with_timings,
    _openai_chat_with_timings,
    _run_entry_checker,
    verify_gguf_hash,
)
from p90.runner import _strip_frontmatter, run_renderer
from p90.schema import repo_root
from p90.sendback import build_sendback_system_addendum, check_send_back, parse_send_back

# LFM3-1.7B exact memory physics (verified from GGUF metadata & ops/lfm3-inference-optimisation):
# 1.10 GB weights (Q4_K_M) + 6 global KV layers (12,288 B/tok FP16 or 6,144 B/tok Q8_0) + ~150 MB runtime overhead
LFM3_Q4KM_WEIGHTS_GB = 1.10
CPU_ONLY_EST_RAM_GB = 1.35          # 1.10 GB weights + 1x8K FP16 KV (0.10 GB) + 0.15 GB runtime
CONSUMER_GPU_8GB_EST_VRAM_GB = 1.45 # 1.10 GB weights + 4x8K Q8_0 KV (0.20 GB) + 0.15 GB CUDA scratch


def export_dist_configs(root: Path | None = None, *, out_dir: Path | None = None) -> list[Path]:
    """Generate `dist-configs/<entry-id>/` artifacts strictly from `registry/catalog.v2.json` for certified entries."""
    base = root or repo_root()
    doc = load_catalog_v2(base)
    dest_root = out_dir or (base / "dist-configs")
    written: list[Path] = []

    for entry in doc.get("entries", []):
        if entry.get("status") != "tested":
            continue
        cert = entry.get("certification") or {}
        if cert.get("status") != "certified":
            continue

        eid = entry["id"]
        entry_dir = dest_root / eid
        entry_dir.mkdir(parents=True, exist_ok=True)

        skill_path = base / entry["skill"]["path"]
        skill_text = _strip_frontmatter(skill_path.read_text(encoding="utf-8")).strip()
        model = entry["model"]
        rt = entry["runtime"]
        samp = rt["sampling"]
        gguf_sha = model["gguf_sha256"]
        hf_repo = model["hf_repo"]
        gguf_file = model["file"]
        quant = model["quant"]
        ctx = int(rt["ctx"])
        max_tokens = int(rt["max_tokens"])
        temp = float(samp["temperature"])
        top_p = samp.get("top_p", 1.0)
        top_k = samp.get("top_k", 50)
        seed = int(samp.get("seed", 1))
        hf_url = f"https://huggingface.co/{hf_repo}/resolve/main/{gguf_file}"

        # 1. Ollama Modelfile (generated from catalog entry, never hand-copied)
        modelfile_lines = [
            f"# Generated from registry/catalog.v2.json for entry: {eid}",
            f"# Pinned GGUF: {hf_repo}/{gguf_file} ({quant})",
            f"# Pinned GGUF SHA-256: {gguf_sha}",
            f"# Pinned Skill: {entry['skill']['path']} (sha256={entry['skill']['sha256']})",
            f"FROM hf.co/{hf_repo}:{quant}",
            f"PARAMETER temperature {temp}",
            f"PARAMETER top_p {top_p}",
            f"PARAMETER top_k {top_k}",
            f"PARAMETER seed {seed}",
            f"PARAMETER num_ctx {ctx}",
            f"PARAMETER num_predict {max_tokens}",
            'SYSTEM """',
            skill_text,
            '"""',
            "",
        ]
        mf_path = entry_dir / "Modelfile"
        mf_path.write_text("\n".join(modelfile_lines), encoding="utf-8")
        written.append(mf_path)

        # 2. LM Studio Preset JSON
        lms_preset = {
            "name": f"Project 90 - {eid}",
            "schema_source": "registry/catalog.v2.json",
            "entry_id": eid,
            "model": {
                "hf_repo": hf_repo,
                "file": gguf_file,
                "quant": quant,
                "gguf_sha256": gguf_sha,
                "download_url": hf_url,
            },
            "system_prompt": skill_text,
            "inference_params": {
                "temperature": temp,
                "top_p": top_p,
                "top_k": top_k,
                "seed": seed,
                "max_tokens": max_tokens,
                "context_length": ctx,
                "enable_thinking": False,
            },
            "profiles": {
                "cpu-only": {
                    "gpu_offload_layers": 0,
                    "threads": "auto",
                    "n_parallel": 1,
                    "estimated_ram_gb": CPU_ONLY_EST_RAM_GB,
                },
                "consumer-gpu-8gb": {
                    "gpu_offload_layers": 99,
                    "flash_attention": True,
                    "kv_cache_quant": "q8_0",
                    "n_parallel": 4,
                    "estimated_vram_gb": CONSUMER_GPU_8GB_EST_VRAM_GB,
                    "fits_8gb_vram": True,
                },
            },
        }
        lms_path = entry_dir / "lm-studio-preset.json"
        lms_path.write_text(json.dumps(lms_preset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(lms_path)

        # 3. Plain llama.cpp commands for both profiles (cpu-only and consumer-gpu-8gb)
        cpu_sh = f"""#!/usr/bin/env bash
# Generated from registry/catalog.v2.json for Project 90 entry: {eid}
# Profile: cpu-only (-ngl 0, auto threads, estimated RAM: ~{CPU_ONLY_EST_RAM_GB} GB)
# Pinned GGUF SHA-256: {gguf_sha}
set -euo pipefail

MODEL_FILE="${{1:-{gguf_file}}}"
EXPECTED_SHA="{gguf_sha}"
ACTUAL_SHA="$(sha256sum "$MODEL_FILE" | awk '{{print $1}}')"
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
  echo "ERROR: GGUF SHA-256 mismatch for $MODEL_FILE (expected $EXPECTED_SHA, got $ACTUAL_SHA)" >&2
  exit 1
fi

# Start local OpenAI-compatible server (CPU-only, auto threads):
llama-server \\
  -m "$MODEL_FILE" \\
  --host 127.0.0.1 --port 8090 \\
  -ngl 0 \\
  -c {ctx} -np 1 \\
  --temp {temp} --top-p {top_p} --top-k {top_k} --seed {seed} \\
  --jinja

# One-shot CLI alternative (replace INPUT_FILE with your task file):
# llama-cli -m "$MODEL_FILE" -ngl 0 -c {ctx} -n {max_tokens} --temp {temp} --top-p {top_p} --top-k {top_k} --seed {seed} -f INPUT_FILE
"""
        cpu_path = entry_dir / "llama-cpp-cpu-only.sh"
        cpu_path.write_text(cpu_sh, encoding="utf-8")
        written.append(cpu_path)

        gpu_sh = f"""#!/usr/bin/env bash
# Generated from registry/catalog.v2.json for Project 90 entry: {eid}
# Profile: consumer-gpu-8gb (-ngl 99, flash-attn, Q8_0 KV, -np 4, computed VRAM: ~{CONSUMER_GPU_8GB_EST_VRAM_GB} GB <= 8 GB)
# VRAM math: {LFM3_Q4KM_WEIGHTS_GB} GB weights + 4 slots x 8K ctx x 6,144 B/tok (Q8_0 global KV) (~0.20 GB) + ~0.15 GB scratch
# Pinned GGUF SHA-256: {gguf_sha}
set -euo pipefail

MODEL_FILE="${{1:-{gguf_file}}}"
EXPECTED_SHA="{gguf_sha}"
ACTUAL_SHA="$(sha256sum "$MODEL_FILE" | awk '{{print $1}}')"
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
  echo "ERROR: GGUF SHA-256 mismatch for $MODEL_FILE (expected $EXPECTED_SHA, got $ACTUAL_SHA)" >&2
  exit 1
fi

# Start local OpenAI-compatible server (fits any 8 GB consumer GPU):
llama-server \\
  -m "$MODEL_FILE" \\
  --host 127.0.0.1 --port 8090 \\
  -ngl 99 -fa on -ctk q8_0 -ctv q8_0 \\
  -c {ctx * 4} -np 4 \\
  --temp {temp} --top-p {top_p} --top-k {top_k} --seed {seed} \\
  --jinja
"""
        gpu_path = entry_dir / "llama-cpp-consumer-gpu-8gb.sh"
        gpu_path.write_text(gpu_sh, encoding="utf-8")
        written.append(gpu_path)

        # 4. Machine-readable profiles.json
        profiles_doc = {
            "entry_id": eid,
            "generated_from": "registry/catalog.v2.json",
            "model": model,
            "skill_sha256": entry["skill"]["sha256"],
            "checker_sha256": entry["checker"]["sha256"],
            "one_command_run": f"p90 run {eid} --input <FILE>",
            "profiles": {
                "cpu-only": {
                    "ngl": 0,
                    "threads": "auto",
                    "ctx": ctx,
                    "n_parallel": 1,
                    "estimated_ram_gb": CPU_ONLY_EST_RAM_GB,
                    "script": f"dist-configs/{eid}/llama-cpp-cpu-only.sh",
                },
                "consumer-gpu-8gb": {
                    "ngl": 99,
                    "flash_attention": True,
                    "kv_quant": "q8_0",
                    "ctx_per_slot": ctx,
                    "n_parallel": 4,
                    "computed_vram_gb": CONSUMER_GPU_8GB_EST_VRAM_GB,
                    "fits_8gb_vram": True,
                    "vram_breakdown": "1.10 GB Q4_K_M weights + 0.20 GB Q8_0 KV (4 x 8K x 6,144 B/tok across 6 global KV layers) + 0.15 GB CUDA scratch",
                    "script": f"dist-configs/{eid}/llama-cpp-consumer-gpu-8gb.sh",
                },
            },
        }
        prof_path = entry_dir / "profiles.json"
        prof_path.write_text(json.dumps(profiles_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(prof_path)

    return written


def run_single_input(
    entry_id: str,
    input_text: str,
    *,
    endpoint: str | None = None,
    gguf_path: Path | None = None,
    skip_hash_check: bool = False,
    include_sendback: bool = False,
    max_attempts: int = 3,
    root: Path | None = None,
) -> dict[str, Any]:
    """One-command production execution (`p90 run <entry-id> --input FILE`) driven solely by Catalog v2."""
    base = root or repo_root()
    entry = show_catalog_entry(entry_id, base)
    if entry.get("status") != "tested":
        raise ValueError(f"Entry {entry_id!r} is status={entry.get('status')!r}; only tested entries can be run.")

    if not skip_hash_check:
        verify_gguf_hash(entry, gguf_path=gguf_path)

    skill_path = base / entry["skill"]["path"]
    if sha256_file(skill_path) != entry["skill"]["sha256"]:
        raise ValueError(f"Skill SHA-256 mismatch for {skill_path}")
    checker_path = base / entry["checker"]["path"]
    if sha256_file(checker_path) != entry["checker"]["sha256"]:
        raise ValueError(f"Checker SHA-256 mismatch for {checker_path}")
    renderer_path = (base / entry["skill"]["renderer_path"]) if entry["skill"].get("renderer_path") else None

    rt = entry["runtime"]
    eff_endpoint = endpoint or rt["endpoint_hint"]
    backend_kind, api_model, server_build, _ = _detect_endpoint_and_model(entry, eff_endpoint)

    skill_text = _strip_frontmatter(skill_path.read_text(encoding="utf-8"))
    req_inputs = entry.get("required_inputs") or []
    if include_sendback and req_inputs:
        skill_text += build_sendback_system_addendum(req_inputs)

    samp = rt["sampling"]
    seed = int(samp.get("seed", 1))
    temp = float(samp.get("temperature", 0.1))
    top_p = samp.get("top_p")
    top_k = samp.get("top_k")
    ctx = int(rt.get("ctx", 8192))
    max_tokens = int(rt.get("max_tokens", 1024))
    think = bool(rt.get("think", False))

    messages = [
        {"role": "system", "content": skill_text},
        {"role": "user", "content": input_text},
    ]
    runtime_payload = {"id": "cli-input", "input": input_text}

    final_output = ""
    passed = False
    diagnostics = ""
    attempts = 0
    for attempt in range(1, max_attempts + 1):
        attempts = attempt
        call_seed = seed + (attempt - 1) * 1000
        if backend_kind == "ollama":
            resp = _ollama_chat_with_timings(
                eff_endpoint,
                api_model,
                messages,
                seed=call_seed,
                temperature=temp,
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
                temperature=temp,
                max_tokens=max_tokens,
                top_p=top_p,
                top_k=top_k,
                think=think,
            )
        raw = resp["content"]
        if include_sendback:
            is_sb, _, sb_err = parse_send_back(raw)
            if is_sb and not sb_err:
                sb_cls, sb_diag = check_send_back(req_inputs, input_text, raw)
                final_output = raw
                passed = sb_cls == "send_back_correct"
                diagnostics = "; ".join(sb_diag)
                break

        if renderer_path is not None:
            rendered = run_renderer(renderer_path, raw, runtime_payload)
            if not rendered.passed:
                final_output = raw
                passed = False
                diagnostics = rendered.output
            else:
                final_output = rendered.output
                passed, diagnostics = _run_entry_checker(
                    entry["checker"]["command"], checker_path, "runtime", runtime_payload, final_output
                )
        else:
            final_output = raw
            passed, diagnostics = _run_entry_checker(
                entry["checker"]["command"], checker_path, "runtime", runtime_payload, final_output
            )

        if passed or attempt == max_attempts:
            break

        messages.append({"role": "assistant", "content": raw})
        messages.append(
            {
                "role": "user",
                "content": f"The deterministic checker rejected your output:\n{diagnostics}\n\nFix every FIX line above and output ONLY the corrected final result.",
            }
        )

    return {
        "entry_id": entry_id,
        "passed": passed,
        "attempts": attempts,
        "output": final_output,
        "diagnostics": diagnostics,
        "endpoint": eff_endpoint,
        "backend_kind": backend_kind,
        "server_build": server_build,
    }
