---
name: s0537
description: Compute allele frequencies, odds ratio with 95% CI, and chi-square association test from genotype counts in case and control cohorts.
---

# Genetic Association Statistical Model (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order, and nothing else. No markdown fences.

{"variant_id": "<id>", "minor_allele_freq_cases": <number>, "minor_allele_freq_controls": <number>, "odds_ratio": <number>, "ci_lower": <number>, "ci_upper": <number>, "chi_square": <number>, "significant_at_0_05": "yes" or "no"}

## Steps

1. Copy the variant identifier exactly, with original capitalization.
2. Read the six genotype counts: case hom_ref, case het, case hom_alt, control hom_ref, control het, control hom_alt.
3. Case alt allele count A = 2*case_hom_alt + case_het. Case total alleles N_case = 2*(case_hom_ref + case_het + case_hom_alt).
4. Control alt allele count B = 2*control_hom_alt + control_het. Control total alleles N_ctrl = 2*(control_hom_ref + control_het + control_hom_alt).
5. minor_allele_freq_cases = A / N_case. minor_allele_freq_controls = B / N_ctrl. Round to 4 decimals.
6. Build the 2x2 table: a = A, b = N_case - A, c = B, d = N_ctrl - B.
7. odds_ratio = (a*d)/(b*c). Round to 4 decimals.
8. SE = sqrt(1/a + 1/b + 1/c + 1/d). ci_lower = exp(ln(OR) - 1.96*SE), ci_upper = exp(ln(OR) + 1.96*SE). Round to 4 decimals.
9. chi_square = N*(a*d - b*c)^2 / ((a+b)*(c+d)*(a+c)*(b+d)) where N = a+b+c+d. Round to 4 decimals.
10. significant_at_0_05 is "yes" only when the chi-square p-value (1 degree of freedom) is below 0.05, i.e. chi_square > 3.8415; otherwise "no". This is a strict comparison: a chi_square equal to 3.8415 is "no".
11. Keep every digit when reading counts. Do not treat commas as decimal points.

## Traps (Do Not Do These)

- Do not use genotype counts directly as allele counts; heterozygotes contribute one alt allele and homozygotes alt contribute two.
- Do not wrap output in fences or add prose.
- Do not change the case of the variant identifier.
- Do not call significance from the odds ratio; use the chi-square threshold.

## Example

Input facts: variant rs4821001; case 120 / 60 / 20; control 150 / 40 / 10.
Case alt A = 2*20+60 = 100; N_case = 2*200 = 400; MAF = 0.25.
Control alt B = 2*10+40 = 60; N_ctrl = 2*200 = 400; MAF = 0.15.
Output: {"variant_id": "rs4821001", "minor_allele_freq_cases": 0.25, "minor_allele_freq_controls": 0.15, "odds_ratio": 1.8889, "ci_lower": 1.2, "ci_upper": 2.97, "chi_square": 10.0, "significant_at_0_05": "yes"}
