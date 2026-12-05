---
name: s0537
description: Compute allele frequencies and a Hardy-Weinberg chi-square test from one-locus genotype counts.
---

# Hardy-Weinberg Statistical Model (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"locus": "<locus name exactly as written>", "allele_a_frequency": <number>, "allele_b_frequency": <number>, "chi_square": <number>, "degrees_of_freedom": <integer>, "equilibrium_rejected": "yes" or "no"}

No markdown fences. No extra prose.

## Steps

1. Copy the locus name exactly, with its original capitalization and spacing.
2. Read aa_count, ab_count and bb_count as whole numbers. Remove commas but keep every digit.
3. Let N = aa + ab + bb.
4. allele_a_frequency = (2*aa + ab) / (2*N).
5. allele_b_frequency = 1 - allele_a_frequency.
6. Expected counts: exp_AA = N * p^2, exp_AB = 2*N*p*q, exp_BB = N * q^2.
7. chi_square = sum of (observed - expected)^2 / expected over the three genotypes.
8. degrees_of_freedom = 1.
9. equilibrium_rejected = "yes" if chi_square > 3.841, otherwise "no". A value equal to 3.841 is "no".

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not put the chi-square critical value in the output.
- Do not swap the allele frequencies.
- Keep every digit when removing thousands separators.

## Examples

### Example 1
Input: locus Quillon Locus L7, AA 120, AB 60, BB 20.
Output:
{"locus": "Quillon Locus L7", "allele_a_frequency": 0.6, "allele_b_frequency": 0.4, "chi_square": 0.0, "degrees_of_freedom": 1, "equilibrium_rejected": "no"}
