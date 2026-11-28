#!/usr/bin/env python3
"""LFM3 hybrid-layout VRAM, slot-capacity, and theoretical ceiling calculator (stdlib only).

Usage:
  python3 ceiling.py <config.json> [--gguf /path/to/model.gguf] [--json]

Supports both:
  1. v2 fleet/VRAM configs (quant_weights_gb, hybrid layer counts, per_slot_ctx,
     np_values, gpu_vram_gb, reserved_headroom_gb, kv_types, optional bandwidth_gbs).
  2. Legacy ceiling JSONs (dense_gb, lm_head_gb, experts_gb, kv_bytes_per_token,
     contexts, concurrency, spec) for backward compatibility.

When --gguf is supplied, reads exact architecture metadata (block_count, attention
head_count_kv per layer, key_length, value_length, sliding_window, shortconv.l_cache,
embedding_length, file size) directly from the GGUF v2/v3 header rather than guessing.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

# Bytes per element for llama.cpp KV cache types (including quantization block scale overhead).
# SOURCED from ggml block structs: f32=4, f16/bf16=2, q8_0=34/32=1.0625, q4_0=18/32=0.5625,
# q4_1=20/32=0.625, q5_0=22/32=0.6875, q5_1=24/32=0.75, f8_e4m3=1.0.
KV_DTYPE_BYTES: dict[str, float] = {
    "f32": 4.0,
    "f16": 2.0,
    "bf16": 2.0,
    "f8_e4m3": 1.0,
    "q8_0": 34.0 / 32.0,
    "q5_1": 24.0 / 32.0,
    "q5_0": 22.0 / 32.0,
    "q4_1": 20.0 / 32.0,
    "q4_0": 18.0 / 32.0,
    "iq4_nl": 18.0 / 32.0,
}

# GGUF value type IDs (GGUF v2/v3 spec)
_GGUF_SCALAR_FMTS: dict[int, str] = {
    0: "<B",   # UINT8
    1: "<b",   # INT8
    2: "<H",   # UINT16
    3: "<h",   # INT16
    4: "<I",   # UINT32
    5: "<i",   # INT32
    6: "<f",   # FLOAT32
    7: "<?",   # BOOL
    10: "<Q",  # UINT64
    11: "<q",  # INT64
    12: "<d",  # FLOAT64
}


def _read_gguf_string(f) -> str:
    (length,) = struct.unpack("<Q", f.read(8))
    return f.read(length).decode("utf-8", errors="replace")


def _read_gguf_value(f, vtype: int) -> Any:
    if vtype in _GGUF_SCALAR_FMTS:
        fmt = _GGUF_SCALAR_FMTS[vtype]
        return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]
    if vtype == 8:  # STRING
        return _read_gguf_string(f)
    if vtype == 9:  # ARRAY
        elem_type, count = struct.unpack("<IQ", f.read(12))
        if count > 256:
            # Skip large arrays (e.g. tokenizer vocab) without loading them into memory
            if elem_type in _GGUF_SCALAR_FMTS:
                f.seek(count * struct.calcsize(_GGUF_SCALAR_FMTS[elem_type]), os.SEEK_CUR)
                return f"<array len={count}>"
            if elem_type == 8:
                for _ in range(count):
                    (slen,) = struct.unpack("<Q", f.read(8))
                    f.seek(slen, os.SEEK_CUR)
                return f"<string_array len={count}>"
        return [_read_gguf_value(f, elem_type) for _ in range(count)]
    raise ValueError(f"Unsupported GGUF value type: {vtype}")


def read_gguf_metadata(path: str | Path) -> dict[str, Any]:
    """Read architecture & hybrid-KV metadata directly from a GGUF v2/v3 file header."""
    p = Path(path)
    kv: dict[str, Any] = {}
    with p.open("rb") as f:
        magic = f.read(4)
        if magic != b"GGUF":
            raise ValueError(f"{p} is not a GGUF file (magic={magic!r})")
        version, tensor_count, kv_count = struct.unpack("<IQQ", f.read(20))
        if version not in (2, 3):
            raise ValueError(f"Unsupported GGUF version: {version}")
        for _ in range(kv_count):
            key = _read_gguf_string(f)
            (vtype,) = struct.unpack("<I", f.read(4))
            val = _read_gguf_value(f, vtype)
            if not key.startswith("tokenizer."):
                kv[key] = val

    arch = str(kv.get("general.architecture", "unknown"))
    block_count = int(kv.get(f"{arch}.block_count", 0))
    embd = int(kv.get(f"{arch}.embedding_length", 0))
    head_count = kv.get(f"{arch}.attention.head_count", 0)
    head_count_kv = kv.get(f"{arch}.attention.head_count_kv", 0)
    key_len = int(kv.get(f"{arch}.attention.key_length", 0))
    val_len = int(kv.get(f"{arch}.attention.value_length", key_len))
    if key_len == 0 and embd and isinstance(head_count, int) and head_count > 0:
        key_len = embd // head_count
        val_len = key_len

    # Hybrid layer classification from per-layer arrays (LFM3 / LFM2 / hybrid GGUF keys)
    swa_window = int(kv.get(f"{arch}.attention.sliding_window", 0) or 0)
    swa_pattern = kv.get(f"{arch}.attention.sliding_window_pattern")
    conv_l_cache = int(kv.get(f"{arch}.shortconv.l_cache", 0) or 0)

    conv_layers = 0
    attn_layers = 0
    kv_heads_nonzero = 0
    if isinstance(head_count_kv, list):
        for h in head_count_kv:
            if int(h) > 0:
                attn_layers += 1
                kv_heads_nonzero = int(h)
            else:
                conv_layers += 1
    else:
        attn_layers = block_count
        kv_heads_nonzero = int(head_count_kv or 0)

    swa_layers = 0
    global_kv_layers = attn_layers
    if isinstance(swa_pattern, list) and attn_layers > 0:
        # In llama.cpp GGUF, sliding_window_pattern may be boolean array (True = SWA) across all blocks
        # or per-attention layer. Count blocks that have both kv_heads > 0 and SWA enabled.
        if isinstance(head_count_kv, list) and len(swa_pattern) == len(head_count_kv):
            swa_layers = sum(1 for h, sw in zip(head_count_kv, swa_pattern) if int(h) > 0 and bool(sw))
            global_kv_layers = attn_layers - swa_layers
        elif len(swa_pattern) == block_count:
            swa_layers = sum(1 for sw in swa_pattern if bool(sw))
            global_kv_layers = max(0, attn_layers - swa_layers)

    if isinstance(head_count, list):
        attn_heads_val = max((int(h) for h in head_count), default=0)
    else:
        attn_heads_val = int(head_count or 0)

    return {
        "gguf_path": str(p),
        "file_size_bytes": p.stat().st_size,
        "file_size_gib": round(p.stat().st_size / (1024**3), 4),
        "file_size_gb": round(p.stat().st_size / 1e9, 4),
        "architecture": arch,
        "tensor_count": tensor_count,
        "block_count": block_count,
        "embedding_length": embd,
        "attn_heads": attn_heads_val,
        "kv_heads": kv_heads_nonzero,
        "key_length": key_len,
        "value_length": val_len,
        "global_kv_layers": global_kv_layers,
        "swa_layers": swa_layers,
        "swa_window": swa_window,
        "conv_layers": conv_layers,
        "conv_l_cache": conv_l_cache,
        "context_length": int(kv.get(f"{arch}.context_length", 0) or 0),
        "raw_keys_subset": {
            k: v for k, v in kv.items()
            if any(tok in k for tok in ("block_count", "head_count", "key_length", "value_length", "sliding_window", "shortconv", "embedding_length", "context_length", "file_type", "parameter_count"))
        },
    }


def kv_bytes_per_token(
    layers: int,
    kv_heads: int,
    key_dim: int,
    val_dim: int | None = None,
    ctk: str = "f16",
    ctv: str = "f16",
) -> float:
    """Exact KV bytes per token for `layers` attention layers."""
    vdim = key_dim if val_dim is None else val_dim
    bk = KV_DTYPE_BYTES[ctk.lower()]
    bv = KV_DTYPE_BYTES[ctv.lower()]
    return float(layers * kv_heads * (key_dim * bk + vdim * bv))


def conv_state_bytes_per_slot(
    conv_layers: int,
    embedding_length: int,
    conv_l_cache: int,
    dtype_bytes: int = 4,
) -> int:
    """Fixed per-sequence ShortConv recurrent state bytes (llama.cpp stores conv state in FP32)."""
    if conv_layers <= 0 or embedding_length <= 0 or conv_l_cache <= 1:
        return 0
    return int(conv_layers * embedding_length * (conv_l_cache - 1) * dtype_bytes)


def compute_slot_vram_breakdown(
    *,
    weights_gb: float,
    global_kv_layers: int,
    swa_layers: int,
    swa_window: int,
    conv_layers: int,
    conv_l_cache: int,
    embedding_length: int,
    kv_heads: int,
    key_dim: int,
    val_dim: int,
    ctk: str,
    ctv: str,
    per_slot_ctx: int,
    np_slots: int,
    gpu_vram_gb: float,
    reserved_headroom_gb: float = 0.0,
    runtime_overhead_gb: float = 0.6,
    draft_weights_gb: float = 0.0,
) -> dict[str, Any]:
    """Compute VRAM breakdown and fit check for a hybrid-layout model at given -np and per-slot ctx."""
    g_bpt = kv_bytes_per_token(global_kv_layers, kv_heads, key_dim, val_dim, ctk, ctv)
    swa_bpt = kv_bytes_per_token(swa_layers, kv_heads, key_dim, val_dim, ctk, ctv)
    effective_swa_toks = min(per_slot_ctx, swa_window) if swa_window > 0 else per_slot_ctx

    global_kv_slot_bytes = g_bpt * per_slot_ctx
    swa_kv_slot_bytes = swa_bpt * effective_swa_toks
    conv_slot_bytes = conv_state_bytes_per_slot(conv_layers, embedding_length, conv_l_cache)
    total_per_slot_bytes = global_kv_slot_bytes + swa_kv_slot_bytes + conv_slot_bytes

    total_kv_state_gb = (total_per_slot_bytes * np_slots) / 1e9
    total_used_gb = weights_gb + draft_weights_gb + total_kv_state_gb + runtime_overhead_gb
    usable_budget_gb = gpu_vram_gb - reserved_headroom_gb
    remaining_gb = usable_budget_gb - total_used_gb

    if total_per_slot_bytes > 0 and usable_budget_gb > (weights_gb + draft_weights_gb + runtime_overhead_gb):
        max_np = int(((usable_budget_gb - weights_gb - draft_weights_gb - runtime_overhead_gb) * 1e9) // total_per_slot_bytes)
    else:
        max_np = 0

    return {
        "np": np_slots,
        "per_slot_ctx": per_slot_ctx,
        "total_ctx": per_slot_ctx * np_slots,
        "ctk": ctk,
        "ctv": ctv,
        "global_kv_bytes_per_token": round(g_bpt, 2),
        "swa_kv_bytes_per_token": round(swa_bpt, 2),
        "per_slot_kv_mb": round((global_kv_slot_bytes + swa_kv_slot_bytes) / 1e6, 2),
        "per_slot_conv_mb": round(conv_slot_bytes / 1e6, 3),
        "per_slot_total_mb": round(total_per_slot_bytes / 1e6, 2),
        "weights_gb": round(weights_gb, 3),
        "draft_weights_gb": round(draft_weights_gb, 3),
        "kv_and_state_gb": round(total_kv_state_gb, 3),
        "runtime_overhead_gb": round(runtime_overhead_gb, 3),
        "total_vram_gb": round(total_used_gb, 3),
        "usable_budget_gb": round(usable_budget_gb, 3),
        "headroom_after_gb": round(remaining_gb, 3),
        "fits": total_used_gb <= usable_budget_gb,
        "max_np_fitting": max_np,
    }


def decode_ceiling(m: dict[str, Any], drafts: int, accept: float, ctx: int = 0, n: int = 1) -> float:
    """Theoretical bandwidth-bound decode upper bound (aggregate tok/s)."""
    union = 1 - (1 - m["top_k"] / m["n_experts"]) ** ((drafts + 1) * n) if m.get("experts_gb") else 0
    if "dense_gb" in m and "lm_head_gb" in m:
        verify = m["dense_gb"] + m["lm_head_gb"] + m.get("experts_gb", 0) * union
    else:
        verify = float(m.get("weights_gb", 0.0)) + m.get("experts_gb", 0) * union
    verify += n * m.get("kv_bytes_per_token", 0) * ctx / 1e9 * (drafts + 1 if m.get("kv_per_verify_row") else 1)
    draft = drafts * n * (m.get("draft_layer_gb", 0) + m.get("draft_head_gb", m.get("lm_head_gb", 0)))
    return m["bandwidth_gbs"] / ((verify + draft) / (accept * n)) * n


def prefill_ceiling(m: dict[str, Any], L: int) -> float:
    """Theoretical compute-bound prefill upper bound (tok/s)."""
    linear = 2 * m["active_params_b"] * 1e9
    attn = 4 * m.get("attn_layers", 0) * m.get("attn_heads", 0) * m.get("head_dim", 0) * (L / 2)
    return m["mfu"] * m["peak_tflops"] * 1e12 / (linear + attn + m.get("extra_flops_per_token", 0))


def evaluate_v2_config(m: dict[str, Any], gguf_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate a v2 hybrid-KV + VRAM budget + optional bandwidth-bound upper bound config."""
    meta = dict(m)
    if gguf_meta:
        for k in ("global_kv_layers", "swa_layers", "swa_window", "conv_layers", "conv_l_cache",
                  "embedding_length", "kv_heads", "key_length", "value_length", "attn_heads"):
            if gguf_meta.get(k):
                meta[k] = gguf_meta[k]

    global_kv_layers = int(meta.get("global_kv_layers", meta.get("attn_layers", 6)))
    swa_layers = int(meta.get("swa_layers", 0))
    swa_window = int(meta.get("swa_window", 256))
    conv_layers = int(meta.get("conv_layers", 0))
    conv_l_cache = int(meta.get("conv_l_cache", 7))
    embd = int(meta.get("embedding_length", 2048))
    kv_heads = int(meta.get("kv_heads", 4))
    key_dim = int(meta.get("key_length", meta.get("head_dim", 128)))
    val_dim = int(meta.get("value_length", key_dim))

    gpu_name = meta.get("gpu_name", "GPU")
    gpu_vram_gb = float(meta["gpu_vram_gb"])
    reserved_gb = float(meta.get("reserved_headroom_gb", 0.0))
    overhead_gb = float(meta.get("runtime_overhead_gb", 0.6))
    draft_gb = float(meta.get("draft_weights_gb", 0.0))
    per_slot_ctx = int(meta.get("per_slot_ctx", 4096))
    np_values = [int(x) for x in meta.get("np_values", [1, 4, 8, 16, 32, 64])]
    kv_pairs = meta.get("kv_pairs", [["f16", "f16"], ["q8_0", "q8_0"]])
    bandwidth_gbs = meta.get("bandwidth_gbs")

    quants: dict[str, float] = dict(meta.get("quant_weights_gb", {}))
    if gguf_meta and not quants:
        quants[Path(gguf_meta["gguf_path"]).stem] = gguf_meta["file_size_gb"]
    elif gguf_meta:
        quants[f"gguf:{Path(gguf_meta['gguf_path']).name}"] = gguf_meta["file_size_gb"]

    rows: list[dict[str, Any]] = []
    for qname, w_gb in quants.items():
        for ctk, ctv in kv_pairs:
            for np_slots in np_values:
                bd = compute_slot_vram_breakdown(
                    weights_gb=float(w_gb),
                    global_kv_layers=global_kv_layers,
                    swa_layers=swa_layers,
                    swa_window=swa_window,
                    conv_layers=conv_layers,
                    conv_l_cache=conv_l_cache,
                    embedding_length=embd,
                    kv_heads=kv_heads,
                    key_dim=key_dim,
                    val_dim=val_dim,
                    ctk=ctk,
                    ctv=ctv,
                    per_slot_ctx=per_slot_ctx,
                    np_slots=np_slots,
                    gpu_vram_gb=gpu_vram_gb,
                    reserved_headroom_gb=reserved_gb,
                    runtime_overhead_gb=overhead_gb,
                    draft_weights_gb=draft_gb,
                )
                row = {"quant": qname, **bd}
                if bandwidth_gbs:
                    # Theoretical upper bound: weights read once per step + KV/conv read per active slot
                    bytes_per_step_gb = float(w_gb) + draft_gb + (bd["per_slot_total_mb"] * np_slots) / 1000.0
                    row["theoretical_agg_upper_bound_tps"] = round((float(bandwidth_gbs) / bytes_per_step_gb) * np_slots, 1)
                    row["theoretical_c1_upper_bound_tps"] = round(float(bandwidth_gbs) / (float(w_gb) + draft_gb + bd["per_slot_total_mb"] / 1000.0), 1)
                rows.append(row)

    return {
        "mode": "v2_hybrid_vram",
        "gpu_name": gpu_name,
        "gpu_vram_gb": gpu_vram_gb,
        "reserved_headroom_gb": reserved_gb,
        "usable_budget_gb": round(gpu_vram_gb - reserved_gb, 3),
        "runtime_overhead_gb": overhead_gb,
        "per_slot_ctx": per_slot_ctx,
        "bandwidth_gbs": bandwidth_gbs,
        "bandwidth_bound_label": "THEORETICAL UPPER BOUND (memory-bandwidth bound; actual tok/s is lower due to kernel efficiency, scheduling, and launch overhead)",
        "architecture_source": "gguf_metadata" if gguf_meta else "config_json",
        "layout": {
            "global_kv_layers": global_kv_layers,
            "swa_layers": swa_layers,
            "swa_window": swa_window,
            "conv_layers": conv_layers,
            "conv_l_cache": conv_l_cache,
            "embedding_length": embd,
            "kv_heads": kv_heads,
            "key_length": key_dim,
            "value_length": val_dim,
        },
        "rows": rows,
    }


def _print_v2(report: dict[str, Any]) -> None:
    lay = report["layout"]
    print(f"GPU: {report['gpu_name']} ({report['gpu_vram_gb']} GB total - {report['reserved_headroom_gb']} GB reserved = {report['usable_budget_gb']} GB usable)")
    print(
        f"Hybrid layout [{report['architecture_source']}]: "
        f"{lay['global_kv_layers']} global KV + {lay['swa_layers']} SWA-{lay['swa_window']} + "
        f"{lay['conv_layers']} ShortConv (l_cache={lay['conv_l_cache']}), "
        f"{lay['kv_heads']} kv_heads x {lay['key_length']} dim, per_slot_ctx={report['per_slot_ctx']}"
    )
    if report.get("bandwidth_gbs"):
        print(f"Bandwidth: {report['bandwidth_gbs']} GB/s -> {report['bandwidth_bound_label']}")
    print()
    hdr = f"{'quant':12s} {'kv':9s} {'np':>4s} {'-c':>7s} {'wt_GB':>6s} {'kv_GB':>6s} {'tot_GB':>6s} {'free':>6s} {'max_np':>6s} {'fit':>4s}"
    if report.get("bandwidth_gbs"):
        hdr += f" {'theo_c1':>8s} {'theo_agg':>9s}"
    print(hdr)
    print("-" * len(hdr))
    for r in report["rows"]:
        line = (
            f"{r['quant'][:12]:12s} {r['ctk']+'/'+r['ctv']:9s} {r['np']:4d} {r['total_ctx']:7d} "
            f"{r['weights_gb']:6.2f} {r['kv_and_state_gb']:6.2f} {r['total_vram_gb']:6.2f} "
            f"{r['headroom_after_gb']:6.2f} {r['max_np_fitting']:6d} {'YES' if r['fits'] else 'NO':>4s}"
        )
        if report.get("bandwidth_gbs"):
            line += f" {r['theoretical_c1_upper_bound_tps']:8.1f} {r['theoretical_agg_upper_bound_tps']:9.1f}"
        print(line)


def _print_legacy(m: dict[str, Any]) -> None:
    print(f"bandwidth {m['bandwidth_gbs']} GB/s, peak {m['peak_tflops']} TFLOPS, MFU {m['mfu']} [THEORETICAL UPPER BOUND]")
    for n in m.get("concurrency", [1]):
        print(f"\nDecode theoretical upper bound, concurrency {n} (aggregate tok/s):")
        print("  drafts accept" + "".join(f"{c // 1024:>8}K" for c in m.get("contexts", [0])))
        for s in m.get("spec", [{"drafts": 0, "accept": 1.0}]):
            row = "".join(f"{decode_ceiling(m, s['drafts'], s['accept'], c, n):9.0f}" for c in m.get("contexts", [0]))
            print(f"  {s['drafts']:>6} {s['accept']:>6}{row}")
    print("\nPrefill theoretical upper bound (tok/s, practical MFU):")
    for L in m.get("contexts", [4096]):
        print(f"  {L // 1024:>4}K {prefill_ceiling(m, L):8.0f}")
    if m.get("kv_bytes_per_token"):
        print("\nKV: {:.2f} GB per 256K-token stream".format(m["kv_bytes_per_token"] * 262144 / 1e9))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="LFM3 hybrid-KV VRAM & theoretical ceiling calculator")
    ap.add_argument("config", help="Path to ceiling JSON config")
    ap.add_argument("--gguf", default=None, help="Optional GGUF file to read real hybrid architecture metadata from")
    ap.add_argument("--json", action="store_true", help="Output JSON instead of text table")
    args = ap.parse_args(argv)

    m = json.loads(Path(args.config).read_text(encoding="utf-8"))
    gguf_meta = read_gguf_metadata(args.gguf) if args.gguf else None

    if "gpu_vram_gb" in m or "quant_weights_gb" in m:
        report = evaluate_v2_config(m, gguf_meta=gguf_meta)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            _print_v2(report)
    else:
        if args.json:
            print(json.dumps({"mode": "legacy", "config": m, "gguf_meta": gguf_meta}, indent=2))
        else:
            _print_legacy(m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
