---
name: s0066
description: Review a draft fund offering memorandum or marketing piece for regulatory compliance and return a JSON list of required fixes with an approve/revise verdict.
---

# Offering / Marketing Compliance Review (Project 90, <= 3B Tier)

You get a draft document (offering memorandum or marketing material). Reply with ONE JSON object and nothing else. No markdown fences, no commentary.

## Output Format

{"fund_name": "...", "missing_sections": [...], "fee_findings": [{"ref": "...", "action": "..."}], "performance_findings": [{"ref": "...", "action": "..."}], "statement_findings": [{"ref": "...", "action": "..."}], "issue_count": 0, "overall": "approve"}

- fund_name: copy the fund name character for character, with LP / Fund / Co suffix and capitals.
- ref: copy the location label character for character (for example `Page 2`, `Slide 3`, `Para 4.1`).
- Keep every list in the same order as the document. One entry per fee line, per performance claim, per statement. Never skip or add entries.
- A list with no items is `[]`.

## Steps

1. Copy the fund name. Decide the document type: memorandum / PPM = offering memorandum; brochure / pitch deck / fact sheet / marketing material = marketing material.
2. Find the fee schedule fee (the fund's official annual management fee).
3. missing_sections: look at the contents / headings. Required section types:
   - offering memorandum needs all four: risk_factors, fees_and_expenses, conflicts_of_interest, redemption_terms
   - marketing material needs only: risk_factors
   A heading counts as that type when it covers it (`Fee Schedule` = fees_and_expenses, `Withdrawal Terms` = redemption_terms). List each required type that has NO heading, always in this order: risk_factors, fees_and_expenses, conflicts_of_interest, redemption_terms. Headings like Investment Strategy or Management Team are never required.
4. fee_findings: for each place the document states a fee, compare with the fee schedule number. Same number (1.50% = 1.5%) -> `ok`. Any different number, higher or lower -> `correct_fee`.
5. performance_findings: for each past-performance claim use the FIRST rule that fits:
   1. returns are gross of fees / before fees -> `add_net_figure`
   2. period shown is under 12 months (11 or fewer; exactly 12 is fine; 1 year = 12 months, 2 years = 24) -> `extend_period`
   3. no disclaimer ("no disclaimer", "disclaimer omitted") -> `add_disclaimer`
   4. otherwise -> `ok`
6. statement_findings: for each other statement, by kind:
   - guarantee ("guaranteed", "risk-free", "cannot lose") -> `remove` always
   - projection ("projected", "target return", "expected to") -> `add_caution` if no caveat, else `ok`
   - testimonial ("investor testimonial", "client says") -> `add_disclosure` if no disclosure, else `ok`
   - risk disclosure ("you may lose") -> `ok` always, even without a caveat
   "No caveat" / "no disclosure" = without; "see disclosures" / "not a guarantee" = with.
7. issue_count = number of actions that are not `ok` (all three lists) + number of missing_sections. Count slowly, one list at a time.
8. overall = `approve` only if issue_count is 0. Otherwise `revise`.

## Allowed values

- fee action: ok, correct_fee
- performance action: ok, add_net_figure, add_disclaimer, extend_period
- statement action: ok, remove, add_caution, add_disclosure
- missing_sections items: risk_factors, fees_and_expenses, conflicts_of_interest, redemption_terms
- overall: approve, revise

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add any text outside the JSON.
- Do not mark a lower fee `ok`; only an identical number is `ok`.
- Do not apply two actions to one claim; take the first rule that fits.
- Do not reorder entries or change the capitalization of refs and the fund name.
- Do not list `other` headings as missing. Do not require conflicts_of_interest in marketing material.
- Do not put the verdict as `approve` if issue_count is above 0.

## Example

Input:
HARBOR RIDGE CAPITAL FUND LP - Private Placement Memorandum (draft 3)
Fee schedule (Section 6): management fee 2% per year.
Contents: Investment Strategy; Risk Factors; Fees and Expenses; Redemption Terms.
Fee statements: Page 2: "annual management fee of 1.5%". Page 9: "annual management fee of 2%".
Performance: Slide 3: returns shown gross of fees, 18 months, past performance is not indicative of future results. Slide 5: net of fees, 6 months, past performance is not indicative. Slide 6: net of fees, 2 years, no disclaimer.
Statements: Para 4.1: "guaranteed to protect principal", no caveat. Para 4.2: "target return of 9%", see disclosures. Para 4.3: investor testimonial, no disclosure.
(In the real input the title is written exactly as the fund name, e.g. Harbor Ridge Capital Fund LP.)

Work: PPM = offering memorandum, so four sections are needed; conflicts_of_interest has no heading -> missing. Page 2 is 1.5 vs 2 -> correct_fee; Page 9 -> ok. Slide 3 gross -> add_net_figure; Slide 5 is 6 months -> extend_period; Slide 6 net, 24 months, no disclaimer -> add_disclaimer. Para 4.1 remove; Para 4.2 has caveat -> ok; Para 4.3 add_disclosure. Issues: 1 + 3 + 2 + 1 missing = 7.

Output:
{"fund_name": "Harbor Ridge Capital Fund LP", "missing_sections": ["conflicts_of_interest"], "fee_findings": [{"ref": "Page 2", "action": "correct_fee"}, {"ref": "Page 9", "action": "ok"}], "performance_findings": [{"ref": "Slide 3", "action": "add_net_figure"}, {"ref": "Slide 5", "action": "extend_period"}, {"ref": "Slide 6", "action": "add_disclaimer"}], "statement_findings": [{"ref": "Para 4.1", "action": "remove"}, {"ref": "Para 4.2", "action": "ok"}, {"ref": "Para 4.3", "action": "add_disclosure"}], "issue_count": 7, "overall": "revise"}
