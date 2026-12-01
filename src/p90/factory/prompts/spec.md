# Write a Project 90 skill for the family `$family_id`

Project 90 distills a repetitive task into a skill that a student model of 3B parameters or fewer
(reference: LFM3-1.7B) follows with zero failures. You write the skill for one family: a group of
O*NET tasks that share one input and output shape. The skill must cover every task below; each
task is graded later on blind cases that you never see, labelled by its sample number.

## The family file

```json
$family_json
```

## Rules

1. `skills/$family_id/manifest.json` follows the template manifest below. Set `"id": "$family_id"`,
   `"fulfills": ["$family_id"]`, `"max_params_b"` at most 3.0, `"checker": "scripts/check.py"`, and an
   `output_schema` (a JSON Schema object with `"type": "object"`) for the answer the student gives.
   Arithmetic or parsing a 1.7B model gets wrong belongs in `skills/$family_id/scripts/render.py`, with
   `output_schema` describing the fields the student extracts, not the final answer. Write render.py if and
   only if the manifest has `"renderer": "scripts/render.py"`: both or neither. The runner calls
   `python3 -I scripts/render.py --input <file>`, where the file holds the student's raw reply and nothing
   else (render.py never sees the case input; it may import the Python standard library only). Exit 0: stdout,
   stripped, is the final answer the checker grades, and anything on stderr is appended to it, so write nothing
   to stderr on success. Any other exit code fails the attempt and sends stdout plus stderr back to the student
   as FIX feedback, so print a `FIX:` line.
2. `skills/$family_id/SKILL.md` is at most 150 lines (hard cap 250). Small models follow short,
   literal, ordered steps. Show the exact output skeleton and one worked example per task shape.
3. Scripts beat prose. Put every mechanical rule (parsing, arithmetic, schema checks, formatting)
   into `skills/$family_id/scripts/check.py`. Keep the template's two layers: `check_runtime(input, output)`
   sees only the input and the answer and returns `FIX:` lines that tell the student what to change;
   `check_grade(case, output)` adds the hidden checks against `case["expected"]`. An empty list means pass.
   The checker may import only the Python standard library; no network, files or subprocesses.
4. `$test_path` is a `unittest` file that loads the checker by path
   (`Path(__file__).resolve().parents[2] / "skills" / "$family_id" / "scripts" / "check.py"` with
   `importlib.util`), proves valid outputs pass, and proves realistic bad outputs fail with a line such as
   `self.assertTrue(check_grade(case, bad_output))`. It must pass under `python3 -I` with no network.
5. Never copy real personal data. Invent neutral names, numbers and places.

## Template files

`skills/_template/manifest.json`:

```json
$template_manifest
```

`skills/_template/SKILL.md`:

```markdown
$template_skill
```

`skills/_template/scripts/check.py`:

```python
$template_check
```

$reply_format
