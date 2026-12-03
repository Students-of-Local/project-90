# Decision models as a second student: first A/B

Date: 2026-12-03. Status: measured on dev and validation rows only. No held-out data was read or graded, and
nothing here changes certification.

## Question

Liquid's decision models (d1) answer named questions over a state in one forward pass and return calibrated
probabilities, with no generated tokens. Many factory failures involve an enum or boolean output field. Does a
decision model answering those fields, while LFM3-1.7B with the skill answers the rest, lower failures?

## Setup

| Item | Value |
|---|---|
| Student | LFM3-1.7B Q4_K_M, the factory student, unchanged |
| Decision model A | `LiquidAI/d1-2B-GGUF` Q4_K_M, revision `4a181094d1b6addfaa3a0956f78e7ab2aa406a0c`, SHA-256 `adca5789ad30ae6027e8e936749bb9f19673097492ab26fa1c5b69643ca50b4b`, 1.92B parameters |
| Decision model B | `LiquidAI/d1-omni-600M-GGUF` Q8_0, revision `8eb2d2a1c5404bba8a34a88bd8e159c242197d51`, SHA-256 `cd94463f4cac9c700ec6750df8df005bb6846de410e159d1f5e985e1171693d3`, 587M parameters |
| Server | llama.cpp b12823, `POST /v1/systemone`, `-b 8192 -ub 8192 --cache-ram 0` |
| Families | 16 factory families that failed the dev fix loop and have at least one top-level enum or boolean output field, each at its branch's last skill files |
| Rows | each family's 30 dev and 10 validation rows, seed 1, 640 trials per arm |
| Tool | `tools/decision_ab.py` (hybrid mode in `src/p90/runner.py`, question building in `src/p90/decision.py`) |

The hybrid arm asks one question per top-level enum field (choice) or boolean field (noul), built from the field's
description and the SKILL.md rule lines that name it, and writes the answer over the student's value before the
renderer and checker run. An arm with a confidence floor keeps the student's value when the decision model is less
sure than the floor.

## Question text matters

The first question builder took every SKILL.md line that named the field, which included JSON examples showing one
value. Measured with d1-2B answering alone on 6 families whose skills pass dev:

| Family | All decision fields right, example lines kept | Rule lines only |
|---|---|---|
| s0868 | 15/40 | 40/40 |
| s0352 | 1/40 | 35/40 |
| s1309 | 15/40 | 40/40 |
| s0059 | 32/40 | 39/40 |
| s0598 | 38/40 | 38/40 |
| s0579 | 40/40 | 19/40 |

The builder now skips example lines. That fixed the worst cases but cost s0579, where the example lines carried the
deciding cue; question text is a per-skill tuning surface, not a solved step. d1-omni-600M stayed weak on text decisions (as low as 0/40 and 3/40 on s0352).

## Result

Failing trials out of 640 (480 dev, 160 validation):

| Arm | Dev | Validation | All |
|---|---|---|---|
| LFM3 + skill | 353 | 121 | 474 |
| + d1-2B, always | 352 | 123 | 475 |
| + d1-2B, confidence at least 0.9 | 355 | 120 | 475 |
| + d1-omni-600M, always | 394 | 138 | 532 |
| + d1-omni-600M, confidence at least 0.9 | 355 | 121 | 476 |

Routing each field to d1-2B only where it beat the student on that family's dev rows, scored on the validation
rows: 223 of 280 decision values right, against 222 for the student alone and 206 for d1-2B alone.

Per family the effect swings both ways. d1-2B helps where the student misreads a label (s0144: 28 failing trials
to 9; s1074 `movement_status` 30/40 to 37/40) and hurts where the rule needs arithmetic or a threshold
(s0688 `status` 40/40 to 13/40; s1139 `confirmed` 39/40 to 18/40; s0880 `sex` 40/40 to 29/40). Most failing trials fail on a number or text
field, which a decision model does not answer, so the arm cannot move the total much.

## Conclusion

At seed 1 on these 16 families, neither decision model lowers failures in total, with or without a confidence floor
or per-field routing. d1-omni-600M is clearly worse. The gains are real but family specific, so the useful shape is
a per-family choice: keep the decision model where it lowers dev failures, drop it where it does not.

The toaster cap counts parameters active at one time (ruling of 2026-12-03). Per request the decision model answers
first and the student runs after it, so on one request at a time LFM3-1.7B plus d1-2B never has more than 1.92B
parameters active, and the two quantized files together take about 2.2 GB. (The A/B runs above used 8 parallel
workers for speed, so both servers were busy at once there; that is a test harness choice, not the deployed shape.)

## Rerun

    python3 tools/decision_ab.py --root <dir holding skills/<id>> --family <id> \
      --decision-url http://127.0.0.1:8092 --min-confidence 0 --min-confidence 0.9 --seeds 3 --out ab.json

The tool copies only the dev and validation rows; it never opens a held-out file.
