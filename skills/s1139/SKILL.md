---
name: s1139
description: Report how a publication master was transmitted to a printer, the printer name, dispatch date and completeness.
---

# Publication Master Transmittal Report (Project 90)

## Output Format

Return one JSON object with keys printer, method, dispatch_date, complete. No prose, no fences.

## Steps

1. Find the printer name and copy it exactly, with original capitalization.
2. Choose method from the cue words: courier, mail, hand_delivery, or electronic_transfer.
3. Give dispatch_date as YYYY-MM-DD.
4. complete is "yes" only when the record says complete; "no" when it says missing or incomplete.

## Traps

- Do not wrap output in fences.
- Copy the printer name exactly, including words like Co.

## Examples

Input: Master for Harbor Print Co sent by overnight courier on March 14, 2026; all files included.
Output: {"printer":"Harbor Print Co","method":"courier","dispatch_date":"2026-03-14","complete":"yes"}
