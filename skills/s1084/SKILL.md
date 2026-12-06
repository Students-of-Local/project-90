---
name: s1084
description: Compose, type, and prepare mailing for customer statements and correspondence regarding discrepancies and unpaid items.
---

# Teller Correspondence and Statement Preparation (Project 90, <= 3B Tier)

## Output Format
Return exactly one raw JSON object matching this skeleton, without markdown code fences:
{
  "customer_name": "<exact customer name>",
  "account_number": "<exact account number>",
  "statement_date": "YYYY-MM-DD",
  "issue_type": "<discrepancy | outstanding_unpaid>",
  "correspondence_type": "<statement_notice | formal_demand | reconciliation_letter>",
  "mailing_method": "<certified_mail | standard_first_class>",
  "statement_balance": 0.00,
  "unpaid_or_discrepant_amount": 0.00,
  "adjusted_balance": 0.00,
  "action_deadline": "YYYY-MM-DD"
}

## Rules
1. Copy `customer_name`, `account_number`, and `statement_date` character for character from input.
2. Determine `issue_type`:
   - `discrepancy`: ledger vs recorded mismatch, deposit difference, posted error.
   - `outstanding_unpaid`: unpaid overdraft, returned check/NSF item, uncollected fee.
3. Determine `correspondence_type`:
   - If `issue_type` is `discrepancy`: `reconciliation_letter`.
   - If `issue_type` is `outstanding_unpaid` and `unpaid_or_discrepant_amount` > 500.00: `formal_demand`.
   - If `issue_type` is `outstanding_unpaid` and `unpaid_or_discrepant_amount` <= 500.00: `statement_notice`.
4. Determine `mailing_method`:
   - If `correspondence_type` is `formal_demand`: `certified_mail`.
   - Otherwise: `standard_first_class`.
5. Compute `adjusted_balance`:
   - For `discrepancy`: `statement_balance - unpaid_or_discrepant_amount` (round to 2 decimals).
   - For `outstanding_unpaid`: `statement_balance + unpaid_or_discrepant_amount` (round to 2 decimals).
6. Compute `action_deadline`:
   - Add notice days from input to `statement_date` (format YYYY-MM-DD).

## Traps
- Do not wrap JSON in ``` fences or include conversational commentary.
- Copy names and numbers exactly; do not drop leading zeroes or change casing.

## Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer):
Input:
Customer Name: Pineview Logistics LLC
Account Number: ACCT-90184
Statement Date: 2026-04-10
Issue Description: Unpaid returned check charges totaling 750.00 on ledger balance 1250.00
Days to Respond: 15

Output:
{"customer_name":"Pineview Logistics LLC","account_number":"ACCT-90184","statement_date":"2026-04-10","issue_type":"outstanding_unpaid","correspondence_type":"formal_demand","mailing_method":"certified_mail","statement_balance":1250.0,"unpaid_or_discrepant_amount":750.0,"adjusted_balance":2000.0,"action_deadline":"2026-04-25"}
