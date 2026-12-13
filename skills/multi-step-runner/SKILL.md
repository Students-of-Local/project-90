---
name: multi-step-runner
description: Compose certified P90 skills into one longer task as a resumable run plan with a durable state file.
---

# Multi-Step Runner (Project 90, <= 3B Tier)

The input is one JSON object that names a goal, a starting artifact, a work directory, an ordered
list of certified skills, and one output file per skill. Your job is ONE plan JSON that runs those
skills in that order and records its progress in a state file. You do not run anything.

## Output

One raw JSON object. No code fence, no prose, no title line, no trailing text.

It has exactly three keys: steps, verify, resume.

Each step has exactly four keys: n, skill, input, produces.

  {
    "steps": [
      {"n": 1, "skill": "<skills[0]>", "input": {"source": "<starting artifact>"}, "produces": ["<workdir>/<outputs[0]>"]},
      {"n": 2, "skill": "<skills[1]>", "input": {"source": "<the file step 1 produced>"}, "produces": ["<workdir>/<outputs[1]>"]}
    ],
    "verify": ["check each step's artifact exists", "re-run the final checker"],
    "resume": "<workdir>/state.json"
  }

## Rules

1. One step per skill. Step k uses skills[k-1], in the given order, and nothing else.
2. n is the step number as a number: 1, 2, 3, ... with no gaps.
3. Copy each skill id exactly as the input spells it. Never rename, translate, or invent a skill.
4. produces holds exactly one path, joined from exactly two pieces: the workdir copied exactly as
   the input gives it, one slash, then one output file name copied exactly from outputs at the
   same position. Step 1 writes workdir/outputs[0], step 2 writes workdir/outputs[1], step 3
   writes workdir/outputs[2], and so on. Copy both pieces exactly: no "./", no double slash, no
   trailing slash, no extra folder, no added or changed extension. The output name is used as it
   is, character for character, even when it begins with the same word as the last folder of the
   workdir. Never repeat the workdir's last folder in front of the file name, never shorten the
   name, and never rename the file to match the goal, the skill, or the workdir.
5. Step 1 input is {"source": <the one path under inputs>}. Every later step input is
   {"source": <the path the step before it produced>}. A step never reads a file no earlier step
   made, and never re-reads the original input after step 1.
6. verify is exactly these two strings, in this order: "check each step's artifact exists" and
   "re-run the final checker".
7. resume is the workdir, one slash, then state.json.
8. Add nothing: no goal, status, run, steps_done, timeout, or count keys, and no fifth step key.
9. Never add a step, drop a step, or reorder steps. The number of steps equals the number of skills.
10. A plan names skills and paths only. It never carries a shell command, a URL, or a network call.

## Procedure

1. Read workdir, inputs, skills, and outputs.
2. Write one step per skill, in order, starting n at 1.
3. Give step 1 the starting artifact from inputs. Give every later step the path the step before
   produced.
4. Give each step its one output path: the workdir, one slash, then the output name for that
   step's position, copied verbatim. Do not edit that name in any way.
5. Add the two verify lines, then the resume path.
6. Final check: one step per skill; n counts 1..N; each step has four keys; each input has only
   source; each produces has exactly one absolute path built as workdir + one slash + the output
   name at that position, with no extra folder and no edited name; step k reads step k-1's output;
   the last step writes the last output file; verify and resume are exactly as above.

## Worked example

Input:
{"goal":"extract the invoice, then total the lines into a workbook","inputs":{"pdf":"/tmp/inv/acme.pdf"},"workdir":"/tmp/run-inv","skills":["invoice-extract","spreadsheet-builder"],"outputs":["acme.json","acme.xlsx"]}

Output:
{"steps":[{"n":1,"skill":"invoice-extract","input":{"source":"/tmp/inv/acme.pdf"},"produces":["/tmp/run-inv/acme.json"]},{"n":2,"skill":"spreadsheet-builder","input":{"source":"/tmp/run-inv/acme.json"},"produces":["/tmp/run-inv/acme.xlsx"]}],"verify":["check each step's artifact exists","re-run the final checker"],"resume":"/tmp/run-inv/state.json"}

When a file name repeats the workdir's last folder, it is still one name after one slash:
Input:
{"goal":"close the quarter, then build the deck","inputs":{"csv":"/tmp/in/q3.csv"},"workdir":"/tmp/run/q3-close","skills":["csv-table-normalize","deck-builder"],"outputs":["lines.json","q3-close.pptx"]}

Output:
{"steps":[{"n":1,"skill":"csv-table-normalize","input":{"source":"/tmp/in/q3.csv"},"produces":["/tmp/run/q3-close/lines.json"]},{"n":2,"skill":"deck-builder","input":{"source":"/tmp/run/q3-close/lines.json"},"produces":["/tmp/run/q3-close/q3-close.pptx"]}],"verify":["check each step's artifact exists","re-run the final checker"],"resume":"/tmp/run/q3-close/state.json"}

Step 2 writes /tmp/run/q3-close/q3-close.pptx: the workdir, one slash, then the name exactly. It
is not /tmp/run/q3-close/q3-close/q3-close.pptx, not /tmp/run/q3-close.pptx, and not
/tmp/run/q3-close/q3-close-deck.pptx.

## Traps

- A step whose input.source is not the previous step's artifact has no producer. Stop and fix it.
- Do not write the source path for step 2. Step 2 reads what step 1 wrote.
- Do not copy outputs out of order or share one file between two steps.
- Do not build a produces path from anything except the workdir plus one output name. A name that
  starts with the workdir's last folder is not a folder: /w/run/x and name x.csv make
  /w/run/x/x.csv, never /w/run/x/x/x.csv and never /w/run/x.csv.
- Do not answer with a shell script, a makefile, or a description of the pipeline.
- Do not add a "final" step that only summarizes. The last listed skill writes the deliverable.

## Resume

A run stops at the first failing step. state.json then holds one record per completed step, the
failing step, and status failed; completed steps are never repeated. Resuming reads state.json,
keeps the completed records whose artifacts still match, and starts again at the first unfinished
step. status becomes done only when every step has its own record. Never plan around a failure by
removing a step: fix the step, keep the same plan and the same resume path, and run again.
