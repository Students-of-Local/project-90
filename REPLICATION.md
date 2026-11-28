# External Replication Protocol (Project 90)

This document specifies how an independent third party can replicate any Project 90 certification result from its self-contained package under `replication/<cert-id>/package.json`.

## What Is Deterministic vs. What Can Vary (P vs NP Precision)

- **Verification is exact and deterministic:** Running a skill's checker (`scripts/check.py`) on a given `(case, output)` pair is pure deterministic code. Given the same checker SHA-256 and output text, checker verdicts are 100% repeatable across machines and operating systems.
- **Generation is conditionally reproducible:** Generating an identical token sequence from a local LLM requires:
  1. Identical quantized weight file (verified via `gguf_sha256`),
  2. Identical inference engine build (`llama_cpp_build` / `server_build`),
  3. Identical sampling parameters (`temperature`, `top_p`, `top_k`, `seed`, `think: false`, `max_tokens`),
  4. Identical batch composition and GPU kernels. In `llama.cpp`, continuous batching (`-np > 1` with concurrent requests) and different CUDA/Metal kernel paths can introduce floating-point rounding differences that alter token generation even with fixed seeds.
- Consequently, every replication report measures **both**:
  - **Identical-output rate** (byte-for-byte SHA-256 match of generated outputs), and
  - **Checker-verdict agreement rate** (whether the deterministic P vs NP checker reaches the same pass/fail verdict).

## One-Command Replay

1. Check out the exact `git_sha` recorded in `replication/<cert-id>/package.json`.
2. Obtain the exact GGUF weight file matching `model.gguf_sha256` (the runner refuses to execute on any SHA-256 mismatch).
3. Start your local server (`llama-server` or Ollama) matching the recorded `runtime` parameters.
4. Run the replay command printed in `package.json`:

```sh
PYTHONPATH=src python3 -m p90 replicate replication/<cert-id>/package.json --replay --endpoint http://127.0.0.1:18090
```

The command verifies `gguf_sha256`, `skill.sha256`, `checker.sha256`, and `instances_manifest_sha256`, replays every `(case_id, seed)` pair, and prints both the byte-identical output rate and checker-verdict agreement rate.

## Sealed Held-Out Reveal Procedure

For evaluations backed by a sealed held-out split (such as `evals/routing/sealed-commitment.json` and future sealed certification splits):

1. **Pre-evaluation commitment:** Before running certification, the sealed JSONL file is stored outside the repository (`chmod 700` directory, `chmod 600` file), and only its SHA-256 digest and instance counts are committed to git.
2. **Pre-registered criterion freeze:** `prereg/criterion-2026-11-28.json` is frozen by a dated commit hash recorded prior to certification runs.
3. **External audit / reveal:** For independent replication, the sealed JSONL file is transferred privately (or published post-embargo) to the auditor, who verifies `sha256sum <sealed.jsonl>` equals the committed `sealed_commitment_sha256` before running `p90 replicate ... --replay`.
