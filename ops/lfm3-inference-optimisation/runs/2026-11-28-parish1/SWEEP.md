# Parish1 LFM3-1.7B & Liquid Comparators Inference Sweep

## Provenance
- **Timestamp (UTC):** `2026-11-28T13:42:38Z`
- **project-90 git SHA:** `120a74d7845ab92115ab73f5502df6c73e0e6fd0` (dirty=`False`)
- **llama.cpp:** `version: 1.1.0-dev (build 12823, commit 3ab385146)
built with GNU 13.3.0 for Linux x86_64`
- **CUDA / Driver:** CUDA `13.0`, NVIDIA Driver `580.178.04`
- **GPU 0:** `NVIDIA GeForce RTX 4080 Laptop GPU` (12282 MiB)
- **GPU 1:** `Tesla V100S-PCIE-32GB` (32768 MiB)

## Model GGUF Checksums (SHA-256)
| File | SHA-256 |
| --- | --- |
| `LFM2.5-8B-A1B-Q4_K_M.gguf` | `4923ec14f06b968b74d663e5949867d2d9c3bf13a20b8be1a9f9af39989b2bb0` |
| `LFM2.5-24B-A2B-Q4_K_M.gguf` | `d3334405b96228eb9908cdebb5c6194908f2da64282bda852afc3a3910c64e7d` |
| `LFM3-1.7B-DSpark-F16.gguf` | `e19a9316efa5bfc3c81705747b643efcb6d1cd177dfafcef26ddceabf27e1600` |
| `LFM3-1.7B-F16.gguf` | `b7ab8b69a85e4dfbf62cdfd0e02d7d051ed09f2c5b84c701771dddb073b85970` |
| `LFM3-1.7B-Q4_K_M.gguf` | `3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4` |
| `LFM3-1.7B-Q8_0.gguf` | `8f6b24182258205e9e01e21f1f24a1f208c1e8115578825d202ce39976af20b6` |
| `LFM3-1.7B-QAD-Q4_0.gguf` | `43a7d09a0e9cba91b63eb7052488b9564569bddfd65754d2e426465e572a7452` |

## 1. Kernel Grid (`llama-bench`, `-r 3`, `pp512` & `tg128`)
| GPU | Label | Quant | FA | KV (K/V) | ubatch | pp512 (tok/s) | tg128 (tok/s) |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
| GPU 0 | `gpu0_bench_QAD-Q4_0_fa` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 512 | 13460.4 | 167.8 |
| GPU 0 | `gpu0_bench_QAD-Q4_0_fa` | `lfm3 1.7B Q4_0` | 0 | `f16/f16` | 512 | 10076.9 | 142.9 |
| GPU 0 | `gpu0_bench_Q4_K_M_fa` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 512 | 13969.0 | 159.8 |
| GPU 0 | `gpu0_bench_Q4_K_M_fa` | `lfm3 1.7B Q4_K - Medium` | 0 | `f16/f16` | 512 | 11355.1 | 138.7 |
| GPU 0 | `gpu0_bench_Q8_0_fa` | `lfm3 1.7B Q8_0` | 1 | `f16/f16` | 512 | 9473.1 | 109.1 |
| GPU 0 | `gpu0_bench_Q8_0_fa` | `lfm3 1.7B Q8_0` | 0 | `f16/f16` | 512 | 8015.8 | 106.9 |
| GPU 0 | `gpu0_bench_F16_fa` | `lfm3 1.7B F16` | 1 | `f16/f16` | 512 | 8024.3 | 66.0 |
| GPU 0 | `gpu0_bench_F16_fa` | `lfm3 1.7B F16` | 0 | `f16/f16` | 512 | 7399.4 | 60.6 |
| GPU 0 | `gpu0_bench_QAD-Q4_0_kvf16_ub` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 256 | 11980.2 | 164.7 |
| GPU 0 | `gpu0_bench_QAD-Q4_0_kvf16_ub` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 512 | 9824.0 | 165.3 |
| GPU 0 | `gpu0_bench_QAD-Q4_0_kvf16_ub` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 1024 | 8606.2 | 163.1 |
| GPU 0 | `gpu0_bench_QAD-Q4_0_kvq8_0_ub` | `lfm3 1.7B Q4_0` | 1 | `q8_0/q8_0` | 256 | 13009.1 | 161.0 |
| GPU 0 | `gpu0_bench_QAD-Q4_0_kvq8_0_ub` | `lfm3 1.7B Q4_0` | 1 | `q8_0/q8_0` | 512 | 9820.3 | 161.3 |
| GPU 0 | `gpu0_bench_QAD-Q4_0_kvq8_0_ub` | `lfm3 1.7B Q4_0` | 1 | `q8_0/q8_0` | 1024 | 12116.9 | 157.4 |
| GPU 0 | `gpu0_bench_Q4_K_M_kvf16_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 256 | 10834.1 | 156.6 |
| GPU 0 | `gpu0_bench_Q4_K_M_kvf16_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 512 | 9101.4 | 156.7 |
| GPU 0 | `gpu0_bench_Q4_K_M_kvf16_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 1024 | 10232.3 | 156.0 |
| GPU 0 | `gpu0_bench_Q4_K_M_kvq8_0_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `q8_0/q8_0` | 256 | 10865.1 | 154.0 |
| GPU 0 | `gpu0_bench_Q4_K_M_kvq8_0_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `q8_0/q8_0` | 512 | 11880.4 | 153.0 |
| GPU 0 | `gpu0_bench_Q4_K_M_kvq8_0_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `q8_0/q8_0` | 1024 | 13234.8 | 153.4 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_fa` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 512 | 5090.3 | 129.8 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_fa` | `lfm3 1.7B Q4_0` | 0 | `f16/f16` | 512 | 4660.2 | 127.8 |
| GPU 1 | `gpu1_bench_Q4_K_M_fa` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 512 | 5166.1 | 124.5 |
| GPU 1 | `gpu1_bench_Q4_K_M_fa` | `lfm3 1.7B Q4_K - Medium` | 0 | `f16/f16` | 512 | 4667.7 | 120.0 |
| GPU 1 | `gpu1_bench_Q8_0_fa` | `lfm3 1.7B Q8_0` | 1 | `f16/f16` | 512 | 6190.0 | 98.0 |
| GPU 1 | `gpu1_bench_Q8_0_fa` | `lfm3 1.7B Q8_0` | 0 | `f16/f16` | 512 | 5507.5 | 96.4 |
| GPU 1 | `gpu1_bench_F16_fa` | `lfm3 1.7B F16` | 1 | `f16/f16` | 512 | 6523.9 | 84.9 |
| GPU 1 | `gpu1_bench_F16_fa` | `lfm3 1.7B F16` | 0 | `f16/f16` | 512 | 5362.6 | 81.0 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_kvf16_ub` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 256 | 3562.8 | 125.0 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_kvf16_ub` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 512 | 4064.7 | 122.8 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_kvf16_ub` | `lfm3 1.7B Q4_0` | 1 | `f16/f16` | 1024 | 5118.4 | 123.8 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_kvq8_0_ub` | `lfm3 1.7B Q4_0` | 1 | `q8_0/q8_0` | 256 | 4520.5 | 150.8 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_kvq8_0_ub` | `lfm3 1.7B Q4_0` | 1 | `q8_0/q8_0` | 512 | 6346.8 | 157.9 |
| GPU 1 | `gpu1_bench_QAD-Q4_0_kvq8_0_ub` | `lfm3 1.7B Q4_0` | 1 | `q8_0/q8_0` | 1024 | 5663.2 | 144.4 |
| GPU 1 | `gpu1_bench_Q4_K_M_kvf16_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 256 | 4556.9 | 141.4 |
| GPU 1 | `gpu1_bench_Q4_K_M_kvf16_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 512 | 6180.8 | 147.2 |
| GPU 1 | `gpu1_bench_Q4_K_M_kvf16_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `f16/f16` | 1024 | 7211.9 | 115.3 |
| GPU 1 | `gpu1_bench_Q4_K_M_kvq8_0_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `q8_0/q8_0` | 256 | 3452.9 | 115.1 |
| GPU 1 | `gpu1_bench_Q4_K_M_kvq8_0_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `q8_0/q8_0` | 512 | 4901.8 | 119.5 |
| GPU 1 | `gpu1_bench_Q4_K_M_kvq8_0_ub` | `lfm3 1.7B Q4_K - Medium` | 1 | `q8_0/q8_0` | 1024 | 4729.2 | 116.1 |

## 2. Batched Scaling (`llama-batched-bench`, `-npp 512 -ntg 128`)
| GPU | Label | B (-npl) | S_PP (tok/s) | S_TG agg (tok/s) | T_PP (s) |
| --- | --- | ---: | ---: | ---: | ---: |
| GPU 0 | `gpu0_batched_QAD-Q4_0_kvf16_ub512` | 1 | 9387.6 | 147.6 | 0.055 |
| GPU 0 | `gpu0_batched_QAD-Q4_0_kvf16_ub512` | 2 | 14718.6 | 302.6 | 0.070 |
| GPU 0 | `gpu0_batched_QAD-Q4_0_kvf16_ub512` | 4 | 8993.4 | 488.4 | 0.228 |
| GPU 0 | `gpu0_batched_QAD-Q4_0_kvf16_ub512` | 8 | 9098.9 | 824.7 | 0.450 |
| GPU 0 | `gpu0_batched_QAD-Q4_0_kvf16_ub512` | 16 | 9135.3 | 1571.2 | 0.897 |
| GPU 0 | `gpu0_batched_QAD-Q4_0_kvf16_ub512` | 32 | 9731.7 | 2192.5 | 1.684 |
| GPU 0 | `gpu0_batched_QAD-Q4_0_kvf16_ub512` | 64 | 10037.0 | 3110.6 | 3.265 |
| GPU 0 | `gpu0_batched_Q4_K_M_kvf16_ub512` | 1 | 3666.8 | 156.5 | 0.140 |
| GPU 0 | `gpu0_batched_Q4_K_M_kvf16_ub512` | 2 | 8440.1 | 287.3 | 0.121 |
| GPU 0 | `gpu0_batched_Q4_K_M_kvf16_ub512` | 4 | 8396.5 | 493.0 | 0.244 |
| GPU 0 | `gpu0_batched_Q4_K_M_kvf16_ub512` | 8 | 13727.3 | 950.9 | 0.298 |
| GPU 0 | `gpu0_batched_Q4_K_M_kvf16_ub512` | 16 | 10607.3 | 1610.4 | 0.772 |
| GPU 0 | `gpu0_batched_Q4_K_M_kvf16_ub512` | 32 | 10715.3 | 2348.0 | 1.529 |
| GPU 0 | `gpu0_batched_Q4_K_M_kvf16_ub512` | 64 | 9910.8 | 3045.2 | 3.306 |
| GPU 1 | `gpu1_batched_QAD-Q4_0_kvq8_0_ub512` | 1 | 3635.2 | 116.2 | 0.141 |
| GPU 1 | `gpu1_batched_QAD-Q4_0_kvq8_0_ub512` | 2 | 4880.6 | 216.3 | 0.210 |
| GPU 1 | `gpu1_batched_QAD-Q4_0_kvq8_0_ub512` | 4 | 5131.1 | 334.4 | 0.399 |
| GPU 1 | `gpu1_batched_QAD-Q4_0_kvq8_0_ub512` | 8 | 5319.2 | 453.4 | 0.770 |
| GPU 1 | `gpu1_batched_QAD-Q4_0_kvq8_0_ub512` | 16 | 5352.1 | 597.9 | 1.531 |
| GPU 1 | `gpu1_batched_QAD-Q4_0_kvq8_0_ub512` | 32 | 5368.9 | 995.5 | 3.052 |
| GPU 1 | `gpu1_batched_QAD-Q4_0_kvq8_0_ub512` | 64 | 5299.5 | 725.0 | 6.183 |
| GPU 1 | `gpu1_batched_Q4_K_M_kvq8_0_ub512` | 1 | 4879.6 | 143.8 | 0.105 |
| GPU 1 | `gpu1_batched_Q4_K_M_kvq8_0_ub512` | 2 | 6252.3 | 208.0 | 0.164 |
| GPU 1 | `gpu1_batched_Q4_K_M_kvq8_0_ub512` | 4 | 6211.6 | 365.1 | 0.330 |
| GPU 1 | `gpu1_batched_Q4_K_M_kvq8_0_ub512` | 8 | 6107.6 | 624.5 | 0.671 |
| GPU 1 | `gpu1_batched_Q4_K_M_kvq8_0_ub512` | 16 | 6514.0 | 756.6 | 1.258 |
| GPU 1 | `gpu1_batched_Q4_K_M_kvq8_0_ub512` | 32 | 6535.9 | 992.7 | 2.507 |
| GPU 1 | `gpu1_batched_Q4_K_M_kvq8_0_ub512` | 64 | 6519.7 | 846.4 | 5.026 |

## 3. End-to-End HTTP Load Test (`/v1/chat/completions`, real P90 prompts, thinking off)
| GPU | Config | c (-np) | ok | Agg Visible (tok/s) | Agg Total (tok/s) | c1/stream med (tok/s) | Lat p50 (ms) | Lat p95 (ms) | TTFT p50 (ms) | Leaks | Peak VRAM (MiB) |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| GPU 0 | `gpu0_http_Q4_K_M_np1_kvf16_ub512` | 1 | 6/6 | 122.7 | 122.7 | 129.3 | 469 | 547 | 36 | 0 | `g0:3448, g1:17803` |
| GPU 0 | `gpu0_http_Q4_K_M_np4_kvf16_ub512` | 4 | 4/4 | 224.7 | 224.7 | 104.9 | 965 | 981 | 421 | 0 | `g0:3616, g1:17803` |
| GPU 0 | `gpu0_http_Q4_K_M_np8_kvf16_ub512` | 8 | 8/8 | 221.9 | 221.9 | 52.7 | 2102 | 2181 | 974 | 0 | `g0:3838, g1:17803` |
| GPU 0 | `gpu0_http_Q4_K_M_np16_kvf16_ub512` | 16 | 16/16 | 235.2 | 235.2 | 34.5 | 4006 | 4103 | 2158 | 0 | `g0:4282, g1:17803` |
| GPU 0 | `gpu0_http_Q4_K_M_np32_kvf16_ub512` | 32 | 32/32 | 329.4 | 329.4 | 18.2 | 8060 | 11710 | 3226 | 0 | `g0:5182, g1:17803` |
| GPU 0 | `gpu0_http_Q4_K_M_np64_kvf16_ub512` | 64 | 64/64 | 334.3 | 334.3 | 8.5 | 17602 | 22952 | 7101 | 0 | `g0:7004, g1:17803` |
| GPU 0 | `gpu0_http_QAD-Q4_0_np1_kvf16_ub512` | 1 | 6/6 | 114.3 | 114.3 | 122.0 | 427 | 534 | 37 | 0 | `g0:3398, g1:17803` |
| GPU 0 | `gpu0_http_QAD-Q4_0_np16_kvf16_ub512` | 16 | 16/16 | 248.5 | 248.5 | 37.5 | 3497 | 3668 | 1987 | 0 | `g0:4236, g1:17803` |
| GPU 0 | `gpu0_http_QAD-Q4_0_np32_kvf16_ub512` | 32 | 32/32 | 321.2 | 321.2 | 18.7 | 8126 | 10794 | 3501 | 0 | `g0:5134, g1:17803` |
| GPU 1 | `gpu1_http_Q4_K_M_np1_kvq8_0_ub512` | 1 | 6/6 | 108.2 | 108.2 | 120.3 | 527 | 583 | 67 | 0 | `g0:5178, g1:16907` |
| GPU 1 | `gpu1_http_Q4_K_M_np4_kvq8_0_ub512` | 4 | 4/4 | 98.5 | 98.5 | 54.1 | 2415 | 2468 | 1333 | 0 | `g0:5178, g1:17007` |
| GPU 1 | `gpu1_http_Q4_K_M_np8_kvq8_0_ub512` | 8 | 8/8 | 33.1 | 33.1 | 34.7 | 14098 | 14216 | 12375 | 0 | `g0:5178, g1:17157` |
| GPU 1 | `gpu1_http_Q4_K_M_np16_kvq8_0_ub512` | 16 | 16/16 | 119.2 | 119.2 | 18.4 | 8086 | 8274 | 4702 | 0 | `g0:5178, g1:17473` |
| GPU 1 | `gpu1_http_Q4_K_M_np32_kvq8_0_ub512` | 32 | 32/32 | 153.2 | 153.2 | 9.0 | 18606 | 23909 | 8212 | 0 | `g0:5178, g1:18109` |
| GPU 1 | `gpu1_http_Q4_K_M_np64_kvq8_0_ub512` | 64 | 64/64 | 133.8 | 133.8 | 3.5 | 46473 | 55838 | 18587 | 0 | `g0:5178, g1:19843` |
| GPU 1 | `gpu1_http_QAD-Q4_0_np1_kvq8_0_ub512` | 1 | 6/6 | 86.0 | 86.0 | 97.3 | 643 | 727 | 82 | 0 | `g0:5186, g1:16859` |
| GPU 1 | `gpu1_http_QAD-Q4_0_np16_kvq8_0_ub512` | 16 | 16/16 | 120.9 | 120.9 | 18.1 | 7264 | 7598 | 4071 | 0 | `g0:5186, g1:17425` |
| GPU 1 | `gpu1_http_QAD-Q4_0_np32_kvq8_0_ub512` | 32 | 32/32 | 165.5 | 165.5 | 11.3 | 17281 | 21113 | 8356 | 0 | `g0:5188, g1:18061` |
| GPU 0 | `deployed_student_a_8090_c1` | 1 | 6/6 | 119.3 | 119.3 | 122.8 | 473 | 560 | 29 | 0 | `g0:5186, g1:17997` |
| GPU 0 | `deployed_student_a_8090_c32` | 32 | 32/32 | 419.2 | 419.2 | 24.4 | 6124 | 8671 | 2807 | 0 | `g0:5188, g1:17997` |
| GPU 1 | `deployed_student_b_8091_c1` | 1 | 6/6 | 94.0 | 94.0 | 107.7 | 617 | 668 | 87 | 0 | `g0:5186, g1:18049` |
| GPU 1 | `deployed_student_b_8091_c16` | 16 | 16/16 | 126.0 | 126.0 | 24.5 | 7638 | 7768 | 4982 | 0 | `g0:5186, g1:18049` |

## 3b. Same-GPU Multi-Instance vs Single High-`-np` Comparison
- `gpu0_2x_np8_Q4_K_M` (GPU 0): wall=3.208s, combined agg_vis=**279.58 tok/s** (agg_tot=279.58 tok/s), peak_vram={'0': 5625, '1': 17803}

## 4. Speculative Decoding (`none` vs `ngram-mod` vs `draft-dspark`)
| GPU | Config | c | Agg Vis (tok/s) | Stream Med (tok/s) | Lat p50 (ms) | TTFT p50 (ms) | Draft Acc | Greedy Eq (5 prompts) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| GPU 0 | `gpu0_spec_none_Q4_K_M_np1` | 1 | 111.3 | 117.4 | 529 | 36 | 0/0 | - |
| GPU 0 | `gpu0_spec_none_Q4_K_M_np16` | 16 | 234.2 | 33.7 | 4021 | 2305 | 0/0 | - |
| GPU 0 | `gpu0_spec_ngram_mod_Q4_K_M_np1` | 1 | 116.3 | 118.4 | 511 | 37 | 0/0 | 100.0% |
| GPU 0 | `gpu0_spec_ngram_mod_Q4_K_M_np16` | 16 | 256.0 | 34.5 | 3708 | 1920 | 0/0 | - |
| GPU 0 | `gpu0_spec_dspark_Q4_K_M_np1` | 1 | 118.1 | 132.6 | 492 | 45 | 180/832 (21.6%) | 100.0% |
| GPU 0 | `gpu0_spec_dspark_Q4_K_M_np16` | 16 | 160.2 | 19.6 | 5950 | 2600 | 621/2832 (21.9%) | - |
| GPU 0 | `gpu0_spec_none_F16_np1` | 1 | 63.7 | 67.5 | 896 | 49 | 0/0 | - |
| GPU 0 | `gpu0_spec_none_F16_np16` | 16 | 177.9 | 24.4 | 4999 | 2468 | 0/0 | - |
| GPU 0 | `gpu0_spec_dspark_F16_np1` | 1 | 95.4 | 108.6 | 535 | 51 | 182/704 (25.9%) | 100.0% |
| GPU 0 | `gpu0_spec_dspark_F16_np16` | 16 | 143.7 | 17.8 | 6278 | 2697 | 621/2616 (23.7%) | - |
| GPU 1 | `gpu1_spec_none_Q4_K_M_np1` | 1 | 107.6 | 119.2 | 530 | 69 | 0/0 | - |
| GPU 1 | `gpu1_spec_none_Q4_K_M_np16` | 16 | 167.4 | 21.5 | 5666 | 2705 | 0/0 | - |
| GPU 1 | `gpu1_spec_ngram_mod_Q4_K_M_np1` | 1 | 105.8 | 117.0 | 563 | 80 | 0/0 | 100.0% |
| GPU 1 | `gpu1_spec_ngram_mod_Q4_K_M_np16` | 16 | 132.3 | 23.4 | 7205 | 4457 | 0/0 | - |
| GPU 1 | `gpu1_spec_dspark_Q4_K_M_np1` | 1 | 127.4 | 149.0 | 455 | 81 | 177/832 (21.3%) | 80.0% |
| GPU 1 | `gpu1_spec_dspark_Q4_K_M_np16` | 16 | 77.7 | 8.7 | 12462 | 4720 | 617/2864 (21.5%) | - |
| GPU 1 | `gpu1_spec_none_F16_np1` | 1 | 82.8 | 87.2 | 679 | 47 | 0/0 | - |
| GPU 1 | `gpu1_spec_none_F16_np16` | 16 | 101.2 | 13.7 | 8860 | 4381 | 0/0 | - |
| GPU 1 | `gpu1_spec_dspark_F16_np1` | 1 | 87.5 | 108.5 | 553 | 79 | 180/720 (25.0%) | 100.0% |
| GPU 1 | `gpu1_spec_dspark_F16_np16` | 16 | 73.7 | 10.7 | 11138 | 5154 | 600/2544 (23.6%) | - |

## 5. Batched Determinism Check (`-np 1` vs `-np 16`, temp=0, seed=42)
- GPU 0: **14/20 (70.0%) byte-identical** replies.

## 6. Comparator Models (`llama-bench`, `Q4_K_M`, `-fa 1`, no sweep)
| GPU | Comparator | pp512 (tok/s) | tg128 (tok/s) |
| --- | --- | ---: | ---: |
| GPU 0 | `comparator_gpu0_LFM2.5-8B-A1B_Q4_K_M` | 6559.5 | 151.3 |
| GPU 1 | `comparator_gpu1_LFM2.5-8B-A1B_Q4_K_M` | 2856.0 | 128.7 |
| GPU 1 | `comparator_gpu1_LFM2.5-24B-A2B_Q4_K_M` | skipped | skipped (`14,446 MiB` free < `15,000 MiB` needed while Ollama + `student-b` active; unit `p90-llm-24b.service` installed for manual start) |

## 7. Before vs After (Ollama Baseline vs Tuned `llama-server`)
- **Before (Ollama LFM3-1.7B, c=1, 3-run median):** decode `72.74` tok/s, prompt eval `823.28` tok/s (Theon active: `True`).
- **After best c=1 (`gpu0_http_Q4_K_M_np1_kvf16_ub512`):** stream median `129.3` tok/s (agg `122.72` tok/s).
- **After peak aggregate (`deployed_student_a_8090_c32`):** `419.24` visible tok/s at c=32 (p50 lat `6123.7` ms, p95 `8671.4` ms).

