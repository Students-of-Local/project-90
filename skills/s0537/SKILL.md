---
name: s0537
description: Compute an allelic odds ratio with a 95% confidence interval from case and control genotype counts, and test Hardy-Weinberg equilibrium in one group.
---

# Genetic Association Model Summary (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"study": "<study name>", "allelic_odds_ratio": <number>, "ci_low": <number>, "ci_high": <number>, "hwe_p_value_within_limit": "yes" or "no"}

No markdown fences. No prose outside the JSON.

## Steps

1. Copy the study name exactly, with its original capitalization (for example `Harbor Valley Cohort`).
2. Read the case and control genotype counts AA, Aa, aa.
3. Count alleles: A allele count = 2*AA + Aa; a allele count = 2*aa + Aa, for each group.
4. Allelic odds ratio = (case A * control a) / (case a * control A).
5. Standard error of log(OR) = sqrt(1/caseA + 1/casea + 1/controlA + 1/controla). 95% CI = exp(log(OR) +/- 1.96*SE).
6. Hardy-Weinberg test in the group named by hwe_group: expected AA = n*p^2, Aa = 2*n*p*q, aa = n*q^2, where p = A frequency. Compute the chi-square statistic with 1 degree of freedom. The p-value is within limit ONLY when the chi-square statistic is less than 3.841 (the 0.05 critical value). Equal to 3.841 is not within limit. Write "yes" for within limit, "no" otherwise.
7. Round the odds ratio and interval bounds to 3 decimal places.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not swap case and control counts.
- "within limit" here means the chi-square statistic is strictly below 3.841, not the everyday meaning of "within a range".
- Do not drop or reformat the study name.

## Examples

### Example 1
Input: study Harbor Valley Cohort; cases AA 120, Aa 210, aa 90; controls AA 150, Aa 200, aa 70; hwe_group controls.
Output:
{"study": "Harbor Valley Cohort", "allelic_odds_ratio": 0.838, "ci_low": 0.671, "ci_high": 1.047, "hwe_p_value_within_limit": "yes"}
