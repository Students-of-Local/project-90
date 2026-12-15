# U.S. individual tax filing

These are open tasks in the [finance registry](../registry/domains/finance-accounting.json).
An estimate, a completed worksheet or a passing benchmark alone cannot establish
that a return is ready to sign. Start with U.S. federal, state and local obligations.
Include other authorities whenever the facts require them. An unsupported obligation
blocks the whole packet.

## Acceptance criteria

1. **Identify the authorities.** `us-tax-jurisdiction-timeline` must resolve where
   the taxpayer lived, worked, owned property and earned income throughout the
   period. Ask for missing dates, residency facts and relevant transactions.
   A ZIP code alone cannot settle a boundary. Test a midyear move, a remote
   worker, overlapping districts and two households sharing a postal code.
2. **Retrieve the law for that period.** `us-tax-authority-rule-refresh` must
   fetch the applicable code, regulations, instructions, tables, formulas,
   forms and corrections from each issuing authority. Retain the source URL,
   section or line, revision, effective period, retrieval time and content hash.
   Use dated snapshots for reproducible tests. Before release, check the live
   sources again and recompute every affected line if a rule changes. Block on
   unavailable, conflicting, stale or draft material. Test a retroactive
   correction and a prior-year return filed after a new table takes effect.
3. **Account for every obligation.** `us-tax-individual-obligations` must
   enumerate required filings, payments, notices and informational reports,
   including obligations outside the annual income tax return. For each
   authority and tax, preserve the triggering facts, rule, decision and due
   dates. Distinguish tax already collected, tax payable separately, no
   liability and unresolved facts. Test a zero balance with a required return.
4. **Compute and reconcile.** Reuse the existing intake, Form 1040, Schedule C
   and SE, state, local EIT/LST and installment tasks where applicable.
   `us-tax-multijurisdiction-allocation` must trace every allocation, exclusion
   and credit across returns. `us-tax-liability-line-replay` must independently
   reproduce every amount from source facts using the prescribed table or
   worksheet and rounding rule. Test a bracket boundary, a corrected wage
   statement, split withholding and a credit claimed twice. Disallow estimates,
   substitute rates and unexplained differences of any size.
5. **Produce the filing documents.** `us-tax-official-form-assembly` must
   populate the final revision of each required return, schedule, attachment
   and voucher for the permitted filing method. Read back the rendered fields
   and reconcile them with the verified lines. Test a missing attachment, a
   truncated identifier, a wrong-year form and a changed refund destination.
6. **Check the whole packet.** `us-tax-signature-ready-packet` must compare
   the documents to an independently derived obligation list. Remove one
   required local return from an otherwise correct packet and require rejection.
   A complete packet identifies every signer, signing location, delivery
   method, destination, deadline and any separate payment instructions.
   Leave signatures, signing dates and authorizations blank. Never file,
   authorize a debit or make a payment.

Return `needs_more_data` with the exact missing items when facts or elections
are unresolved. Report unsupported coverage and failed checks explicitly.
Only release a packet when all preparation is complete and the authorized
filers can review, date, sign and submit it without filling in missing details.
Use synthetic taxpayer data in tests. Keep personal records out of prompts
sent to external services, logs, fixtures, evidence and the public catalog.

## Official starting points for test authors

- The IRS publishes [Form 1040 updates](https://www.irs.gov/forms-pubs/about-form-1040),
  [prior-year forms](https://www.irs.gov/forms-pubs/prior-year) and
  [tax tables](https://www.irs.gov/publications/p1040). Its
  [draft forms page](https://www.irs.gov/draft-tax-forms) explains why draft
  material cannot support a final return.
- [New York's nonresident filing rules](https://www.tax.ny.gov/pit/file/nonresidents.htm)
  illustrate why income sources matter alongside the home address.
  [Pennsylvania's local tax lookup](https://dced.pa.gov/local-government/local-income-tax-information/psd-codes-and-eit-rates/)
  illustrates the need for local subdivision codes and work addresses.
- Use the [IRS signing guidance](https://www.irs.gov/faqs/irs-procedures/signing-the-return)
  and each authority's filing instructions to identify the required signers.
