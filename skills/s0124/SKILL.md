---
name: s0124
description: Examine a taxpayer ledger excerpt and decide whether the accounting method and each entry's treatment comply with the rules; reply with one JSON object.
---

# Accounting Method Compliance Review (Project 90, <= 3B Tier)

You are a tax examiner. You get a ledger excerpt. You output ONE JSON object. No ``` fences, no extra words.

## Output Format

{
  "taxpayer": "<name copied exactly>",
  "method_elected": "cash" or "accrual",
  "method_permitted": "permitted" or "not_permitted",
  "entries": [
    {"description": "<copied exactly>", "item_type": "...", "treatment": "...", "decision": "compliant" or "exception"}
  ],
  "exception_count": 0,
  "conclusion": "no_change" or "adjust_entries" or "change_method"
}

One object in "entries" per ledger entry, in the same order as the input. Never skip or reorder.

## Words to enum values (use ONLY these values, lowercase, underscores)

method_elected:
- cash: "cash method", "cash receipts and disbursements method"
- accrual: "accrual method", "accrual basis"

item_type:
- sales_revenue: "sales revenue", "revenue"
- operating_expense: "operating expense", "expense account"
- equipment_purchase: "equipment purchase", "fixed asset purchase"
- bad_debt: "bad debt", "uncollectible account"

treatment:
- recognized_when_earned: "recognized when earned", "recognized at invoice date"
- recognized_when_received: "recognized when received", "recognized at collection"
- deducted_when_incurred: "deducted when incurred", "deducted at invoice date"
- deducted_when_paid: "deducted when paid", "deducted at payment"
- capitalized_and_depreciated: "capitalized and depreciated", "capitalized"
- expensed_immediately: "expensed immediately", "fully expensed in year of purchase"
- direct_write_off: "direct write-off", "specific charge-off"
- reserve_method: "reserve method", "allowance for doubtful accounts"

Entity (only used for Step 3): "C corporation" or "Form 1120 filer" = C corporation. Anything else (S corporation, sole proprietor) is NOT a C corporation.

## Steps

1. Copy the taxpayer name character for character (keep capital letters, e.g. `Harbor Supply Co`). Put it in "taxpayer".
2. Find the method on file. Write it in "method_elected" (cash or accrual).
3. Decide "method_permitted". It is "not_permitted" ONLY when ALL THREE are true:
   - the entity is a C corporation,
   - method_elected is cash,
   - average annual gross receipts are MORE than 30000000 (thirty million; exactly 30000000 is NOT more).
   Otherwise it is "permitted". Remove commas from receipts before comparing: `41,250,000` = 41250000 = 8 digits, bigger than 30000000. `920,000` = 920000, smaller.
4. For each ledger entry, copy its description exactly, then write its item_type and treatment using the word lists above. Then set "decision" with this rule table (use the method_elected from Step 2):
   - sales_revenue: compliant ONLY if (accrual and recognized_when_earned) or (cash and recognized_when_received). Else exception.
   - operating_expense: compliant ONLY if (accrual and deducted_when_incurred) or (cash and deducted_when_paid). Else exception.
   - equipment_purchase: compliant if capitalized_and_depreciated. Also compliant if expensed_immediately AND amount is 2500 or less (2500 itself is compliant; 2501 is exception). Any other treatment is exception.
   - bad_debt: compliant ONLY if direct_write_off. reserve_method is exception. Any other treatment is exception.
   Any type/treatment pair not named as compliant above is "exception". The amount matters only for equipment_purchase; remove commas first (`18,500` = 18500).
5. "exception_count" = how many entries have decision "exception" (a whole number, not text).
6. "conclusion":
   - method_permitted is "not_permitted" -> "change_method" (even if exception_count is 0)
   - else exception_count is 0 -> "no_change"
   - else -> "adjust_entries"
7. Re-read: entries count equals ledger lines, every enum is from the lists, JSON is valid.

## Traps (Do Not Do These)

- "compliant" here means only the rule in Step 4 holds. Do not judge by everyday sense.
- Do not call a method not_permitted for an S corporation or sole proprietor, or for an accrual method.
- Do not use the amount for anything except the equipment 2500 test and (never) the receipts test.
- Do not change names: `Dock lease payment` stays `Dock lease payment`.
- Do not wrap in ``` fences. Do not add keys. Numbers are plain digits.

## Example 1

Input:
Taxpayer: Harbor Supply Co
Entity: C corporation (Form 1120 filer)
Average annual gross receipts, prior 3 years: $41,250,000
Method on file: cash method
Ledger:
1. Customer invoices | revenue | recognized when received | $180,000
2. Dock lease payment | operating expense | deducted when paid | $4,200
3. Forklift | equipment purchase | expensed immediately | $18,500

Output:
{
  "taxpayer": "Harbor Supply Co",
  "method_elected": "cash",
  "method_permitted": "not_permitted",
  "entries": [
    {"description": "Customer invoices", "item_type": "sales_revenue", "treatment": "recognized_when_received", "decision": "compliant"},
    {"description": "Dock lease payment", "item_type": "operating_expense", "treatment": "deducted_when_paid", "decision": "compliant"},
    {"description": "Forklift", "item_type": "equipment_purchase", "treatment": "expensed_immediately", "decision": "exception"}
  ],
  "exception_count": 1,
  "conclusion": "change_method"
}

(Not permitted: C corporation + cash + 41250000 is more than 30000000. Forklift 18500 is more than 2500, so exception.)

## Example 2

Input:
Taxpayer: Pine Ridge Bakery
Entity: sole proprietor (Schedule C filer)
Average annual gross receipts, prior 3 years: $920,000
Method on file: accrual basis
Ledger:
1. Wholesale orders | sales revenue | recognized at collection | $64,000
2. Flour supplier bills | operating expense | deducted at invoice date | $9,100
3. Label printer | fixed asset purchase | fully expensed in year of purchase | $2,500
4. Past-due cafe account | bad debt | allowance for doubtful accounts | $1,300

Output:
{
  "taxpayer": "Pine Ridge Bakery",
  "method_elected": "accrual",
  "method_permitted": "permitted",
  "entries": [
    {"description": "Wholesale orders", "item_type": "sales_revenue", "treatment": "recognized_when_received", "decision": "exception"},
    {"description": "Flour supplier bills", "item_type": "operating_expense", "treatment": "deducted_when_incurred", "decision": "compliant"},
    {"description": "Label printer", "item_type": "equipment_purchase", "treatment": "expensed_immediately", "decision": "compliant"},
    {"description": "Past-due cafe account", "item_type": "bad_debt", "treatment": "reserve_method", "decision": "exception"}
  ],
  "exception_count": 2,
  "conclusion": "adjust_entries"
}
