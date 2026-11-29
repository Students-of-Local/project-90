---
name: lfm3-inference-optimisation
description: >
  Project 90's LFM3 inference optimisation skill (v2). Tunes local serving speed
  for <=3B Liquid students (LFM3-1.7B first) for both max single-stream tok/s and
  max aggregate throughput on llama.cpp / llama-server across consumer and datacenter
  GPUs (including dual-GPU RTX 4080 Laptop sm_89 + Tesla V100S sm_70 setups).
---

# LFM3 Inference Optimisation (Project 90 v2)

Adapted from [`sybil-solutions/inference-optimisation-skill`](https://github.com/sybil-solutions/inference-optimisation-skill) (MIT, `fda968e`, see `UPSTREAM-LICENSE`) for **<=3B Liquid students (`LFM3-1.7B` first)**. Every claim below is explicitly tagged **`[MEASURED]`** (observed on target hardware with provenance), **`[SOURCED]`** (documented upstream), or **`[ASSUMED]`** (hypothesis to verify by measurement).

---

## 1. Core Serving Architecture (`llama-server`)

### a) Parallel Slots (`-np`), Continuous Batching, and Unified KV
- **`[SOURCED]`** `-np, --parallel N` sets server slot count (default `-1` = auto). Continuous batching (`-cb`) is ON by default. `-kvu/--kv-unified` shares one KV pool across slots (enabled by default when slots are auto); `--kv-unified-per-slot N` caps each slot's context and sizes the shared pool to `n_parallel * N` when `-c` is omitted. Source: [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).
- **`[SOURCED]`** Without `--kv-unified-per-slot`, per-slot context is `n_ctx_slot = -c / -np`. To guarantee `C` tokens per concurrent request, set `-c (C * np)`. Source: [llama.cpp#5732](https://github.com/ggml-org/llama.cpp/issues/5732).
- **`[SOURCED]`** A shared unified KV pool can be exhausted by concurrent long prompts, causing HTTP 500 across in-flight requests; `--no-kv-unified` isolates fixed per-slot buffers. Source: [Pei Digital note](https://ceo.peidigital.com.br/en/llama-server-http-500-context-size-exceeded/).
- **`[SOURCED]`** The server builds one batch of up to `-b` tokens across all active slots per step and splits it into `-ub` micro-batches; `server_context` is single-threaded, so heavy host post-processing caps multi-slot throughput. Sources: [llama.cpp#8567](https://github.com/ggml-org/llama.cpp/discussions/8567), [server README-dev](https://github.com/ggml-org/llama.cpp/blob/7cadbfce/tools/server/README-dev.md).
- **`[MEASURED]`** Sizing `-c` for P90 skills: inspect `skills/*/evals/*.jsonl` + `SKILL.md` + `max_tokens`. Current monorepo skills (`conventional-commit`, `invoice-extract`) have `SKILL.md` ~836–891 est. tokens, case p95 <= 485 chars (~130 tokens), and `max_tokens` 512–1024 (up to 3 retry turns). **`[ASSUMED]`** `4096` tokens/slot (`-c (4096 * np)`) comfortably covers p95 prompt + completion + retries; verify against `prompt_tokens + completion_tokens` in sweep logs.

### b) Quantization Choice for `LFM3-1.7B`
- **`[SOURCED]`** `LFM3-1.7B` is a 1.73B dense hybrid model (24 layers: 13 gated ShortConv + 5 sliding-window attention + 6 global attention; 256K ctx; 128K vocab; GGUF defaults: `temp=0.1, top_k=50, repeat_penalty=1.1`). Requires `llama.cpp >= b11960` (Liquid tested `b12359`). Sources: [Liquid LFM3-1.7B docs](https://docs.liquid.ai/lfm/models/lfm3-1.7b), [LiquidAI/LFM3-1.7B-GGUF](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF), [llama.cpp#31252](https://github.com/ggml-org/llama.cpp/pull/31252).
- **`[SOURCED]`** Candidate quants:
  - `Q4_0` (`LFM3-1.7B-QAD-Q4_0.gguf`): Quantization-Aware-Distillation checkpoint trained to recover Q4_0 accuracy.
  - `Q4_K_M` (`LFM3-1.7B-Q4_K_M.gguf`): Liquid recommended & current Project 90 certified quant.
  - `Q8_0` and `F16`: higher precision baselines; F16 also tests max DSpark draft speedup.
  - `NVFP4`: Blackwell-only acceleration (not accelerated on Ada `sm_89` or Volta `sm_70`).
- **Quality gate (non-negotiable):** Any quant other than the certified quant (`Q4_K_M`) is **speed-only** until re-validated at 0 failures on P90 heldout splits across 3 seeds.

### c) Batching (`-b`/`-ub`), Flash Attention (`-fa`), and KV Quant (`-ctk`/`-ctv`)
- **`[SOURCED]`** Defaults: `-b 2048`, `-ub 512`, `-fa auto`, `-ctk f16 -ctv f16`. Allowed KV types: `f32, f16, bf16, f8_e4m3, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1`. Source: [server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).
- **`[SOURCED]`** **Matched-pair FA caveat:** `GGML_CUDA_FA_QUANTS` defaults to compiling matched pairs only (`q4_0-q4_0`, `q8_0-q8_0`, `f16-f16`, `bf16-bf16`). Mixed pairs (e.g., `-ctk q8_0 -ctv q4_0`) fall back to the `f16-f16` kernel with a warning and can silently regress speed. Quantized V cache requires Flash Attention (`-fa on`). Source: [llama.cpp docs/build.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md).
- **`[ASSUMED]`** Because only 6/24 LFM3 layers keep global KV (and 5 keep SWA-256 KV), KV memory per slot is small (~50–100 MB at 4K–8K ctx), so F16 KV may avoid dequant overhead without constraining `-np` — **measure F16 vs Q8_0 KV on each GPU**.

### d) Dual-GPU Placement: RTX 4080 Laptop 12 GB (`sm_89`) + Tesla V100S 32 GB (`sm_70`)
- **`[SOURCED]`** Volta (`sm_70`, V100S) specifics:
  - No native BF16 or int8 tensor cores; MMQ is not default on Volta and cuBLAS defaults to FP32 compute. Build must include both `sm_70` and `sm_89` (`-DCMAKE_CUDA_ARCHITECTURES="70;89"`). Source: [docs/build.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md).
  - PTX-MMA FlashAttention kernels are Turing+; Volta uses the older WMMA path ([PR #11583](https://github.com/ggml-org/llama.cpp/pull/11583), fix [PR #11615](https://github.com/ggml-org/llama.cpp/pull/11615)).
  - SM70 lacks `cp.async`/`ldmatrix`, so `flash_attn_tile` cannot run; long-KV single-query decode with quantized KV falls back to `flash_attn_ext_vec` (re-dequantizing per query head) ([discussion #32513](https://github.com/ggml-org/llama.cpp/discussions/32513)). Architectural FA gap vs Ampere is ~2x on Xavier SM72 data ([issue #28037](https://github.com/ggml-org/llama.cpp/issues/28037)).
  - Volta tensor cores in `mul_mat_f` (MMF) accelerated small-batch prefill 1.3–2.3x at ubatch 2–128 on V100-PCIE-32GB ([PR #16843](https://github.com/ggml-org/llama.cpp/pull/16843)).
- **`[SOURCED]`** Multi-GPU flags: `-sm none|layer(default)|row(deprecated)|tensor(experimental)`, `-ts` proportions, `-mg` main GPU for `-sm none`, `-dev` device selection. Source: [docs/multi-gpu.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/multi-gpu.md).
- **`[ASSUMED]`** Never split a ~1 GB student across a PCIe/Thunderbolt-linked heterogeneous pair (transfer latency hurts). Pin one instance per GPU via `CUDA_VISIBLE_DEVICES=<n>` or `-dev CUDA<n> -sm none`.
- **`[ASSUMED]`** **Hypothesis to MEASURE:** Tesla V100S HBM2 bandwidth (~1,134 GB/s spec, ~900 GB/s eff even at 150 W cap) vs RTX 4080 Laptop GDDR6 (~432 GB/s spec, ~380 GB/s eff). Single-stream decode of a ~1 GB model is bandwidth/launch-bound, so V100S may beat the 4080 Laptop on c1 decode, while the 4080 (`sm_89`) may win on prefill or high-`-np` compute. Measure both GPUs independently.

### e) Multi-Instance vs Single High-`-np` Server
- **`[ASSUMED]`** Within ONE GPU, one server with high `-np` shares weight reads across active slots via continuous batching, typically beating N independent `-np 1` servers competing for SMs/bandwidth. Always MEASURE `1x(-np 16)` vs `2x(-np 8)` on the same GPU. Split instances across *different* GPUs (e.g., Student A on GPU 0 + Student B on GPU 1) to scale total aggregate throughput.

### f) Speculative Decoding for <=3B Students
- **`[SOURCED]`** Current llama.cpp flags: `--spec-type` (`none`, `ngram-mod`, `ngram-simple`, `draft-dspark`, `draft-simple`, `draft-mtp`, etc.), `--spec-draft-n-max` (default 3), `--spec-draft-n-min`, `-md`/`-hfd`, `-ngld`, `-devd`, `-ctkd`/`-ctvd`. Legacy `--draft-max` is REMOVED. Source: [llama.cpp docs/speculative.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md).
- **`[SOURCED]`** **Draftless `ngram-mod`:** ~16 MB shared hash pool (`--spec-type ngram-mod --spec-ngram-mod-n-match 24 --spec-ngram-mod-n-min 48 --spec-ngram-mod-n-max 64`, lowerable for dense models). Strong fit when output copies spans from input (extraction, reformatting).
- **`[SOURCED]`** **DSpark drafter:** Liquid publishes no official LFM3-1.7B DSpark drafter (`docs.liquid.ai/lfm/key-concepts/speculative-decoding`: "largest speedup with 16-bit targets; with Q4 the speedup is much smaller... measure on your hardware"). Community drafter [`rasyosef/LFM3-1.7B-DSpark-GGUF`](https://huggingface.co/rasyosef/LFM3-1.7B-DSpark-GGUF) (~0.3B, block 8, F16 641 MB; use **F16, not BF16** on V100) claims c1 speedup on BF16 A100; note upstream `docs/speculative.md` lists Qwen3-backbone support only, so verify spec init in server logs and `draft_n`/`draft_n_accepted` in response timings.
- **`[ASSUMED]`** Speculation may speed up c1 latency while **hurting aggregate throughput at high `-np`** (competes with batching for compute). Measure both c1 and target `-np`, and spot-check greedy (temp=0) output identity on 5 prompts against non-spec.

### g) Thinking Control & Batched Determinism
- **`[MEASURED]`** LFM3 can burn its token budget inside `<think>` / `reasoning_content` unless thinking is disabled. Always pass `"chat_template_kwargs": {"enable_thinking": false}` (and/or `--reasoning off` / `--reasoning-budget 0` where supported) for bounded P90 tasks, verify zero `<think>` leakage in raw replies, and report **visible answer tok/s** separately from **total tok/s**.
- **`[ASSUMED]`** Continuous batching (`-np > 1`) can alter floating-point reduction order vs `-np 1`. Always run the **determinism check**: compare 20 prompts at `seed=42, temperature=0` under `-np 1` vs `-np 16` and report `% byte-identical` replies as `[MEASURED]`.

---

## 2. Measured Sweep Method & Provenance

Every optimization sweep must follow this 5-stage protocol (implemented in `scripts/sweep_runner.py` and `scripts/load_test.py`):
1. **Kernel grid (`llama-bench`, [README](https://github.com/ggml-org/llama.cpp/blob/master/tools/llama-bench/README.md)):** per GPU (`CUDA_VISIBLE_DEVICES=0` / `1`), quants `{Q4_0, Q4_K_M, Q8_0, F16}` × `-fa {1,0}` × `pp512` and `tg128`, `-r 3`, `-o jsonl`. Note `[SOURCED]` `llama-bench` excludes tokenization and sampling time.
2. **Micro-batch & KV quant (`llama-bench`):** top 2 quants/GPU × `-ub {256,512,1024}` × `-ctk/-ctv {f16/f16, q8_0/q8_0}` with `-fa 1`.
3. **Batched scaling (`llama-batched-bench`, [README](https://github.com/ggml-org/llama.cpp/blob/master/tools/batched-bench/README.md)):** `-npl 1,2,4,8,16,32,64 -npp 512 -ntg 128` (and optional `-pps` shared prompt) for best config/GPU; reports `S_PP`, `S_TG` (`B*TG/T_TG` aggregate), and `T_PP` (~TTFT).
4. **End-to-end HTTP load test (`scripts/load_test.py`):** real P90 prompts from `skills/*/evals/*.jsonl` against `llama-server /v1/chat/completions` at concurrency `1, 4, 8, 16, 32, 64` with matching `-np` and `-c = per_slot_ctx * np` (plus optional `1x(-np 16)` vs `2x(-np 8)` same-GPU comparison). Record aggregate visible & total tok/s, single-stream tok/s, per-request p50/p95 latency & TTFT, server `timings`, peak VRAM per GPU (`nvidia-smi` polling), and full raw JSON replies.
5. **Speculative decoding & determinism:** compare `none` vs `ngram-mod` vs `draft-dspark` at c1 and chosen `-np` (report `draft_n`/`draft_n_accepted` + 5-prompt greedy equivalence); compare `-np 1` vs `-np 16` on 20 prompts at `temp=0, seed=42` (`% byte-identical`).

### Required Provenance Block (every bench & harness run)
Every saved log/JSONL record must carry:
- `project90_git_sha` + `project90_dirty`
- `gguf_path` + `gguf_sha256`
- `llama_cpp_version` (`llama-server --version`: build number + commit)
- `cuda_version`, `nvidia_driver`, `gpu_name`, `gpu_index`
- `argv` (exact full command line), `seed`, `-c`, `-np`, `-b`, `-ub`, `-fa`, `-ctk`, `-ctv`, `spec_settings`, `thinking_off`
- Per-request **raw response JSON**

---

## 3. Quick Start

```sh
S=ops/lfm3-inference-optimisation

# 1. Exact hybrid-KV VRAM & theoretical bandwidth ceiling (reads real GGUF metadata when --gguf is passed)
python3 $S/scripts/ceiling.py $S/examples/ceiling-lfm3-1.7b-parish1-4080.json
python3 $S/scripts/ceiling.py $S/examples/ceiling-lfm3-1.7b-parish1-v100s.json --gguf ~/models/liquid/LFM3-1.7B-Q4_K_M.gguf

# 2. End-to-end concurrent P90 HTTP load test against a running llama-server
python3 $S/scripts/load_test.py --base-url http://127.0.0.1:8090 --model lfm3-1.7b --concurrency 1,4,8,16 --out run.jsonl

# 3. Full bounded parish1 sweep
python3 $S/scripts/sweep_runner.py --llama-dir ~/.local/opt/llama.cpp-b12823 --models-dir ~/models/liquid --out-dir $S/runs/2026-11-28-parish1
```

## 4. Measured Results (Parish1, 2026-11-28)
*(Provenance: `llama.cpp 1.1.0-dev build 12823 commit 3ab385146`, CUDA `13.0`, NVIDIA Driver `580.178.04`, GPU 0 `RTX 4080 Laptop 12 GB sm_89`, GPU 1 `Tesla V100S-PCIE-32GB sm_70` at 150 W cap sharing power/VRAM with Ollama; full raw JSONL + replies in `runs/2026-11-28-parish1/results.jsonl` and `SWEEP.md`.)*

- **`[MEASURED]` GPU placement (4080 vs V100S):** On `LFM3-1.7B` quantized (`Q4_K_M`, `-fa on`), the **RTX 4080 Laptop (`sm_89`) beat the Tesla V100S (`sm_70`)** on both kernel decode (`159.8` vs `124.5–147.2 tok/s` tg128), prefill (`13,969` vs `5,166–7,212 tok/s` pp512), and batched scaling (`3,045.2 tok/s` at `B=64` vs `992.7 tok/s` peak at `B=32`). On pure `F16` (`llama-bench -fa 1`), V100S beat 4080 (`84.9` vs `66.0 tok/s`), confirming the HBM2 bandwidth advantage applies only when Volta's missing int8/MMQ/FA-tile paths don't dominate.
- **`[MEASURED]` Flash Attention & KV dtype:** `-fa on` beat `-fa off` across every quant on both GPUs (+15–17% on GPU 0). `f16/f16` KV beat `q8_0/q8_0` KV on `Q4_K_M` on **both** GPUs (`156.7` vs `153.0 tok/s` on 4080; `147.2` vs `119.5 tok/s` on V100S, confirming Volta `flash_attn_ext_vec` quantized-KV overhead).
- **`[MEASURED]` Quant trade-off (`QAD-Q4_0` vs `Q4_K_M` vs `Q8_0` vs `F16`):** `QAD-Q4_0` slightly led `Q4_K_M` in `llama-bench` (`167.8` vs `159.8 tok/s` on 4080), while end-to-end HTTP on real P90 prompts favored `Q4_K_M` (`329.4` vs `321.2 tok/s` at `-np 32`). Certified `Q4_K_M` is deployed by default.
- **`[MEASURED]` Prefix caching (`--cache-reuse 256`) + `-b 4096`:** Raised end-to-end P90 HTTP aggregate throughput on GPU 0 (`Q4_K_M`, `-np 32`, thinking off, 0 reasoning leaks) from **`329.4 tok/s` -> `419.2 tok/s` (+27.3%)** and cut p50 latency from `8.06 s` to `6.12 s`.
- **`[MEASURED]` Multi-instance vs single high-`-np` on GPU 0:** `2x(-np 8)` (`279.6 tok/s`, `5,625 MiB`) beat `1x(-np 16)` (`235.2 tok/s`, `4,282 MiB`), while `1x(-np 32)` (`329.4` / `419.2 tok/s` with prefix reuse, `5,188 MiB`) beat both with less VRAM than `2x(-np 8)`.
- **`[MEASURED]` Speculative decoding (`draft-dspark` & `ngram-mod`):**
  - `rasyosef/LFM3-1.7B-DSpark-GGUF` (`F16`, `--spec-type draft-dspark --spec-draft-n-max 8`) **initializes and works** on `LFM3-1.7B`: boosted `c=1` `Q4_K_M` by `+13%` on 4080 (`117.4 -> 132.6 tok/s`, `21.6%` accept, `100%` greedy match) and `+25%` on V100S (`119.2 -> 149.0 tok/s`, `21.3%` accept, `80%` greedy match), and boosted `c=1` `F16` by `+61%` on 4080 (`67.5 -> 108.6 tok/s`, `100%` greedy match).
  - **At `-np 16`, DSpark regressed aggregate throughput badly** (`-31.6%` on 4080: `234.2 -> 160.2 tok/s`; `-53.6%` on V100S: `167.4 -> 77.7 tok/s`). Leave DSpark OFF on batch servers.
  - `ngram-mod` had ~0% overhead on 4080 (`117.4 -> 118.4` c1, `234.2 -> 256.0` c16, `100%` greedy match) and regressed c16 on V100S (`167.4 -> 132.3`).
- **`[MEASURED]` Batched determinism (`-np 1` vs `-np 16`, 20 P90 prompts, `seed=42, temp=0`, GPU 0 `Q4_K_M`):** **`14/20 (70.0%)` byte-identical** replies (batching alters FP reduction order on 30% of prompts; deterministic checker + P90 skill loop absorbs minor phrasing differences).
- **`[MEASURED]` Before vs After (vs Ollama `LFM3-1.7B` baseline `72.74 tok/s` c1):** `llama-server` on GPU 0 reached `129.3 tok/s` HTTP c1 (`+78%`), `419.2 tok/s` HTTP c32 (`5.8x`), and `3,045.2 tok/s` `llama-batched-bench` `B=64` (`41.9x`).
