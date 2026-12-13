# Certifying on a Colab GPU

`scripts/p90_colab_certify.py` runs the blind P90 gate on a rented Google Colab GPU, packs only the
evidence it just produced, and installs that evidence back into this checkout after verifying every
hash. It is standard library only and it never reads dev cases.

The gate itself is unchanged: held-out split, both modes, at least three seeds, one stream of
provenance per skill. The runner's job is to run that same gate on a T4 or L4, at GPU speed, and to
prove the evidence came from the skill files you froze.

## Prerequisites

| Requirement | Detail |
|---|---|
| `colab` CLI signed in | `colab login` once; `colab usage` then shows your compute balance |
| Tier with a GPU | T4 or L4 on Colab Pro is enough; the student is 1.7B at Q4_K_M (about 1.1 GB) |
| Ollama path | Nothing to install by hand; the runner installs `ollama` on the VM |
| llama.cpp path | Also automatic: the runner picks the newest Linux CUDA build for your driver |
| Local repo | A clean checkout of the branch you want to certify, pushed to `origin` |

The VM receives one file, the script. Nothing else is uploaded, so the repo comes from `git clone`
and the frozen plan comes from the environment (`P90_COLAB_PLAN_B64`) or is rebuilt on the VM.

## Step 1: freeze the plan here

```sh
cd /Users/baney/Projects/project-90
PYTHONPATH=src python3 scripts/p90_colab_certify.py --prepare colab-plan.json \
  --repo-ref wave/engines-2026-12-13 --all-ready
```

`--prepare` writes the plan and prints the exact `colab run` command, with the plan base64 encoded in
`--env`. Every selected skill gets its `manifest_sha256`, `skill_md_sha256`, `renderer_sha256`,
`checker_sha256`, `split_sha256` and `skill_bundle_sha256`, the same six values `p90 certify`
recomputes before it writes a certificate.

Use `--dry-run` instead of `--prepare` to print the plan and every command without writing anything:

```sh
PYTHONPATH=src python3 scripts/p90_colab_certify.py --dry-run --all-ready
```

## Step 2: run it once on the VM

```sh
colab run --gpu T4 --keep --timeout 0 --session=p90-cert \
  --env=P90_COLAB_PLAN_B64=<printed-by---prepare> \
  scripts/p90_colab_certify.py --seeds 3 --parallel 4
```

`--prepare` prints this line ready to paste, with the plan already encoded. The value is urlsafe
base64 of `colab-plan.json`; quote it if your shell splits on `=`.

Two flags are not optional:

- `--keep` keeps the VM alive after the script exits. The archive lives on that VM and
  `colab download` needs the session. The runner prints `colab stop --session=...` for when you are
  done, and a session left running burns compute units.
- `--timeout 0` disables the CLI's "no output for 30 s" watchdog. A held-out run is quiet by design
  while trials execute, and the default watchdog would kill the run.

Without a plan the same command works with `--all-ready` (or `--skills a b c`) after the clone. The
hash gate then moves to the import step: the archive records the hashes of the checkout it actually
ran, and `--import --plan colab-plan.json` refuses anything that does not match what you froze.

### What the VM does

1. **Bootstrap.** `git clone --depth 1 --branch <ref>` (or a depth-1 fetch of a bare commit), then
   `git rev-parse HEAD`. If a plan is present, every selected skill's six hashes are recomputed and
   compared. One mismatch and the run stops with exit 2 before a single trial runs.
2. **Serve.** Installs Ollama, starts `ollama serve` with `OLLAMA_NUM_PARALLEL=4`,
   `OLLAMA_MAX_LOADED_MODELS=2`, `OLLAMA_KEEP_ALIVE=2h`, pulls
   `hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M`, warms it, and runs `p90 check-model` so an off-spec model
   or a missing GPU fails here instead of at trial 30 of 30.
3. **Certify.** For each skill, in order:

   ```sh
   python3 -m p90 eval <skill> --mode both --split heldout --seeds 3 \
     --model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M --backend ollama \
     --base-url http://127.0.0.1:11434 --workers 1 --save
   python3 -m p90 certify <skill> --write-cert
   ```

   `certify` runs only when that eval exited 0, so a certificate can never rest on evidence from an
   earlier run. A skill whose eval fails still has its failing evidence packed, for diagnosis.
4. **Pack.** Snapshot `results/<skill>/*.json` before each skill, compare after, and copy only what
   this run wrote into a deterministic `tar.gz`: fixed mtime, uid, gid, mode, and sorted members, so
   the same content always hashes the same. Alongside it the VM writes `<archive>.sha256`.

### Throughput

| Knob | Default | Effect |
|---|---|---|
| `--parallel` | 4 | Ollama slots (`OLLAMA_NUM_PARALLEL`) or `llama-server -np`. Several requests in flight on the GPU |
| `--skill-concurrency` | 1 | Independent skills at once, each still `--workers 1`. `3` with `--parallel 4` is the practical ceiling on a T4 |

Held-out runs are always sequential inside one skill. `p90` itself refuses `--workers > 1` on the
held-out split, and the runner never asks for it. Parallelism across skills keeps one request stream
per skill, which is what the provenance records.

### The decision model

Skills whose manifest names `decision_model` (currently `d1-2B`) need a server that speaks Liquid's
`POST /v1/systemone`. Stock llama.cpp does not, so:

- `--all-ready` defers those skills and says so, rather than dropping them silently.
- `--skills intent-router` refuses with the fix: pass `--decision-cmd '<command that starts the
  d1-2B server>'`, or `--decision-model none` to skip it. A plan frozen with `--decision-cmd`
  carries that command into the printed `colab run` line, so the VM starts the same server.
- `hybrid` mode is banned on the held-out split by `p90` and this runner never uses it. For a skill
  that ships `decision_model`, the distilled gate learns the server address from
  `P90_DECISION_BASE_URL` and asks it before the student runs, exactly as `p90` expects.

## Step 3: pull the evidence back

The script prints an `IMPORT-BLOCK` with the exact commands. In short:

```sh
colab download --session=p90-cert /content/p90-colab-out/p90-evidence-<stamp>.tar.gz ./colab-evidence/
colab download --session=p90-cert /content/p90-colab-out/p90-evidence-<stamp>.tar.gz.sha256 ./colab-evidence/
colab stop --session=p90-cert
```

The console also prints `ARCHIVE-SHA <sha256>` for the archive and each skill's status, so you can
compare the downloaded bytes against what the VM reported before you trust them.

## Step 4: install and verify locally

```sh
cd /Users/baney/Projects/project-90
PYTHONPATH=src python3 scripts/p90_colab_certify.py --import colab-evidence/p90-evidence-<stamp>.tar.gz \
  --sha256-file colab-evidence/p90-evidence-<stamp>.tar.gz.sha256 \
  --plan colab-plan.json --post-verify
```

`--import` performs, in order:

1. Sidecar check: the archive SHA-256 must match the `.sha256` file.
2. Member check: only `results/<skill>/{heldout_bare,heldout_bare_schema,heldout_distilled,p90-cert}.json`
   and the single `colab-manifest.json` are allowed. Absolute paths, `..`, symlinks, duplicate names
   and any other member name are refused before a byte is written.
3. Per-file check: every member's size and SHA-256 must match the manifest.
4. Skill check: every skill's six hashes in the archive must match the skill files in this checkout.
   This runs with or without `--plan`, because the archive records the hashes of the checkout it
   actually ran on. Passing `--plan` adds one more comparison, plan against archive, so a plan that
   names a different branch is caught too. A planned skill that produced no new evidence is a
   warning, not a failure: partial runs stay importable.
5. Install: new files are written, identical files are reported as `IDENTICAL`, and a differing file
   is a `CONFLICT` unless you pass `--force`.

`--post-verify` then runs the two local checks that matter:

```sh
python3 -m p90 verify
python3 -m unittest tests.test_evidence_replay
```

`p90 verify` re-runs the security scan, validates manifests and the toaster budget, and recomputes
every certificate from its evidence. `tests.test_evidence_replay` replays every committed trial
through the real checker, so a fabricated pass flag or a weakened checker cannot survive.

After a clean import, `p90 scoreboard --write` and `p90 build-site` regenerate the published views.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Every selected skill certified, and fresh evidence for each is in the archive |
| 1 | Ran, but at least one skill was not certified, produced no new files, or was refused by the O*NET attempt budget |
| 2 | Refused before running: hash drift, bad plan, wrong checkout |
| 3 | No usable model server (`ollama` or `llama-server` did not come up, or `check-model` failed) |
| 4 | Nothing new to pack, so no archive was written |
| 1 on import | Hash, sidecar, manifest or conflict failure; nothing else was written |

## Blindness and provenance

- The runner counts held-out lines for the plan (10 or more cases, so 30 or more trials at 3 seeds)
  and never parses, prints, or uses held-out content. It never opens `evals/dev.jsonl`.
- The eval writes the bare baseline and the distilled arm from the same split and the same sampling
  settings, which `p90 certify` cross-checks.
- The archive contains results and one manifest. Run logs, server logs and the clone stay on the VM.
- The archive is not cryptographically signed. The sidecar proves the bytes you downloaded are the
  bytes the VM wrote; the plan check proves the skill files are the ones you froze. If you need a
  stronger chain, add the printed `ARCHIVE-SHA` to the commit message that lands the evidence.

## Known limits

- **O*NET attempt logs.** For skills that list `onet_task_ids`, `p90 eval` appends to
  `research/frame/attempts/<skill>.jsonl` on the VM. That log is not packed. The import block prints a
  `colab download` line for it; pull it before stopping the session if you want the budget recorded
  in git (`RUBRIC.md` item 10).
- **Not yet run live.** This runner was built and tested without a signed-in `colab` session. Every
  mode except the actual VM call is covered by unit tests; the first live run is Donovan's.
- **Costs.** A T4 session bills while it exists, including `--keep` time after the script exits.
- **Same-model determinism.** If the VM reproduces byte-identical evidence for a skill, nothing is
  packed for it and the status reads `certified-unchanged` with exit 1. The local repo already holds
  that evidence, so there is nothing to import.
- **`--allow-hash-drift`** exists for experiments. Never use it for a certification you intend to
  merge: the evidence would certify skill files that differ from the ones in the repo.

## Local test command

```sh
cd /Users/baney/Projects/project-90
PYTHONPATH=src python3 -m unittest tests.test_p90_colab_certify
```

The suite drives the real parser, plan, pack and import code. Only two seams are replaced: processes
(`Shell`) and sockets (`Transport`). It needs no network, no Colab account and no GPU.
