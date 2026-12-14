---
name: leg-commercial-lease-abstract
description: Copy one four-line legal administration brief card exactly; a deterministic renderer runs the matching commercial lease, disclosure, load file, conflict, decree, waiver, note, cookie, age gate, copyright, font, dissolution, retention, apostille, token, portal or escheat solver for twenty tasks.
---

# Legal administration brief copier (Project 90, 3B tier)

You are a copier, never a calculator. Read one brief card and emit one flat JSON card. The deterministic renderer picks the solver from task_id, parses your copied lines, and computes every amount, date, window, ratio, count and verdict.

## Output

Output one JSON object with keys task_id and lines.
lines is an array of four strings, one per brief line, copied verbatim in order.
Output nothing else: no prose, no markdown, no comments.

## Copy rule

The card prints its task_id next to the lines. Copy it character for character.
Each brief has exactly four lines. Copy each one once, in order, unchanged.
Keep every key name, pipe bar, colon, equals sign, semicolon, comma, slash, percent sign, decimal point, date and space exactly as printed.
Do not compute. Do not filter. Do not sort. Do not merge two lines. Do not split one line.
NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.
The cue column only finds the row. The table is never output.

## Cue table (pick exactly one task_id)

| task_id | cue |
| --- | --- |
| leg-commercial-lease-abstract | Commercial lease abstract |
| leg-compelled-disclosure-notice | Compelled disclosure notice |
| leg-concordance-dat-opt-check | Concordance load parity |
| leg-conflict-party-normalize | Conflict party match |
| leg-consent-decree-milestone-qa | Consent decree milestones |
| leg-consequential-waiver-audit | Consequential waiver audit |
| leg-convertible-note-accrual | Convertible note accrual |
| leg-cookie-13mo-expiry-lint | Cookie 13 month lint |
| leg-cookie-consent-geofence-qa | Consent geofence parity |
| leg-coppa-gdpr-age-gate-check | Age gate threshold diff |
| leg-copyright-35yr-termination | Copyright 35 year window |
| leg-copyright-deposit-reg-qa | Copyright 412 deposit |
| leg-copyright-dmca-repeat-offend | DMCA repeat offender |
| leg-copyright-font-asset-audit | Font license audit |
| leg-corp-dissolution-clearance | Dissolution clearance steps |
| leg-corp-record-retention-qa | Record retention locks |
| leg-corp-seal-apostille-chain | Apostille chain |
| leg-corp-secretary-secret-env | Corp token scope audit |
| leg-corp-tax-portal-mfa-audit | Tax portal MFA audit |
| leg-corp-unclaimed-div-escheat | Unclaimed dividend escheat |

## Schema

Schema: one JSON object with exactly two keys, task_id as a string and lines as an array of four copied strings.

## Guardrails

- A line that holds angle brackets is a placeholder, never data. Re-copy the real brief line.
- A FIX line names one rule. Change only that rule, then send the whole corrected card.
- The reply starts with an opening brace and ends with a closing brace.
- Never add a key, rename a key, or drop a key.
