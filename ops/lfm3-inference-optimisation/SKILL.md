---
name: lfm3-inference-optimisation
description: >
  Project 90's LFM3-specialized clone of sybil-solutions/inference-optimisation-skill
  (MIT, commit fda968e). Hill-climbs local serving speed for Liquid AI's LFM3 family
  (LFM3-1.7B text, LFM3-VL-2B vision, LFM3-Omni-2B audio/vision, d1-2B and d1-Omni-2B
  decision heads) on toaster-class laptops, Apple Silicon, CPU-only boxes, and 8/12 GB
  consumer GPUs (RTX 2060 SUPER, RTX 4070) via llama.cpp / llama-server (including
  Gabu multi-head router mode) or Ollama. Computes exact LFM3 hybrid ShortConv/SWA/KV
  ceilings first, runs interleaved A/B controls, enforces memory caps, and gates on
  long-context needle stability and output quality.
---

# LFM3 Inference Optimisation (Project 90 Edition)

Adapted from [`sybil-solutions/inference-optimisation-skill`](https://github.com/sybil-solutions/inference-optimisation-skill) (MIT, commit `fda968e`, preserved in `UPSTREAM-LICENSE`) specifically for **Liquid AI's LFM3 <= 2B model family** and the **Gabu six-head serving architecture** ([`professorpalmer/gabu-lfm3`](https://github.com/professorpalmer/gabu-lfm3)).

You improve how fast LFM3 serves on one machine, with measured evidence:

1. Measure the baseline (`scripts/bench.py`).
2. Calculate the exact LFM3 physics ceiling (`scripts/ceiling.py` + `references/lfm3-architecture.md`).
3. Change one lever at a time.
4. Measure against interleaved controls (`scripts/queue.sh base cand base`, >= 6 samples, medians).
5. Gate on output quality (zero loops, zero empty thinking timeouts) + long-context stability.
6. Log every win AND failure in `PLAN.md` + `ledger.jsonl`, then pin and publish.

Detailed references (read only when needed):

- `references/lfm3-architecture.md`: **START HERE for LFM3.** Exact measured GGUF tensor/layer/KV math (`1,728.8M` params, 13 ShortConv + 5 SWA-256 + 6 global KV layers = `12,288 B/tok` FP16 KV), all 6 Gabu heads with SHA-256s, and measured Gabu verdicts.
- `references/ceilings.md`: general ceiling math and worked examples.
- `references/methodology.md`: measurement traps (stream chunks vs real usage tokens, drift, unified-memory accounting).
- `references/levers.md`: optimization levers ordered by payoff.
- `references/gotchas.md`: llama.cpp / Ollama / Apple / NVIDIA / Intel / AMD traps.
- `references/publishing.md`: pinning, clean builds, and acceptance gates.
- `examples/`: ready-to-run LFM3 ceiling files (`ceiling-lfm3-1.7b-*.json`) and server configs (`config-lfm3-ollama.json`, `config-lfm3-gabu-router.json`).

---

## 0. LFM3-Specific Inventory & Ceilings First

Before touching a single flag, inspect the real LFM3 model and compute its hardware ceiling:

```sh
# Apple Silicon / 100 GB/s toaster laptop baseline
python3 scripts/ceiling.py examples/ceiling-lfm3-1.7b-laptop-100gbs.json

# RTX 4070 12 GB (504 GB/s) or RTX 2060 SUPER 8 GB (448 GB/s) — Gabu targets
python3 scripts/ceiling.py examples/ceiling-lfm3-1.7b-rtx4070.json
python3 scripts/ceiling.py examples/ceiling-lfm3-1.7b-rtx2060s.json
```

Key physics facts of **LFM3 (`lfm3` architecture, 1,728.8M params, 24 blocks)** that shape every tuning decision:

- **Tiny weight footprint:** `Q4_K_M` is `1.0996 GB` (`1,099,627,808 B`); `QAD-Q4_0` (Liquid's quantization-aware 4-bit) is `1.05 GB`. At c1, decode is strictly memory-bandwidth bound (`bandwidth_GBs / 1.10 GB`).
- **Tiny KV footprint (hybrid ShortConv + SWA-256):** Out of 24 blocks, **13 are ShortConv (`l_cache=7`, O(1) constant state)**, **5 are Sliding Window Attention (`window=256`)**, and **ONLY 6 are global KV attention layers (`4 kv_heads x 128 head_dim`)**.
  - Exact global KV = **`12,288 bytes/token` (FP16)** or **`6,144 bytes/token` (Q8_0)**.
  - At P90 working context (`8K` tokens): **only ~100 MB FP16 (~50 MB Q8_0) per slot!**
  - At full `256K` context: **3.22 GB FP16 (1.61 GB Q8_0)**.
- **Thinking-mode trap (CRITICAL for P90 throughput):**
  - On bounded structured tasks (commit cards, JSON extraction, triage), `thinking: on` can burn 800–2,048+ reasoning tokens (~10–30s) and even emit empty `content` if `num_predict <= 1024`.
  - For P90 bounded tasks, benchmark and serve with **`think: false` / `enable_thinking: false`** (~0.4–2.5s/item); reserve `thinking: on` with `max_tokens >= 4096` for code synthesis (`HumanEval 153/164` in Gabu) or hard VL reasoning.

---

## 1. Ground Rules (Non-Negotiable)

1. **One change per experiment.** Derive each `configs/<exp>.json` from the current best.
2. **Control for noise (±5–10%).** Run >= 6 decode samples (median), interleaved `control -> candidate -> control` via `scripts/queue.sh`. Accept only if the candidate beats BOTH neighboring controls and regresses nothing by > 3%.
3. **Fixed host state.** AC power, idle GPU, fixed clock/power profile, one GPU job at a time.
4. **Enforce memory cap (`scripts/mem.sh`).** On unified memory (Apple Silicon / iGPU), count real driver residency (`ioreg`/`vm_stat`/`drm-resident`), not just RSS.
5. **Never compare apples to oranges.** Never compare thinking-on vs thinking-off tok/s or stream chunks vs server `usage` token counts.
6. **Verify outputs, not just tok/s.** Run `p90 eval` on a P90 Certified skill after any lossy lever (quant swap, KV quant, flash-attn change, sampling tweak) to prove **0 failures still holds**!
7. **Log negative results in `PLAN.md`.** Recording what failed prevents future loops from wasting hours.

---

## 2. LFM3 Lever Order (Cheapest & Highest Payoff First)

1. **Quantization choice (`QAD-Q4_0` vs `Q4_K_M` vs `Q8_0`):**
   - Test Liquid's `QAD-Q4_0` (`1.05 GB`) against `Q4_K_M` (`1.10 GB`): smaller bytes/token AND quantization-aware trained. Always verify 0-failure parity with `p90 eval`.
2. **Thinking control & token caps:**
   - Disable thinking (`enable_thinking: false` / `"think": false`) for bounded P90 JSON/classification skills (10–25× wall-time speedup).
3. **Batch concurrency (`-np 4` / `-np 8` / `-np 16`) for high-volume P90 queues:**
   - Because LFM3 decode is bandwidth-bound at ~1.1 GB/step and each 8K slot costs only ~50–100 MB KV, batching 4–8 parallel requests (email triage, file organization, invoice batching) multiplies aggregate tok/s nearly linearly with minimal per-request latency hit!
4. **KV cache quantization & Flash Attention (`-fa on`, `-ctk q8_0 -ctv q8_0`):**
   - Halves global KV from `12,288` -> `6,144 B/tok`, unlocking all 6 Gabu heads or 16+ concurrent slots on an 8 GB card. Must pass long-context needle + `p90 eval` 0-failure gate.
5. **Prefix caching (huge win for P90 skills!):**
   - Every P90 skill sends the **exact same `SKILL.md` system prompt** on every item. Confirm `cached_tokens > 0` in server logs / `llama-server --cache-reuse 256` so prompt prefill drops near zero on item 2..N!
6. **Multi-head Gabu routing (`llama-server --models-dir --models-max`) & CPU head offload:**
   - Keep `LFM3-1.7B` (text), `LFM3-VL-2B` (charts/OCR/screenshots), `LFM3-Omni-2B` (audio — note `LFM3-Audio-2B` is redundant per Gabu), and `d1-2B` (`/v1/systemone` single-pass calibrated decisions) behind one OpenAI-compatible router.
   - Measure head-flip latency (upstream router ~0.85–1.54 s vs pinned-RAM copy 46–78 ms).
   - For audio ears alongside a busy GPU: test `LFM3-Omni-2B` on **CPU with `--no-op-offload`** (measured `0.74 s/utterance` in Gabu!).
7. **Batch/ubatch & thread tuning (`-b`, `-ub`, `-t`, CUDA/Metal graphs):**
   - Sweep `-b 512/1024/2048` and `-ub 256/512` for prefill vs decode stall balance; on CPU-only toasters sweep `-t` to physical performance cores only (never hyperthreads).
8. **Speculative decoding / n-gram / prompt-lookup:**
   - For LFM3-1.7B, a separate draft model rarely beats the 1.1 GB target's own bandwidth cost — test **n-gram / prompt-lookup speculative decoding** (`--lookup-cache-dynamic`) first for structured JSON extraction/diff tasks where output tokens repeat input tokens!

---

## 3. Quick Start on Local LFM3

```sh
S=ops/lfm3-inference-optimisation

# 1. Compute your hardware ceiling first
python3 $S/scripts/ceiling.py $S/examples/ceiling-lfm3-1.7b-laptop-100gbs.json

# 2. Benchmark local Ollama LFM3-1.7B baseline
python3 $S/scripts/bench.py run $S/examples/config-lfm3-ollama.json --long 8192
python3 $S/scripts/bench.py show

# 3. Interleaved A/B between baseline and candidate config
bash $S/scripts/queue.sh configs/base.json configs/cand.json configs/base.json

# 4. Re-verify P90 0-failure bar after any engine/quant change
PYTHONPATH=src python3 -m p90 eval conventional-commit --mode distilled --split heldout --seeds 3
PYTHONPATH=src python3 -m p90 eval invoice-extract --mode distilled --split heldout --seeds 3
```
