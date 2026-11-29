# LFM3 Architecture & Empirical Reference

Grounded in `LiquidAI/LFM3-1.7B-GGUF` metadata ([HF model card](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF), [Liquid docs](https://docs.liquid.ai/lfm/models/lfm3-1.7b), [llama.cpp#31252](https://github.com/ggml-org/llama.cpp/pull/31252)) and [`professorpalmer/gabu-lfm3`](https://github.com/professorpalmer/gabu-lfm3). Claims are tagged `[SOURCED]`, `[MEASURED]`, or `[ASSUMED]`.

---

## 1. Exact LFM3-1.7B Backbone Specs (`lfm3` GGUF Metadata)

All LFM3 1.7B/2B heads share the 24-block hybrid architecture (`[SOURCED]`):

| Parameter | Value | Impact on Inference Optimisation | Tag |
| --- | --- | --- | --- |
| `general.architecture` | `lfm3` | Supported in `llama.cpp >= b11960` (Liquid tested `b12359`) | `[SOURCED]` |
| `general.parameter_count` | `1,728,801,600` (`1.73B`) | Well under P90 `<= 3.0B` toaster cap | `[SOURCED]` |
| `lfm3.block_count` | `24` | 13 ShortConv + 5 SWA + 6 Global Attention | `[SOURCED]` |
| ShortConv blocks (`head_count_kv=0`) | `13` (`l_cache = 7`) | Fixed per-sequence recurrent state (~0.61 MiB/slot FP32), zero growth with context | `[SOURCED]` |
| Sliding-Window blocks (`SWA`) | `5` (window `256` tokens) | Bounded KV capped at `min(per_slot_ctx, swa_window)` tokens/slot | `[SOURCED]` |
| Global Attention blocks | `6` | Only 6 layers grow KV linearly with `per_slot_ctx` | `[SOURCED]` |
| `head_count` / `head_count_kv` | `16` / `4` (4:1 GQA) | `key_length = value_length = 128` | `[SOURCED]` |
| `embedding_length` / `feed_forward_length` | `2048` / `7680` | Compact GEMV footprint | `[SOURCED]` |
| `lfm3.context_length` | `262,144` (`256K`) | `vocab = 128K` | `[SOURCED]` |
| Global KV bytes / token (`f16`/`f16`) | `12,288 B/tok` | `6 * 2 * 4 * 128 * 2 B` = **48 MiB @ 4K**, **96 MiB @ 8K**, **3.0 GiB @ 256K** | `[SOURCED]` |
| Global KV bytes / token (`q8_0`/`q8_0`) | `6,528 B/tok` (exact 34B/32) | ~`6,144 B/tok` payload + scale overhead = **~25.5 MiB @ 4K**, **~51 MiB @ 8K** | `[SOURCED]` |
| Recommended sampling | `temp=0.1, top_k=50, repeat_penalty=1.1` | Stored in GGUF; use `enable_thinking: false` for bounded P90 tasks | `[SOURCED]` |

> **Always read the live GGUF:** Pass `--gguf /path/to/model.gguf` to `scripts/ceiling.py` (or inspect `llama-server` startup logs) so exact layer counts, `l_cache`, `sliding_window`, and file byte sizes come from the real checkpoint rather than assumptions.

---

## 2. LFM3-1.7B Quantization Variants

| Quant | File (`LiquidAI/LFM3-1.7B-GGUF`) | Role & Quality Gate | Tag |
| --- | --- | --- | --- |
| `QAD-Q4_0` | `LFM3-1.7B-QAD-Q4_0.gguf` | Quantization-Aware-Distillation Q4_0 checkpoint; speed candidate only until 0-fail P90 heldout parity is proven | `[SOURCED]` |
| `Q4_K_M` | `LFM3-1.7B-Q4_K_M.gguf` | Liquid recommended; **current Project 90 certified student quant** | `[SOURCED]` |
| `Q8_0` | `LFM3-1.7B-Q8_0.gguf` | Near-lossless speed/quality reference | `[SOURCED]` |
| `F16` | `LFM3-1.7B-F16.gguf` | Full FP16 baseline + max DSpark draft speedup test target (V100-safe; no BF16 on Volta) | `[SOURCED]` |

---

## 3. Speculative Decoding Reference

- **Draftless `ngram-mod` (`[SOURCED]`):** `--spec-type ngram-mod` uses a ~16 MB shared hash pool across slots ([docs/speculative.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md)). Promising for P90 extraction/diff tasks where outputs repeat input tokens (`[ASSUMED]` until measured).
- **DSpark (`[SOURCED]`):** Liquid ships no official LFM3-1.7B DSpark drafter ([Liquid spec-decoding docs](https://docs.liquid.ai/lfm/key-concepts/speculative-decoding)). Community drafter [`rasyosef/LFM3-1.7B-DSpark-GGUF`](https://huggingface.co/rasyosef/LFM3-1.7B-DSpark-GGUF) (~0.3B, block 8, F16 ~641 MB) requires checking `--spec-type draft-dspark` initialization and response `timings.draft_n` / `timings.draft_n_accepted`. Use F16 (never BF16) on Tesla V100S (`sm_70`).

---

## 4. Comparator Models (Non-Student)

- `LiquidAI/LFM2.5-8B-A1B-GGUF` (`Q4_K_M`): MoE comparator (8B total, 1B active) — NOT a P90 <=3B student.
- `LiquidAI/LFM2.5-24B-A2B-GGUF` (`Q4_K_M`): MoE comparator (24B total, 2B active) — NOT a P90 <=3B student; needs ~18+ GB VRAM (place on V100S only when not conflicting with Theon's 24B stage).
