# Fast-Loop `p90 climb` on 10 Model-Needed Standards Families — 2026-11-28 (parish1)

All numbers below come verbatim from the committed JSON/JSONL artifacts under [`results/climb-families-2026-11-28/`](../results/climb-families-2026-11-28/), generated on clean git commit `ded2267` (`git_dirty: false`) over the **public split only** (`instances/<family>.jsonl`, 125 public cases x 3 seeds = 375 trials per full iteration).

- **No certification is claimed here.** Dev-clean or dev progress is NOT P90 Certification; certification requires blind sealed-split evaluation run at each family's recorded `certify_at_np` slot configuration.
- **Sealed split never read:** `~/.p90-sealed/**`, any `"sealed"` path component, and any instance with `split == "sealed"` are blocked in-process and in subprocesses by `SealedSplitGuard`.
- **Offline teacher boundary (`teacher_role: offline_editor`):** Every runtime inference component is `<= 3B` (`LFM3-1.7B-Q4_K_M`, GGUF SHA-256 `3793e1e6e2266919d6e015287221b41100175a98eddaba92e111aed3b05c93c4`, `llama.cpp b12823-3ab385146`). The 8B teacher (`LFM2.5-8B-A1B-Q4_K_M`, `http://127.0.0.1:8092`, GGUF SHA-256 `4923ec14f06b968b74d663e5949867d2d9c3bf13a20b8be1a9f9af39989b2bb0`, 4 slots x 4096 ctx) runs **strictly offline** to distill the starting `SKILL.md` (`<= 120` lines) and propose candidate edits (`K=2` parallel candidates, `max_tokens=1200`).

## Teacher Think-Leak Check (`:8092`)

Independent 20-request check (15 varied prompts + 5 climb/distill-style prompts) recorded in [`results/climb-families-2026-11-28/teacher-leak-check.json`](../results/climb-families-2026-11-28/teacher-leak-check.json):

- **Endpoint / model:** `http://127.0.0.1:8092/v1` — `LFM2.5-8B-A1B-Q4_K_M` (`4923ec14...2bb0`)
- **Result:** `n = 20`, **`leaks = 0`** (`0` non-empty `reasoning_content`, `0` `<think>`/`</think>` tags in `content`).

## Official Fast-Loop Results (10 Model-Needed Families)

All 10 families failed their live `solve_code.py` public-split probe (`19/125` to `117/125` failures; none was `0/125`, so none deferred to the shared script skill). Fast-loop settings: `--seeds 3 --max-iters 6 --plateau 3 --budget-minutes 12 --candidates 2 --early-stop --prefix-warmup --think off`.

In the failure-curve column, entries marked `*` (e.g. `42*(114/375)`) are **early-stopped candidate evaluations** whose failure count reflects trials completed prior to early rejection (regression or inability to beat baseline), not full 375-trial scores.

| Family | `code_only_failures`/125 | Bare failures/375 | Starting distilled failures/375 | Per-iteration failure curve | Accepted / Rejected | Final dev failures/375 | Tasks/min (mean) | Timing `T / S / C / O` (s) | Stop reason | Endpoint + `-np` |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| `openapi-path-item` | `117/125` | `375/375` | `366/375` | `[366, 366*(375/375)]` | `0 / 1` | `366/375` | `60.1` | `7.0 / 721.1 / 20.6 / 0.0` | `budget` | `http://127.0.0.1:8090` (`-np 32`) |
| `spdx-expression-normalize` | `111/125` | `373/375` | `349/375` | `[349, 348*(729/375)]` | `0 / 2` | `349/375` | `78.6` | `10.7 / 819.3 / 6.4 / 0.0` | `budget` | `http://127.0.0.1:8090` (`-np 32`) |
| `email-addr-extract` | `98/125` | `375/375` | `91/375` | `[91, 42*(114/375), 33*(281/375), 30*(261/375)]` | `0 / 5` | `91/375` | `92.8` | `28.4 / 616.8 / 3.7 / 0.0` | `plateau` | `http://127.0.0.1:8090` (`-np 32`) |
| `bibtex-from-crossref` | `79/125` | `330/375` | `166/375` | `[166, 153*(389/375), 155*(178/375), 152*(180/375)]` | `0 / 4` | `166/375` | `168.6` | `13.3 / 380.3 / 5.1 / 0.0` | `plateau` | `http://127.0.0.1:8090` (`-np 32`) |
| `cron-posix-schedule` | `58/125` | `375/375` | `353/375` | `[353, 347*(750/375)]` | `0 / 2` | `353/375` | `87.7` | `4.0 / 778.9 / 4.2 / 0.0` | `budget` | `http://127.0.0.1:8090` (`-np 32`) |
| `e164-phone-normalize` | `33/125` | `375/375` | `338/375` | `[338]` | `0 / 6` | `338/375` | `159.3` | `0.0 / 137.3 / 3.9 / 0.0` | `plateau` | `http://127.0.0.1:8091` (`-np 16`) |
| `iso8601-date-normalize` | `32/125` | `280/375` | `305/375` | `[305, 66*(634/375)]` | `0 / 2` | `305/375` | `74.2` | `6.2 / 886.6 / 7.3 / 0.0` | `budget` | `http://127.0.0.1:8091` (`-np 16`) |
| `iso8601-duration` | `30/125` | `375/375` | `369/375` | `[369, 357*(375/375)]` | `0 / 6` | `369/375` | `139.7` | `4.9 / 312.0 / 6.3 / 0.0` | `plateau` | `http://127.0.0.1:8091` (`-np 16`) |
| `country-code-normalize` | `28/125` | `375/375` | `197/375` | `[197, 155*(432/375), 172*(428/375)]` | `0 / 4` | `197/375` | `78.5` | `14.3 / 980.1 / 18.7 / 0.0` | `budget` | `http://127.0.0.1:8091` (`-np 16`) |
| `currency-minor-units` | `19/125` | `375/375` | `166/375` | `[166, 150*(367/375), 145*(368/375), 148*(168/375)]` | `0 / 5` | `166/375` | `133.4` | `17.8 / 628.0 / 8.0 / 0.1` | `plateau` | `http://127.0.0.1:8091` (`-np 16`) |

*Note on `trials_completed/375` for `K=2` iterations:* In `summary.json`, `trials_completed` sums completed trials across both parallel candidates evaluated in that iteration (up to `750` when `K=2` candidates run), while per-candidate counts are recorded individually in each family's `diffs.jsonl`. Across all 10 families, fast-loop ran `36` prefix-cache warmups and `26` early stops, skipping `3,721` trials.

### Did the 8B Teacher Make Progress?

- **Iterative climb edits (strict 0-regression accept rule): `0 / 10` families accepted an edit** (`0` accepted, `37` rejected across all 10 families; final accepted dev failures remained equal to the starting distilled iteration-0 score on every family).
- **One-shot offline 8B distillation (`p90 distill`, bare -> starting distilled iter 0): `9 / 10` families improved over bare `LFM3-1.7B`**, with large drops on `email-addr-extract` (`375 -> 91`), `currency-minor-units` (`375 -> 166`), `country-code-normalize` (`375 -> 197`), and `bibtex-from-crossref` (`330 -> 166`).
- **Why iterative edits were rejected (`diffs.jsonl`):**
  1. **Zero-regression gate vs. `temperature=0.1` / batched `-np` jitter (26 of 37 rejections):** Every evaluated candidate across all 10 families tripped `early_stopped:regression` on 1–9 previously passing `(case_id, seed)` trials — even when net failures fell sharply (e.g., `iso8601-date-normalize` iter 1 candidate 0 reached `66` failures across `313` completed trials vs `305/375` baseline, rejected on `1` regression; `bibtex-from-crossref` tripped `2–3` regressions even on unchanged `SKILL.md` SHA `761247fda4` due to sampling/batch variance at `temperature=0.1`).
  2. **Teacher JSON schema misses (11 of 37 rejections):** On `e164-phone-normalize` (`6/6`) and `iso8601-duration` (`5/6`), `LFM2.5-8B-A1B-Q4_K_M` emitted JSON missing `path`/`content` (`teacher_missing_fields`), which was cleanly logged as rejected through `plateau` with zero hand-edits.
- **Timing dominance:** Across all 10 runs, student inference (`S`) accounted for **96–99%** of wall time (`137.3s–980.1s`), offline teacher calls (`T`) took `0.0s–28.4s`, deterministic checkers (`C`) took `3.7s–20.6s`, and harness overhead (`O`) was `0.0s–0.1s`.

## Pre-Fast-Loop Baseline (Old Loop, Harvested — Not Official Climb)

Six families completed on the pre-fast-loop harness (`28c6797`, `K=1`, no prefix warmup, no fail-fast early stop) before the 10:05 AM fast-loop steer; their summaries are preserved under [`results/climb-families-2026-11-28/pre-fast-loop/`](../results/climb-families-2026-11-28/pre-fast-loop/):

| Family | `code_only_failures`/125 | Bare failures/375 | Starting distilled/375 | Failure curve (old loop) | Acc / Rej | Final dev failures/375 | Tasks/min (mean) | Wall (s) | Stop reason | Endpoint + `-np` |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- | --- |
| `openapi-path-item` | `117/125` | `375/375` | `362/375` | `[362, 367, 371]` | `0 / 2` | `362/375` | `71.7` | `944.2` | `budget` | `http://127.0.0.1:8090` (`-np 32`) |
| `spdx-expression-normalize` | `111/125` | `373/375` | `355/375` | `[355, 353, 348]` | `0 / 2` | `355/375` | `73.1` | `926.3` | `budget` | `http://127.0.0.1:8090` (`-np 32`) |
| `email-addr-extract` | `98/125` | `375/375` | `87/375` | `[87, 84, 91]` | `0 / 2` | `87/375` | `82.9` | `826.8` | `budget` | `http://127.0.0.1:8090` (`-np 32`) |
| `e164-phone-normalize` | `33/125` | `375/375` | `338/375` | `[338, 326, 324, 325]` | `0 / 3` | `338/375` | `120.0` | `778.1` | `plateau` | `http://127.0.0.1:8091` (`-np 16`) |
| `iso8601-date-normalize` | `32/125` | `280/375` | `319/375` | `[319, 61, 326]` | `0 / 2` | `319/375` | `83.4` | `862.9` | `budget` | `http://127.0.0.1:8091` (`-np 16`) |
| `iso8601-duration` | `30/125` | `375/375` | `371/375` | `[371, 359, 358]` | `0 / 3` | `371/375` | `147.2` | `465.1` | `plateau` | `http://127.0.0.1:8091` (`-np 16`) |
