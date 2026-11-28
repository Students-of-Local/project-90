---
name: payment-posting-remittance
description: "Post AR remittance advice against open invoices (ISO 20022 camt.054 + exact cent reconciliation)"
---

# payment-posting-remittance

- **Standard:** ISO 20022 camt.054 (BankToCustomerDebitCreditNotification) + exact cent arithmetic (ISO 20022 camt.054.001 + declared company policy (oldest_first)) — https://www.iso20022.org/iso-20022-message-definitions
- **Certification variant:** `messy`
- **Checker:** `families/payment-posting-remittance/check.py`

## Detector-First Send-Back Contract

Run `families/_detector.py` first. If any required input below is absent, return exact v2 send-back JSON (never abstain):

```json
{"status": "needs_more_data", "missing": ["<field_path>"], "reason": "<short>"}
```

Required inputs:
- `remittance_text`
- `payment_cents`
- `open_invoices`
- `short_pay_reason`

## Model Role

Interpreting unstructured AP remittance emails (partial payments, short-pay deductions, and overpayment instructions) before exact-cent reconciliation.

## Scope

Parse ISO 20022 camt.054 structured remittance snippets or free-form AP remittance emails against an open-invoice ledger, emitting exact-cent invoice postings and unapplied cash. Short-pays without short_pay_reason trigger a needs_more_data send-back. Silent remittances follow the declared company rule 'oldest_first' (reference-checkable, not standard-checkable).
