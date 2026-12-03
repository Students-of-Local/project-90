---
name: s1152
description: Compile a new-account intake record into a data-entry record and list the related forms or documents to file.
---

# New Accounts Clerk Entry and Filing (Project 90, <= 3B Tier)

## Output Format

Return one JSON object with exactly two keys, `entry_record` and `files`. No fences, no prose.

```
{"entry_record": {"account_holder": "...", "account_type": "...", "account_number": "...", "opened_on": "YYYY-MM-DD", "branch": "..."}, "files": [{"name": "...", "kind": "form" or "document"}]}
```

## Steps

1. Find the account holder name. Copy it exactly, with original capitalization, no titles.
2. Find the account type. Use `checking`, `savings`, or `money_market`. `money market` maps to `money_market`.
3. Find the account number. Copy the digits only.
4. Find the opening date. Write it as `YYYY-MM-DD`.
5. Find the branch name. Copy it exactly, without the word Branch.
6. List every related form or document in the order given. Mark a name containing `form` as `form`; mark a name containing `document`, `disclosure`, or `agreement` as `document`.
7. Check that the JSON is valid and has no keys beyond the schema.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not drop, merge, or reorder documents.
- Do not change capitalization of names or branches.
- Do not invent a document number or any value not in the input.

## Examples

### Example 1
Input: Intake for Mara Lindqvist, savings account 400318 opened 2026-03-14 at Harbor Supply Co. Items to file: Signature card (form), Privacy disclosure (document).
Output:
{"entry_record": {"account_holder": "Mara Lindqvist", "account_type": "savings", "account_number": "400318", "opened_on": "2026-03-14", "branch": "Harbor Supply Co"}, "files": [{"name": "Signature card", "kind": "form"}, {"name": "Privacy disclosure", "kind": "document"}]}
