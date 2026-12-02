# Why rate-metrics-b passed dev and validation and failed blind

Date: 2026-12-01. Student model: `LFM3-1.7B` Q4_K_M. Factory code: `0b16745` (origin/main). Nobody opened, counted or
classified a held-out case or output for this diagnosis. The only held-out figures used are the aggregate failure
counts `p90 factory status` prints for each family (for example "held-out: 30 failures of 30 trials"). Every case quoted here comes from a dev split, a
validation split, or a probe file written for this diagnosis.

## Verdict

**The scoring path is sound. The factory has no single answer key.**

The checker grades text fields (`formula`, `metric`, `unit`) and convention-dependent numbers (percent or
fraction, tax base) by exact match against each row's `expected`. Each generator's script writes `expected` itself,
so each generator picks its own conventions. Generator A's conventions reach the skill through dev fix rounds.
Generator B never sees them and invents others. A skill fit to A's answer key then fails every B row, even when
the student extracts the right numbers.

For itemized-invoice it is likely worse: in fresh replies, generator B's model writes rows whose expected answer is not in the input at all (prices,
invoice numbers, discount and tax rates that exist only inside the generator script). No gate refuses such a row. Those replies all failed other factory gates, so this part rests on rows the factory
would have refused, and stays suggestive.

`research/PILOT-DECISION.md` named generator A's case style as the likely cause and predicted that a validation split
would test it. That diagnosis was wrong in its mechanism. The skills are fit to A's answer conventions, not A's input
layout, and a split the fixer can see cannot catch that: the fixer absorbs the validation writer's conventions too.

**Confidence: high on the mechanism, not provable on the blind cases.** The mechanism is in the code, and fresh
replies from generator B's model, prompt and gates reproduce the blind result: 0 of 30 on each of 3 faithful
rate-metrics-b probes (blind: 0 of 30) and 0 of 30 on each itemized-invoice probe (blind: 0 of 30), though every itemized-invoice probe failed a
factory gate, so that half is suggestive, not a reproduction. Rule 1 of this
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
# generator calls, from the repo root, as one command each (tags g1, g2, g3 for rate-metrics-b; g1 to g5 for itemized-invoice)
pass-cli run --env-file ~/.config/p90/factory.env -- python3 research/pilot-diagnosis/diag_probe.py rate-metrics-b $R gemini-3.1-flash-lite --prompt-ref b32e21e --tag g1
pass-cli run --env-file ~/.config/p90/factory.env -- python3 research/pilot-diagnosis/diag_probe.py itemized-invoice $I gemini-3.1-flash-lite --avoid anthropic --prompt-ref 62cface --tag g1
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
what this prompt and model write. Probe g2 failed "expected passes check" on row 1: a row whose `expected` fails its
own checker cannot be passed by any output, so g2's 0/30 is not evidence about the student.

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
   that carries its own `expected` is refused (`row format`), and so is a number fact that is NaN or Infinity. A
   row where `answer.py` exits non-zero or its result fails `check_grade` is refused (`answer failed`). The manifest
   also lists `facts_examples`, one or more facts objects that fit `facts_schema`; the spec gate runs `answer.py` on
   each in the sandbox and refuses the spec (`answer key`) when it raises on one or gives no JSON value.
   `check_grade` is not run there: it grades an answer against an input, and no input exists before a generator
   writes one. When `answer.py` or `check_grade` fails every row of one generator reply, the key is wrong, not the
   rows: the spec's model is charged, the reply's model gets no outcome, and the queue sends the family back to the
   spec stage as a rewind does, failing it after 3 such faults since the last hand rewind or retry.
2. **Grounding gate.** Every leaf of a row's `facts` must be grounded in its input, by its kind in `facts_schema`.
   A string input is the one text for every kind. Any other input is walked, never dumped as JSON: its strings and
   keys at any depth are the texts for string and `enum` facts, and those plus each finite number value written out
   in plain decimal (`1e20` as `100000000000000000000`) are the texts for number facts. A boolean or null states
   nothing. So a string fact with a newline, quote or backslash can be stated, and the escape `\n` in a dump never
   states `n`. A fact must be stated within one text.
   - Number tokens are the matches of the regex
     `(?<![\d.])(?:(?<![^\W_])(?P<sign>[-\u2212]))?(?P<digits>\d+(?:,\d{3})*(?:\.\d+)?)(?!\.?\d|,\d{3})` in a
     text, with commas removed. A token is negative when `-` or U+2212 sits right before its first digit and the
     character before that sign is not a letter or digit (or the sign starts the text): `balance -5` states -5,
     while `2024-05` states 5. A number fact matches when a token has the same sign and the same `Decimal` value (so
     `12.5` matches `$12.50`, `5` matches `5x`, and `134` does not match `1340`); a positive fact never matches a
     negative token, and the reverse. A token never ends where a digit, `.` and a digit, or `,` and three digits
     follow, so a decimal is one token or none: `widget,1.50,3` states 1.5 and 3 but not 1, and `1.2.3` states
     nothing. `1,234` states 1234 and not 1, and `1,2345` states neither 1 nor 1234, while `widget,12,3` states 12
     and 3. The generator prompts say to separate list numbers with a comma and a space. A number fact marked
     `"x-percent": true` matches only a token followed directly by `%` or by ` percent` as a whole word (so not
     `percentile` or `percentage`). A number fact that is NaN or infinite does not fit `facts_schema` (`row format`).
   - A string fact must appear in a text exactly, case included, with no letter or digit directly before or after
     it. A string fact that is empty or only whitespace counts as not stated, and the generator prompts say never to
     emit one.
   - An `enum` fact must declare `"x-cues"`: for each value, a list of phrases that signal it. The spec gate refuses
     an enum fact with a value that has no cues. A text must contain at least one cue of the row's value,
     ignoring case, with no letter or digit directly before or after it. Limit: a cue also matches inside a negation
     ("not on time").

   Otherwise the row is refused (`fact not in input`). Limit: a small unmarked number can match by chance. The
   percent mark and the cues catch the cases the pilots showed, not every possible one.
3. **Closed text.** Every string field of the answer schema, at any depth, is an `enum`, a date, or marked
   `"x-from-fact": "<fact path>"`. A date is a `"type": "string"` node with `"format"` set to exactly one of
   `"date"` or `"date-time"`; it needs no `enum`, `const` or mark, since its value is exact, not prose. Each has the
   one spelling the student's decoder can write: in distilled mode the answer schema becomes a llama.cpp grammar,
   whose `time` needs seconds and a `Z` or offset, so a bare `"time"` format is refused and a date-time is always
   UTC with seconds. `format` on any other node, or with another value, is refused (`closed text (<path>: format)`),
   and so is `format` beside `enum`, `const`, `x-from-fact` or a combiner (`closed text (<path>: <keyword>)`). No other string is
   free. A fact path is dot-separated keys with `[]` after an array key, for example `customer` or
   `lines[].description`; inside an array the answer and the facts align by index. The spec gate refuses an answer
   schema with a string field that is none of these, an object without `additionalProperties: false` (a schema there
   would make every key free text, `closed text (<path>: additionalProperties)`), or one nested more than 32 levels
   (`closed text (<path>: depth)`). For each row, the factory checks that `answer(facts)` is closed text under the
   answer schema: every `x-from-fact` field equals the fact at its path exactly, every other string is an `enum`
   member or `const` or matches its `format` in full (date `YYYY-MM-DD`, date-time `YYYY-MM-DDTHH:MM:SSZ` with hours
   00 to 23, all in ASCII digits, and accepted by Python's `fromisoformat`), no key is outside `properties`, and every value has its JSON type (an integer of any size is a
   number); otherwise the row is refused (`answer failed`).
4. **Variety gate.** In each split the generator stage builds (dev over all its seeds, validation and held-out), for
   each task with 2 or more rows: every `enum` fact with 2 or more values for that task takes at least 2 distinct
   values, and at most half the task's rows (floor(n/2)) share one input template. An enum's values for a task are
   those listed under `"x-task-values": {"<task_id>": [...]}` when the fact declares it, else all its values. Enum
   facts count at any depth: each is keyed by its path with array indices collapsed (`items[].kind`), and its
   values are pooled over every leaf at that path in the task's rows; a path no row of the task reaches is not
   checked. The template is a string input as is, any other input as `json.dumps(input, sort_keys=True,
   ensure_ascii=False)` (the whole input, not rule 2's walk), with each run of digits replaced by one `0` and each
   run of whitespace by one space. Otherwise the split is refused: `gate variety failed: <split> task <id>: <path>
   has one value` or `... <k> of <n> rows share one template`. The message names the split, a task id, a fact path
   from `facts_schema` and counts, never row text, so no held-out input, fact value or template reaches a message,
   log or ledger. The refusal is charged to the model that wrote the split (generator A, C or B), as `coverage` and
   `unique inputs` are. Limits: prose inputs that differ in any word count as distinct templates, and inside an
   object input a newline or tab in a string is its JSON escape, not whitespace.
5. **The fixer sees dev rows only.** Fix prompts show failing dev rows as they do now. Counts are per case: a case
   fails when any of its seeded trials fails. Each `FIX:` line is masked by replacing each run of digits with `0`
   and each quoted span (`'...'` or `"..."`, shortest match within the line) with `"..."`. A failing validation case
   is matched when every one of its masked `FIX:` lines equals a masked line of some failing dev case; a matched
   case adds 1 to a count shown on each of those dev lines. Every unmatched validation case appears only in one bare
   count, `validation: N other failures`, with no `FIX:` text. No
   validation input, expected value, output or `FIX:` text reaches the author. This changes item 1 of
   PILOT-DECISION "What changes before scaling", where the author sees the validation split.
6. **Dev passes twice.** dev_eval passes only after two consecutive evaluations of the same skill version, each with
   0 failures over dev plus validation, so one lucky run of a flaky case cannot pass the gate. A fix round changes
   the version and starts the count again. The second evaluation spends no fix round; when it fails, the fix round
   that follows counts against the fix-round limit as usual.

Rule 1 removes the convention gap that rate-metrics-b shows; rule 2 removes the unsolvable rows that itemized-invoice
suggests; rules 3 to 6 keep the answer key and the validation split honest.

### Cases that become tests

| # | Input | Expected |
| --- | --- | --- |
| 1 | Generator row `{"id": "h-1", "sample_no": 159, "input": "...", "facts": {...}, "expected": {...}}` | refused: `row format` |
| 2 | Facts `{"kind": "on_time", "numerator": 1344, "denominator": 1962}`, `kind` cues for `on_time` include "on or before", input "1344 of 1962 units arrived on or before the promised date" (rate-metrics-b dev row 1) | accepted; `expected` is `answer(facts)` |
| 3 | Probe g2 row 1 as facts `{"kind": "fulfillment", "numerator": 440, "denominator": 579}`, its input holding a `fulfillment` cue | accepted; `expected.formula` is the spec's string, not `(fulfilled / attempted) * 100` |
| 4 | Facts `{"numerator": 1344}`, input "1,344 of 1,962 units" | accepted |
| 5 | Facts `{"discount_pct": 5}` marked `x-percent`, input "... 5% discount, 10% tax" | accepted |
| 6 | Facts `{"discount_pct": 5}` marked `x-percent`, input "5x Hardware 97 ..." with no percent stated (probe g1 row 1) | refused: `fact not in input` |
| 7 | Facts with line `{"unit_price": 239.88}`, input "5x Hardware 97" | refused: `fact not in input` |
| 8 | Facts `{"customer": "Alice Smith"}`, input naming "Charlie Day" | refused: `fact not in input` |
| 9 | Facts `{"kind": "fulfillment"}` with cues "fulfilled", "fulfillment", input "1344 of 1962 units arrived on or before the promised date" | refused: `fact not in input` |
| 10 | Facts `{"metric": "Order fulfillment rate"}`, input "Order Fulfillment Rate: 440 of 579" | refused: `fact not in input` |
| 11 | Facts `{"metric": "rate"}`, input "rates for May" | refused: `fact not in input` |
| 12 | `answer.py` raises on a row's facts | refused: `answer failed` |
| 13 | Answer field `metric` marked `"x-from-fact": "metric"`, `answer.py` returns a different string than the fact | refused: `answer failed` |
| 14 | Answer schema with `"formula": {"type": "string"}`, no `enum`, no `x-from-fact` | spec gate refuses |
| 15 | Answer schema with `"unit": {"enum": ["percent", "turns", "value"]}` | spec gate passes |
| 16 | Validation split of 10 rows, both tasks, `kind` always `on_time`, facts enum of 6 kinds | refused: `variety` |
| 17 | A task's 5 rows, 4 sharing one template once digit runs are masked (for example "73 of 100 on time" and "1344 of 1962 on time") | refused: `variety` |
| 18 | A task's 5 rows, 5 distinct templates, 3 distinct kinds | accepted |
| 19 | Fix prompt from 2 dev failures and 2 validation failures whose masked `FIX:` lines match the dev lines | the prompt holds the 2 dev rows, each `FIX:` line with its validation count, and no validation input, expected or output |
| 20 | Fix prompt from 1 dev failure and 1 validation failure with `FIX: formula must be 'fulfilled / attempted'` that matches no dev line | the prompt holds "validation: 1 other failures" and not the string `fulfilled / attempted` |
| 21 | dev_eval on one version: 0 failures, then 2 failures | stage not passed; a fix round starts and counts against the limit |
| 22 | dev_eval on one version: 0 failures, then 0 failures | stage passes |
| 23 | 0 failures on version 1, then 1 failure; after the fix round, 0 failures once on version 2 | stage not passed: version 2 needs a second run with 0 failures |
| 24 | Facts `{"quantity": 5}`, input "5x Hardware 97" | accepted |
| 25 | Facts `{"unit_price": 12.5}`, input "Paper $12.50" | accepted |
| 26 | Facts `{"count": 134}`, input "1340 units" | refused: `fact not in input` |
| 27 | Input object `{"metric": "On\u2011time delivery rate", "n": 5}`, facts `{"metric": "On\u2011time delivery rate"}` | accepted (the walk reads the string itself) |
| 28 | `facts_schema` enum `kind` with values `on_time`, `fulfillment`, cues given for `on_time` only | spec gate refuses |
| 29 | Answer schema `lines` array of objects with `"description": {"type": "string"}` and no mark | spec gate refuses; with `"x-from-fact": "lines[].description"` it passes |
| 30 | Task 20303's 4 rows all `kind` `defect_pct`, with `"x-task-values": {"20303": ["defect_pct"]}` | accepted (one value for that task) |
| 31 | Dev case fails with `FIX: must be 'X'`; validation case fails with `FIX: must be 'Y'` | matched: a count of 1 on the dev line, no `Y` in the prompt |
| 32 | Validation case fails with two `FIX:` lines, one matching a dev line and one not | unmatched: counted in "validation: 1 other failures" only |
| 33 | Manifest with no `facts_examples`, or an example off `facts_schema`; or `answer.py` with no `answer` function, or one that raises on an example | spec gate refuses: `answer key` |
| 34 | `answer.py` returns a fraction where the checker wants a percent, on every row of generator A's reply | the spec's model is charged, generator A gets no outcome, the family goes back to spec; the third such fault fails it |
| 35 | `answer.py` fails only some rows of a reply | refused: `answer failed`, charged to the generator's model |
| 36 | `facts_schema` enum with a list or object member, in `enum` or `x-task-values` | spec gate refuses: `answer key (<path>)` |
| 37 | Facts `{"total": NaN}` or `{"total": Infinity}` | refused: `row format` |
| 38 | Answer schema `{"properties": {}, "additionalProperties": {"type": "integer"}}`, alone or inside `anyOf`, and the answer `{"pct of orders late because of rain": 3}` | spec gate refuses: `closed text ((answer): additionalProperties)`; the per-row check refuses the answer |
| 39 | Answer `{"n": 10**400}` under `{"n": {"type": "integer"}}` | accepted |
| 40 | Answer schema nested 700 levels | spec gate refuses: `closed text (<path>: depth)` |
| 41 | `x-from-fact` naming an enum fact with a non-string member | spec gate refuses: `closed text (<path>)` |
| 42 | `facts_examples` whose answer leaves `output_schema` | spec gate refuses: `answer key (answer.py on facts_examples[0] leaves output_schema)` |
| 43 | Facts `{"balance": -5}`, input "balance -5" (or with U+2212); and facts `{"balance": 5}` with the same input | -5 accepted; 5 refused: `fact not in input` |
| 44 | Facts `{"month": 5}`, input "2024-05"; and facts `{"month": -5}` with the same input | 5 accepted; -5 refused: `fact not in input` |
| 45 | Facts `{"n": 1234}`, input "1,2345"; and facts `{"n": 2}`, input "1, 2, 3" | 1234 refused: `fact not in input`; 2 accepted |
| 46 | Facts `{"rate": 5}` marked `x-percent`, input "5 percentile" or "5 percentage points"; and input "5 percent." | the first two refused: `fact not in input`; the last accepted |
| 47 | Facts `{"customer": ""}`, input "Bill to: , total 5" | refused: `fact not in input` |
| 48 | Facts `{"n": 1.5}` or `{"n": 3}`, input "widget,1.50,3"; facts `{"n": 1}` with the same input; facts `{"n": 1.2}`, input "version 1.2.3" | 1.5 and 3 accepted; 1 and 1.2 refused: `fact not in input` |
| 49 | Facts `{"n": 12}` or `{"n": 3}`, input "widget,12,3"; facts `{"n": 1}`, input "1,234" | 12 and 3 accepted; 1 refused: `fact not in input` |
| 50 | Facts `{"customer": " "}` or a tab or newline, in a string or an object input that holds whitespace | refused: `fact not in input` |
| 51 | Facts `{"count": 10**400}`, input "count " and its digits | accepted |
| 52 | Object input `{"body": "line1\nline2"}`, facts `{"note": "line1\nline2"}`; and facts `{"note": "nline2"}` | the first accepted; `nline2` refused: `fact not in input` |
| 53 | Object input `{"memo": "1,344 of 1,962", "price": 12.5, "big": 1e20, "debt": -5}`, number facts 1344, 12.5, 1e20 and -5; and 5 or 20 | the first four accepted; 5 and 20 refused: `fact not in input` |
| 54 | Object input `{"status": "arrived ON TIME"}`, facts `{"kind": "on_time"}` | accepted |
| 55 | A task with 1 row | not checked: accepted |
| 56 | A task's 4 rows, 2 sharing one template; and 3 sharing one | the first accepted (2 <= floor(4/2)); the second refused: `variety` |
| 57 | A task's 3 rows, 2 sharing one template | refused: `variety` (2 > floor(3/2)) |
| 58 | Nested enum `items[].kind` with one value over every item of a task's rows | refused: `variety (dev task <id>: items[].kind has one value)` |
| 59 | Object inputs that differ only in digit values and key order | one template |
| 60 | Held-out split refused by `variety` | the message names the split, task id and counts only: no held-out input, fact value or template in the message, logs or ledger |
| 61 | A family pinned with the `GATES` from before `variety`, reaching the generator stage | refused by `refuse_an_older_spec`, no outcome recorded |
| 62 | Answer schema `{"scheduled_date": {"type": "string", "format": "date"}}` | spec gate passes |
| 63 | The same with `"format": "email"`, or `"format": "date"` on an integer node | spec gate refuses: `closed text (<path>: format)` |
| 64 | Answer `"2026-03-14"` at a `date` node | accepted |
| 65 | Answers `"2026-3-14"`, `"2026-02-30"`, `"March 14, 2026"`, `"2026-03-14 "`, the date in fullwidth digits, or the integer `20260314` at a `date` node | refused: `answer failed` |
| 66 | `"format": "time"`; `"format": "date"` beside `enum`, `const` or `x-from-fact` | spec gate refuses: `closed text (<path>: format)`, `(<path>: enum)` and so on |
| 67 | Date-time `"2026-03-14T09:30:00Z"`; `"2026-03-14T09:30Z"`, `"2026-03-14T09:30:00+05:00"`, `"2026-03-14T24:00:00Z"`, `"2026-03-14 09:30:00Z"` | the first accepted; the rest refused |
| 68 | A `format` node inside `anyOf` or array `items` | the same rules apply |

## What could not be done

- The blind cases were not examined, by rule, so the step 3 cause is shown on fresh generator B replies, not on the
  held-out rows themselves.
- No itemized-invoice probe passed the factory gates in 5 tries; the real reply did on its first. The step 2 grades
  for itemized-invoice come from gate-failing rows.
- cms1500-claim was not probed.
