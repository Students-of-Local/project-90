# Pairing LFM3-1.7B with Liquid d1-2B Omni for multimodal filter and triage

Date: 2026-12-13. Skill: `skills/omni-filter-triage`. Probe: `scripts/d1_omni_probe.py`.

## What this pairing is

The `omni-filter-triage` skill makes one small student (LFM3-1.7B) emit one triage card for one item: modality
route, priority, action, three boolean flags, and a literal match reason. Six of its seven fields are an enum or a
boolean, which is exactly the shape Liquid's `d1-2B` decision head answers in one forward pass.

In `--mode hybrid`, the decision head answers the six enum and boolean questions over the raw item record, its
answers are written over the student's values, and the student still writes the full card and the literal
`match_reason`. The checker then validates the merged card. The two models never run at the same time in this
shape: the decision head answers first, then the student runs. At 1.92B and 1.7B they each sit under the 3B
toaster ceiling, and the two quantized files take about 2.2 GB on disk.

The shipped manifest deliberately does **not** set `decision_model`, so a normal `distilled` dev eval runs on
LFM3-1.7B alone with no server. `--mode hybrid` is the measured experiment that pairs them.

## Local assets

Checked on this machine with `python3 scripts/d1_omni_probe.py`:

| Item | Value |
|---|---|
| Weights | `~/models/liquid/d1-2B-Q4_K_M.gguf` (1.02 GB) |
| Projector | `~/models/liquid/mmproj-d1-2B-Q8_0.gguf` (0.19 GB) |
| Parameters | 1.92B (`DECISION_MODELS["d1-2B"]` in `src/p90/decision.py`) |
| Decision endpoint | `POST /v1/systemone` served by llama.cpp |
| Server build | llama-server 1.1.1, build 12977, commit 1579b0254 |

The weights and projector are both required: without `--mmproj` the server has no image path and the Omni
record route is incomplete.

## Start the decision head

```sh
llama-server -m ~/models/liquid/d1-2B-Q4_K_M.gguf \
  --mmproj ~/models/liquid/mmproj-d1-2B-Q8_0.gguf \
  -b 8192 -ub 8192 --cache-ram 0 \
  --host 127.0.0.1 --port 8092
```

Then point Project 90 at it:

```sh
export P90_DECISION_BASE_URL=http://127.0.0.1:8092
```

`-b 8192 -ub 8192` matches the batch size used for the reference d1 measurements. `--cache-ram 0` disables the
prompt-RAM cache, which is the documented setting for decision models.

Verify the server answers one trivial question:

```sh
PYTHONPATH=src python3 scripts/d1_omni_probe.py --require-server
```

The probe prints each model file, the parameter count against the 3B cap, the decision server state, the Ollama
student state, the llama-server state, and the exact startup and eval commands. `--json` prints the same report
as JSON. `--offline` skips every network check; `--require-server` makes a dead decision server exit non-zero.

## Run the hybrid dev eval

```sh
cd /Users/baney/Projects/project-90
PYTHONPATH=src python3 -m p90 eval omni-filter-triage \
  --mode hybrid --split dev --seeds 1 \
  --decision-url http://127.0.0.1:8092
```

On a busy host, serialize evals so a shared Ollama with `-np 1` does not time out:

```sh
python3 /Users/baney/Projects/_work/p90-wave-2026-12-13/eval_locked.py \
  omni-filter-triage --mode hybrid --split dev --seeds 1 \
  --decision-url http://127.0.0.1:8092
```

If the student runs on a non-default Ollama port, pass it through. On this machine the Homebrew Ollama
0.32.5 server cannot load the `lfm3` architecture, so the student runs on the newer app binary instead:

```sh
OLLAMA_HOST=127.0.0.1:11871 /usr/local/bin/ollama serve
python3 /Users/baney/Projects/_work/p90-wave-2026-12-13/eval_locked.py \
  omni-filter-triage --mode distilled --split dev --seeds 1 --base-url http://127.0.0.1:11871
```

Hybrid mode is refused on the held-out split by the CLI, by design. Use it only on dev rows.

## What each arm runs

| Mode | Student | Decision head | Manifest key |
|---|---|---|---|
| `bare` | LFM3-1.7B, bare prompt | no | none |
| `distilled` | LFM3-1.7B + skill | only if `decision_model` is set (it is not) | none |
| `hybrid` | LFM3-1.7B + skill | d1-2B answers the 6 enum/boolean fields | none |

The decision head answers, per field, a `choice` question for the three enums and a `noul` question for the three
booleans. Questions are built from the field description plus the SKILL.md lines that name the field, and example
lines are skipped so a JSON sample cannot bias the answer.

## Why this skill is a good fit

- Every enum and boolean is derivable from the raw record lines, so the decision head has a real signal, not a
  guess. The literal `match_reason` stays with the student because it is free text.
- The checker re-derives every field from the input, so a wrong decision answer is caught and named in a FIX line
  before the student retries.
- The skill's rule order is explicit in SKILL.md, so the decision head receives crisp criteria for each choice.

## Limits

- The probe checks process reachability, not decision accuracy. Accuracy is what the hybrid dev eval measures.
- `d1-2B` answers enums and booleans only; it never writes the literal `match_reason` and never renders output.
- Nothing in this document changes certification. The shipped skill is certified on LM Studio / Ollama distilled
  runs; the hybrid arm is an experiment tracked by the factory when a decision server is configured.
- No held-out data was read while building or documenting this pairing.
