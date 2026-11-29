---
name: chmod-symbolic-calc
description: Transcribe a base octal and symbolic chmod rules into a card that a deterministic script resolves into exact octal and rwx permissions with zero failures on <=3B local models.
---

# chmod Transcription Card (Project 90, <= 3B Tier)

You are given a base octal permission and a comma-separated list of symbolic chmod rules. Transcribe them into ONE raw JSON object with these EXACT 2 keys: base, rules. A deterministic script then applies the rules and computes the final octal and rwx string.

## Hard Output Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- "base" is the 3-digit octal exactly as given (each digit 0-7).
- "rules" is the symbolic chmod string exactly as given, copied verbatim.
- You transcribe only; the script does the arithmetic.

## How to fill the card

1. Read the base octal after "Base:" and copy it into "base".
2. Read everything after "Rules:" and copy it into "rules", keeping the commas, the who letters (u/g/o/a), the operators (=/+/-), and the permission letters (r/w/x) exactly.

## Symbolic chmod reference (the script applies this)

- who: u=owner, g=group, o=other, a=all three.
- operator: "=" replace, "+" add bits, "-" remove bits.
- perms: r=read, w=write, x=execute.
Example meaning: base 644 with rules "u+x" -> owner gains execute -> 744 rwxr--r--.

## Examples

Example 1 (Base: 644, Rules: u+x):
{"base": "644", "rules": "u+x"}

Example 2 (Base: 777, Rules: g=,o=):
{"base": "777", "rules": "g=,o="}

Example 3 (Base: 640, Rules: a+x):
{"base": "640", "rules": "a+x"}

Example 4 (Base: 750, Rules: u=rwx,g=rx,o=):
{"base": "750", "rules": "u=rwx,g=rx,o="}

Example 5 (Base: 000, Rules: ug=rwx,o=r):
{"base": "000", "rules": "ug=rwx,o=r"}
