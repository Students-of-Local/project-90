# LFM3 Architecture & Gabu Empirical Reference

Exact measurements pulled directly from `hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M` (local GGUF metadata) and [`professorpalmer/gabu-lfm3`](https://github.com/professorpalmer/gabu-lfm3) (2026-10-28/30 studies on RTX 4070 12 GB and RTX 2060 SUPER 8 GB).

---

## 1. Exact LFM3 Backbone Specs (`lfm3` GGUF Metadata)

All six LFM3 heads share the **exact same 24-block hybrid architecture** (`287` tensors, `1,728,801,600` parameters):

| Parameter | Exact Value | Impact on Inference Optimisation |
| --- | --- | --- |
| `general.architecture` | `lfm3` | Supported in upstream `llama.cpp` (`src/models/lfm3.cpp`, commit `>= 39febd2ad`) |
| `general.parameter_count` | `1,728,801,600` (`1.73B`) | Well under P90's `<= 3.0B` toaster ceiling |
| `lfm3.block_count` | `24` | Hybrid: 13 ShortConv + 5 SWA-256 + 6 Global Attention |
| ShortConv blocks (`head_count_kv=0`) | `13` (`l_cache = 7`) | **O(1) constant state** — zero KV growth with sequence length |
| Sliding-Window blocks (`SWA = 256`) | `5` (blocks 4, 8, 12, 16, 20) | **Bounded KV** (capped at 256 tokens max) |
| Global Attention blocks | `6` (blocks 2, 6, 10, 14, 18, 22) | Only 6 layers grow KV with full context |
| `head_count` / `head_count_kv` | `16` / `4` (4:1 GQA) | `key_length = value_length = 128` |
| `embedding_length` / `feed_forward_length` | `2048` / `7680` | Compact GEMV footprint |
| `lfm3.context_length` | `262,144` (`256K`) | `rope.freq_base = 1,000,000` (`10,000` for SWA) |
| **Global KV bytes / token (FP16)** | **`12,288 B/tok`** | `6 layers * 2 (K+V) * 4 kv_heads * 128 dim * 2 B` = **3.22 GB @ 256K**, **100 MB @ 8K** |
| **Global KV bytes / token (Q8_0)** | **`6,144 B/tok`** | **1.61 GB @ 256K**, **50 MB @ 8K** |
| Recommended sampling | `temp=0.1, top_k=50, repeat_penalty=1.1` | Use `think: false` for bounded P90 JSON tasks |

---

## 2. The Six Gabu LFM3 Heads (Pinned GGUF Manifest)

Source: `professorpalmer/gabu-lfm3/docs/research/feasibility-20261028/data/models_manifest.json` (`~8.96 GB` total for all 6 heads + encoders):

| Head | Repo & File | Size | Modality / Role in Project 90 |
| --- | --- | --- | --- |
| **Text** | `LiquidAI/LFM3-1.7B-GGUF` (`LFM3-1.7B-Q4_K_M.gguf`, or `QAD-Q4_0` `1.05 GB`) | `1.10 GB` | General P90 structured JSON, extraction, commits, data/email ops (`153/164` HumanEval thinking-on; `60/60` P90 blind thinking-off) |
| **VL (Vision)** | `LiquidAI/LFM3-VL-2B-GGUF` (`Q4_K_M` + `mmproj-Q8_0`) | `1.10 + 0.20 GB` | **Gabu standout:** beats Gemma 4 12B (+11.4 ChartQA, +9.0 OCRBench), Qwen3.5-9B/4B, and Bonsai 27B at **3–8x speed**. Ideal for receipt photos, screenshots, charts, PDFs, labels |
| **Omni** | `LiquidAI/LFM3-Omni-2B-GGUF` (`Q4_K_M` + `mmproj-Q8_0`) | `1.10 + 0.54 GB` | Vision + Audio + Text. Matches Audio head on WER (**makes `LFM3-Audio-2B` redundant**). Runs ASR on **CPU in 0.74 s/utterance** (`--no-op-offload`) |
| **Audio** | `LiquidAI/LFM3-Audio-2B-GGUF` (`Q4_K_M` + `mmproj-Q8_0`) | `1.10 + 0.34 GB` | Redundant with `LFM3-Omni-2B` on ASR WER per Gabu verdict |
| **d1 (Decision)** | `LiquidAI/d1-2B-GGUF` (`Q4_K_M` + `mmproj-Q8_0`) | `1.10 + 0.20 GB` | Single-pass typed decisions with calibrated probabilities (`llama-server` `/v1/systemone`) — ideal for high-speed email triage, routing, classification |
| **d1-Omni** | `LiquidAI/d1-Omni-2B-GGUF` (`Q8_0` + `mmproj-Q8_0`) | `1.85 + 0.33 GB` | Multimodal single-pass calibrated decisions (audio + vision + text) |

---

## 3. Measured Gabu Findings That Guide P90 Tuning

1. **All 6 heads share architecture, NOT weights** (F3 shared-base study): cosine similarity between heads is `0.78–0.985` across two lineages (Vision: `VL -> d1`; Audio: `Audio -> Omni -> d1-Omni`), so each head needs its own weight file.
2. **Router head-flip timing** (F2 study): upstream `llama-server --models-dir --models-max` LRU flip takes `0.85–1.54 s` end-to-end; pinned host-RAM copy is only `46–78 ms` (meaning an in-process flip can reach `~0.15 s`).
3. **8 GB vs 12 GB VRAM budget:** All 6 Q4 heads fit simultaneously on 12 GB only at `ctx 8192`; on 8 GB cards use `--models-max 2` (or keep `LFM3-1.7B` + `LFM3-VL-2B` hot and run `LFM3-Omni-2B` on CPU with `--no-op-offload`!).
4. **Why P90 beats raw small-model agents:** In Gabu, bare `LFM3-1.7B` scored only `16–18%` on AppWorld and `10/17` (`0/6` hard) on Marionette open-ended agent tasks, and `N=8` docstring sampling without thinking hit `134–135/164` vs `153/164` thinking-on. Project 90 solves this by restricting `LFM3` to **bounded P-vs-NP tasks** paired with fast deterministic scripts (`check` + `render`) where `think: false` hits **100% (0 failures)** in under 1–4 seconds.
