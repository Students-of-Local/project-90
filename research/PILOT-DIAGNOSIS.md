# Why rate-metrics-b passed dev and validation and failed blind

Date: 2026-12-01. Student model: `LFM3-1.7B` Q4_K_M. Factory code: `0b16745` (origin/main). Nobody opened, counted or
classified a held-out case, output or result for this diagnosis. Every case quoted here comes from a dev split, a
validation split, or a probe file written for this diagnosis.

## Verdict

**The scoring path is sound. The factory has no single answer key.**

The checker grades text fields (`formula`, `metric`, `unit`) and convention-dependent numbers (percent or
fraction, tax base) by exact match against each row's `expected`. Each generator's script writes `expected` itself,
so each generator picks its own conventions. Generator A's conventions reach the skill through dev fix rounds.
Generator B never sees them and invents others. A skill fit to A's answer key then fails every B row, even when
the student extracts the right numbers.

For itemized-invoice it is worse: generator B writes rows whose expected answer is not in the input at all (prices,
invoice numbers, discount and tax rates that exist only inside the generator script). No gate refuses such a row.

`research/PILOT-DECISION.md` named generator A's case style as the likely cause and predicted that a validation split
would test it. That diagnosis was wrong in its mechanism. The skills are fit to A's answer conventions, not A's input
layout, and a split the fixer can see cannot catch that: the fixer absorbs the validation writer's conventions too.

**Confidence: high on the mechanism, not provable on the blind cases.** The mechanism is in the code, and fresh
replies from generator B's model, prompt and gates reproduce the blind result: 0 of 30 on each of 3 faithful
rate-metrics-b probes (blind: 0 of 30) and 0 of 30 on each itemized-invoice probe (blind: 0 of 30). Rule 1 of this
diagnosis forbids reading the blind cases, so whether they fail for exactly this reason stays an inference.

## What was run

| Item | Value |
| --- | --- |
| Factory code | `0b16745`. The scoring files (`runner.py`, `script_runner.py`, `backends.py`, `schema.py`, `factory/grade.py`, `factory/sandbox.py`) are unchanged since `b6d19ae`, the factory commit that claimed rate-metrics-b: `git diff --stat b6d19ae 0b16745 -- <those files>` prints nothing. |
| rate-metrics-b | head `19da49c` (dev_eval commit), generator commit `b32e21e` |
| itemized-invoice | head `9841084` (dev_eval commit), generator commit `62cface` |
| Student | `hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M`, llama.cpp b12823 on the factory's local server, temperature 0.1, max_tokens 1024, max_attempts 3, think false, student seeds 1 to 3 |
| Generator B model | `gemini-3.1-flash-lite` on lane gemini-1, batch mode, for both families (from `outcomes.jsonl`, stage `heldout_gen`). Validation writer for rate-metrics-b: `gpt-oss-120b`. |
| Spend | $0.0126 by the ledger ($0.012591375, 14 records, all `family_id` `diag-<family>`) |

Scripts, in `research/pilot-diagnosis/`:

- `diag_step1.py FAMILY REF SPLIT...` exports `skills/<family>` at REF with `git archive`, writes the split's rows
  into the temp copy's held-out slot, and calls `p90.factory.grade.student_eval`, the held-out stage's own function
  (split "heldout", workers 1, sandbox executor). It refuses any path containing "heldout".
- `diag_repeat.py FAMILY REF RUNS` runs both paths on the same export: `author.evaluate_dev` (the dev_eval stage's
  function: dev plus validation, workers 4) and `grade.student_eval` on each split.
- `diag_probe.py FAMILY REF MODEL` replays generator B: the prompt built as `Author.generator` and
  `other_family_script` build it (`generator_b.md`, unchanged since before both pilots' held-out stage), route kind
  `heldout_gen_not_anthropic` with the same avoided families, a fresh random seed, the generated script run in
  `sandbox_run`, then `data_gate` and `overlap_gate`. It routes as family `diag-<family>`, stage
  `diagnosis_probe-<tag>`, so the router's per-stage reply cache cannot return the real held-out reply, and spend
  stays separate. It records no outcome and writes only under `~/.local/state/p90/factory/probe/<family>/`.
  `--prompt-ref` builds the prompt and gates from the generator-stage commit, as generator B saw them.
- `diag_ground.py FAMILY FILE...` counts, per row, the given values in `expected` that the input does not contain.

Commands (from the repo root, after `git fetch origin factory/family-rate-metrics-b factory/family-itemized-invoice`):

```sh
export TMPDIR=~/.cache/p90-tmp
R=origin/factory/family-rate-metrics-b; I=origin/factory/family-itemized-invoice
python3 research/pilot-diagnosis/diag_step1.py rate-metrics-b $R evals/dev.jsonl evals/validation.jsonl --out OUT --modes distilled,bare
python3 research/pilot-diagnosis/diag_repeat.py rate-metrics-b $R 3
python3 research/pilot-diagnosis/diag_step1.py itemized-invoice $I evals/dev.jsonl --out OUT --modes distilled,bare
# generator calls, from the lead's run dir, as one command each (tags g1, g2, g3 for rate-metrics-b; g1 to g5 for itemized-invoice)
pass-cli run --env-file ~/.config/p90/factory.env -- python3 diag_probe.py rate-metrics-b $R gemini-3.1-flash-lite --prompt-ref b32e21e --tag g1
pass-cli run --env-file ~/.config/p90/factory.env -- python3 diag_probe.py itemized-invoice $I gemini-3.1-flash-lite --avoid anthropic --prompt-ref 62cface --tag g1
python3 research/pilot-diagnosis/diag_step1.py rate-metrics-b $R ~/.local/state/p90/factory/probe/rate-metrics-b/probe-g1.jsonl --out OUT --modes distilled,bare
python3 research/pilot-diagnosis/diag_ground.py rate-metrics-b <dev, validation and probe files>
```

`--avoid anthropic` for itemized-invoice matches the factory of its pilot, which had no validation writer to avoid.
`diag_probe.py` needs the factory's provider SDKs: set `P90_SITE_PACKAGES` to the factory venv's site-packages when
running it with a bare `python3`.

## Step 1: the held-out scoring path on non-blind splits

Distilled passes, held-out path (`grade.student_eval`) on a copy whose held-out slot holds the named split:

| Family | Split | dev_eval saved (`runs/<family>/dev_distilled.json`, workers 4) | Held-out path, run 1 | Repeats (runs 2 to 4) | Bare |
| --- | --- | --- | --- | --- | --- |
| rate-metrics-b | dev (30 cases) | 90/90 | 90/90 | 90/90, 90/90, 90/90 | 0/90 |
| rate-metrics-b | validation (10 cases) | 30/30 | 28/30 | 28/30, 30/30, 28/30 | 0/30 |
| itemized-invoice | dev (30 cases) | 90/90 | 90/90 | not repeated | 0/90 |

The dev_eval path (`author.evaluate_dev`, dev plus validation, workers 4) on the same export, three runs: 120/120,
118/120, 118/120.

Every failure in step 1 is one case, `v-c404fbd3f260` (input numerator 37, denominator 37), failing on 2 of its 3
seeds in some runs and none in others, on both paths. The student copies denominator 83 from the SKILL.md example
`"numerator": 73, "denominator": 83`. That is noise in the student under the shared server's load, not a difference
between the paths, and one flaky case cannot explain 30 of 30. The dev_eval gate's single 0-failure run was a lucky
draw on this case.

**No scoring-path gap.** Both stages call the same `evaluate_skill` with the same model, sampling settings, seeds,
sandbox and renderer handling; the only differences are workers (4 against 1) and a temp copy against the worktree,
and neither changes a grade beyond the noise above.

## Step 2: generator B probes

Each probe asks generator B's model for a new script and runs it with a new seed for 10 cases (5 per task). Grades
are distilled passes on the branch-head skill through the step 1 path, 3 seeds per case. Bare scored 0/30 on every
probe file. A second, distilled-only grading of itemized-invoice g3 to g5 also gave 0/30 each.

| Family | Probe | Prompt and gates from | Gate | Distilled |
| --- | --- | --- | --- | --- |
| rate-metrics-b | g1, seed `8ab5495eb7e7ab7e` | generator commit `b32e21e` | passed | 0/30 |
| rate-metrics-b | g2, seed `f4918bf5ee4356a4` | `b32e21e` | passed | 0/30 |
| rate-metrics-b | g3, seed `c0c3f020bf4b59a3` | `b32e21e` | passed | 0/30 |
| itemized-invoice | g1, seed `31ff56f793c51e23` | generator commit `62cface` | failed: unique inputs, row 6 | 0/30 |
| itemized-invoice | g2, seed `3f3de643743e58e2` | `62cface` | failed: expected passes check, row 1 | 0/30 |
| itemized-invoice | g3, seed `6c710142b18c0b23` | `62cface` | failed: unique inputs, row 6 | 0/30 |
| itemized-invoice | g4, seed `523fafdb67b0ed9e` | `62cface` | failed: unique inputs, row 6 | 0/30 |
| itemized-invoice | g5, seed `c793ee8dd73f52e9` | `62cface` | failed: unique inputs, row 6 | 0/30 |

None of the five itemized-invoice replies passed the gates; the real generator B reply passed on its first try.
The gate failures concern duplicated or self-inconsistent rows, not the property below, so the failing rows still show
what this prompt and model write.

A first round of six probes built the prompt from the branch head instead (seeds `f7b847d86c821ff0`,
`7b7af9ca85fecb36`, `9046a3e15f4a5f93`, `b4d5b346165bd128`, `09773f06636a3e79`, `9272a4611705c124`). That was a
mistake in the replay: by then the dev fix rounds had added a renderer, so the manifest's `output_schema` was the
student's reply shape (`kind`, `metric`, ...) rather than the graded answer. Generator B never saw that: the spec
gate refuses a renderer, so at the generator stage `output_schema` is always the graded answer. Those probes scored
0/30, 9/30 and 0/30 (rate-metrics-b) and 0/30 three times (itemized-invoice); they are reported for completeness and
not used as evidence.

## Step 3: the cause, from non-blind cases

### rate-metrics-b: four answer keys for one task

Dev row `d-s0-t159-00` (generator A):

```
input:    Summit Dist. (Line B): 1344 of 1962 units arrived on or before the promised date this month. Compute the on-time delivery rate as a percentage.
expected: {"metric": "on-time delivery rate", "formula": "on_time / total * 100", "numerator": 1344.0, "denominator": 1962.0, "result": 68.5, "unit": "percent"}
```

Validation row `v-fe0bbfe38a66` (generator C):

```
input:    {"metric": "On‑time delivery rate","unit": "turns","numerator": 73,"denominator": 83}
expected: {"metric": "On‑time delivery rate", "formula": "73/83", "numerator": 73, "denominator": 83, "result": 0.88, "unit": "turns"}
```

Probe rows (generator B's model and prompt), first row of g1, g2 and g3:

```
g1 input:    {"description": "Calculate the On-time delivery rate based on provided data.", "data": {"numerator_val": 96, "denominator_val": 386}}
g1 expected: {"metric": "On-time delivery rate", "formula": "(On-time shipments / Total shipments) * 100", "numerator": 96.0, "denominator": 386.0, "result": 24.87, "unit": "percent"}
g2 input:    {"scenario": "Calculate the Order Fulfillment Rate for the current period.", "numerator": 440, "denominator": 579}
g2 expected: {"metric": "Order Fulfillment Rate", "formula": "(fulfilled / attempted) * 100", "numerator": 440.0, "denominator": 579.0, "result": 75.99, "unit": "ratio"}
g3 input:    {"statement": "Calculate the Order fulfillment rate given the following data.", ..., "numerator": 629, "denominator": 952}
g3 expected: {"metric": "Order fulfillment rate", "formula": "(Orders Shipped / Total Received Orders) * 100", "numerator": 629.0, "denominator": 952.0, "result": 0.66, "unit": "ratio"}
```

Measured over the files:

- **Formula strings shared with dev: 0** in each of g1, g2 and g3. **Metric strings shared with dev: 0** in each.
  g2's `(on_time / total) * 100` differs from dev's `on_time / total * 100` only by parentheses, and the checker
  compares with `!=`.
- Units shared with dev: g1 `percent`, `turns`; g2 `turns`; g3 none. Results written as percent: 9, 8 and 4 of 10;
  as a fraction: 1, 2 and 6 of 10. g3 writes a `* 100` formula beside a fraction result and unit "ratio".
- `formula` failed in 90 of 90 probe trials. Numerator and denominator were right in 88 of 90 (`diag_ground.py`
  confirms every probe numerator and denominator is written in its input). The student did the task; the answer
  key's prose did not match.

The skill encodes two answer keys keyed on input shape. Its renderer (147 lines, all added by dev fix rounds after
the generators ran; `git diff --stat b32e21e 19da49c`) emits A's fixed strings for prose inputs, and for any input
starting with `{` a `given` branch that rebuilds C's convention: the hyphen turned into `‑`, formula `"N/D"`, a
fraction result, the unit copied. No third convention can pass.

### rate-metrics-b: the validation split tested one template

`gen_validation.py` picks `metric, idx = _deterministic_choice(metric_options, 0)` and the unit at index 1 on every
row, so all 10 validation rows are "On‑time delivery rate" in "turns", for both tasks, including the defect and
average task. No gate checks a split's variety. Because the fixer sees failing validation rows, it fit that one
template with the `given` branch. The split was neither varied nor independent of the fixer.

### itemized-invoice: blind-style rows that no model can solve

Dev row `d-s0-t753-00` states every value the answer needs, including "5% discount, 10% tax". Probe g1, row
`h-2261-753-00`:

```
input:    Generate an invoice for Charlie Brown from Creative Studios for: 5x Hardware 97, 6x Shipping 70, 4x Hardware 49, 9x Shipping 46, 4x Installation 73
expected: {"invoice_no": "INV-6190-49", ..., "lines": [{"description": "Hardware 97", "quantity": 5, "unit_price": 239.88, ...}, ...], "subtotal": 7701.09, "discount": 385.05, "tax": 585.28, "amount_due": 7901.32}
```

The invoice number, every unit price, the 5% discount and the tax rate exist only in the generator script. g2 row
`h-753-00` names customer "Charlie Day" in the input and expects "Alice Smith". `diag_ground.py` counts:

| File | Rows with a given value missing from the input | Given values missing |
| --- | --- | --- |
| itemized-invoice dev | 0/30 | 0/484 |
| probe g1 | 10/10 | 62/154 |
| probe g2 | 10/10 | 79/134 |
| probe g3 | 10/10 | 78/126 |
| probe g4 | 10/10 | 68/108 |
| probe g5 | 10/10 | 124/158 |
| rate-metrics-b dev, validation, g1 to g3 | 0 in every file | 0 |

`data_gate` checks that `expected` passes the checker, which compares the output with that same `expected`: a
circular check that any self-consistent row passes. The mutation gate only proves the checker rejects changed
answers. Nothing checks that the answer follows from the input.

### cms1500-claim

Not probed (the spec's step 4 named itemized-invoice only). Its 9 of 30 fits the same mechanism in a milder form,
but that is untested.

## What this means

1. The pilot blind failures measure disagreement between generators, not what the student can do. Reporting them as
   the student failing a task would push the measured share down for a reason unrelated to the hypothesis.
2. The validation split as built cannot catch this. A split the fixer sees gets absorbed, as the `given` branch shows.
3. The fix belongs at the spec stage: one answer key per family, owned by the spec, applied to every generator's rows.

## Factory change

### Rules

1. **The spec owns the answer.** The spec stage writes `scripts/answer.py`, with `answer(facts) -> expected`, and a
   `facts_schema` in the manifest. Both are pinned with the checker. Generators A, B and C write rows
   `{"id", "sample_no", "input", "facts"}`; the factory runs `answer.py` in the sandbox to fill `expected`. A row
   that carries its own `expected` is refused (`row format`). A row where `answer.py` exits non-zero or its result
   fails `check_grade` is refused (`answer failed`).
2. **Grounding gate.** Every leaf value of a row's `facts` must appear in its input. A number matches when any number
   written in the input equals it after removing thousands commas, currency signs and trailing zeros; a percent fact
   also matches `N%`. A string matches as a case-insensitive substring. Otherwise the row is refused
   (`fact not in input`).
3. **Closed text.** Every string field `check_grade` compares by equality is either an `enum` in the answer schema or
   copied by `answer.py` from a string fact. The spec gate refuses an answer schema with a free string field that has
   neither `enum` nor `"x-from-fact"`.
4. **Variety gate.** In each split, for each task with 2 or more rows: every `enum` fact with 2 or more values takes
   at least 2 distinct values, and at most half the task's rows share one input template (the input with every digit
   replaced by `0`, keys sorted, whitespace folded). Otherwise the split is refused (`variety`).
5. **The fixer sees dev rows only.** Fix prompts show failing dev rows. Validation failures appear only as a count per
   `FIX:` line. This changes item 1 of PILOT-DECISION "What changes before scaling", where the author sees the
   validation split.
6. **Dev passes twice.** dev_eval passes only after two consecutive evaluations with 0 failures over dev plus
   validation, so one lucky run of a flaky case cannot pass the gate.

Rule 1 removes the convention gap that rate-metrics-b shows; rule 2 removes the unsolvable rows that itemized-invoice
shows; rules 3 to 6 keep the answer key and the validation split honest.

### Cases that become tests

| # | Input | Expected |
| --- | --- | --- |
| 1 | Generator row `{"id": "h-1", "sample_no": 159, "input": "...", "facts": {...}, "expected": {...}}` | refused: `row format` |
| 2 | rate-metrics-b dev row 1 as facts `{"kind": "on_time", "numerator": 1344, "denominator": 1962}`, input "1344 of 1962 units arrived on or before the promised date" | accepted; `expected` is `answer(facts)` |
| 3 | Probe g2 row 1 as facts `{"kind": "fulfillment", "numerator": 440, "denominator": 579}` | accepted; `expected.formula` is the spec's string, not `(fulfilled / attempted) * 100` |
| 4 | Facts `{"numerator": 1344}`, input "1,344 of 1,962 units" | accepted |
| 5 | Facts `{"discount_pct": 5}`, input "... 5% discount, 10% tax" | accepted |
| 6 | Facts `{"discount_pct": 5}`, input with no discount stated (probe g1 row 1) | refused: `fact not in input` |
| 7 | Facts with line `{"unit_price": 239.88}`, input "5x Hardware 97" | refused: `fact not in input` |
| 8 | Facts `{"customer": "Alice Smith"}`, input naming "Charlie Day" | refused: `fact not in input` |
| 9 | `answer.py` raises on a row's facts | refused: `answer failed` |
| 10 | Answer schema with `"formula": {"type": "string"}`, no `enum`, no `x-from-fact` | spec gate refuses |
| 11 | Answer schema with `"unit": {"enum": ["percent", "turns", "value"]}` | spec gate passes |
| 12 | Validation split of 10 rows, both tasks, `kind` always `on_time`, facts enum of 6 kinds | refused: `variety` |
| 13 | A task's 5 rows, 4 sharing the digit-masked template `{"denominator": 00, "metric": "...", "numerator": 00, "unit": "turns"}` | refused: `variety` |
| 14 | A task's 5 rows, 5 distinct templates, 3 distinct kinds | accepted |
| 15 | Fix prompt built from 2 dev and 2 validation failures | the prompt holds the 2 dev rows and "validation: 2 failures" with their FIX lines, no validation input or expected |
| 16 | dev_eval runs: 0 failures, then 2 failures | stage not passed; fix round starts |
| 17 | dev_eval runs: 0 failures, then 0 failures | stage passes |

## What could not be done

- The blind cases were not examined, by rule, so the step 3 cause is shown on fresh generator B replies, not on the
  held-out rows themselves.
- No itemized-invoice probe passed the factory gates in 5 tries; the real reply did on its first. The step 2 grades
  for itemized-invoice come from gate-failing rows.
- cms1500-claim was not probed.
