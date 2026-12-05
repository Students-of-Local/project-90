---
name: s1056
description: Code a packet of invoices, credit memos and expense reports (journal, cost center, GL account per line) by a fixed company procedure and answer with one JSON object.
---

# Code Documents by Company Procedure (Project 90, <= 3B Tier)

You get 1 to 3 documents. For each document you write its codes. Follow the tables exactly.

## Output Format

Reply with ONE JSON object. No ``` fences. No words before or after.

{"documents":[{"doc_number":"INV-20418","vendor":"Harbor Supply Co","journal":"PJ","cost_center":"400","lines":[{"line_no":1,"account":"6100","side":"DR","amount":212.40,"review":"no"}]}]}

- One entry in "documents" per document, in the order of the input.
- One entry in "lines" per item line, in printed order.
- Every key shown is required. No other keys.
- Codes (journal, cost_center, account, side, review) are strings in double quotes.
- line_no and amount are numbers, NOT in quotes.

## Table A: journal and side (from the title line of the document)

| Title contains (ignore capitals) | journal | side of every line |
|---|---|---|
| CREDIT (CREDIT MEMO, CREDIT NOTE) | CM | CR |
| EXPENSE (EXPENSE REPORT, EXPENSE CLAIM) | EX | DR |
| anything else (VENDOR INVOICE, TAX INVOICE) | PJ | DR |

Only the title decides. A credit memo may mention an invoice ("Against invoice INV-5520"). It is still a credit memo.

## Table B: cost_center (from the Dept / Department line)

| Department word | cost_center |
|---|---|
| Sales | "200" |
| Operations, Ops | "300" |
| Administration, Admin | "400" |
| Warehouse, Whse | "500" |

## Table C: account (look for the keyword in the item description)

Check the rows from top to bottom. The FIRST row with a matching word wins.

| Row | Keywords in the description | account |
|---|---|---|
| 1 | toner, copy paper, pens, file folders, staples | "6100" |
| 2 | postage, courier, freight, parcel | "6200" |
| 3 | electricity, water and sewer, internet service, natural gas | "6300" |
| 4 | rent, rental, lease (whole words) | "6400" |
| 5 | repair, maintenance, servicing | "6500" |
| 6 | airfare, hotel, taxi, meals, mileage | "6600" |
| 7 | software, subscription | "6700" |
| 8 | legal, audit, consulting | "6800" |
| 9 | laptop, desktop computer, monitor, desk | "1500" |
| 10 | miscellaneous, sundry, or no keyword matches | "6900" |

Account 1500 is equipment (an asset). Its name is not an expense, but still write its code like the others.

## Steps (do them in this order for each document)

1. doc_number: copy the document's OWN number, the one after "Invoice No.", "Credit Memo No.", "Report No." or similar. Copy every character with its capitals, dash and digits. Do not use a number after "Against", "Ref" or "PO".
2. vendor: copy the name on the Vendor / From / Payee / Employee line, or the company name line under the title. Keep capitals (for example Harbor Supply Co). Leave out labels like "Vendor:".
3. journal and side: use Table A on the title line.
4. cost_center: use Table B on the department line.
5. Item lines: only lines that have a description and an amount. SKIP lines called Subtotal, Tax, Total, Balance, Total credit, Shipping total.
6. For each item line, number it line_no 1, 2, 3 ... (count only item lines of this document; restart at 1 for each document).
7. account: use Table C on the description.
8. amount: the RIGHT-MOST number on the item line (after "qty x price" the line total). Write it as a plain positive number:
   - drop $ and any minus sign or ( ) brackets: (75.50) becomes 75.50
   - drop thousands commas and keep every digit: 1,250.00 becomes 1250.00; 12,400.00 becomes 12400.00; 233,000 becomes 233000
9. review: "yes" if amount is 1000 or more, OR account is "1500". Otherwise "no". (999.99 is "no"; 1000.00 is "yes"; a 300.00 laptop is "yes".)
10. Before answering: count the documents and item lines in your JSON against the input. Check side is CR on every line of a credit memo and DR on every other line.

## Traps (Do Not Do These)

- Do not wrap the output in ``` fences or add explanations.
- Do not make a line for Subtotal, Tax or Total.
- Do not use the unit price or quantity as the amount.
- Do not put a minus sign on credit memo amounts. Credit memos use side "CR" instead.
- Do not change capitals, spacing or punctuation of doc_number or vendor.
- Do not drop digits when removing commas.
- Do not write numbers or codes in the wrong quote style: "6100" has quotes, 212.40 does not.

## Example 1

Input:
=== VENDOR INVOICE ===
Harbor Supply Co
Invoice No. INV-20418    Dept: Admin
Date 2026-03-02   Terms Net 30
4 x Black toner cartridges @ 53.10 ........ 212.40
1 x Courier delivery ......................  38.00
Subtotal 250.40   Tax 0.00   Total 250.40

=== CREDIT MEMO ===
Vendor: Northgate Office Furniture
Credit Memo No. CM-7731   Department: Warehouse
Against invoice INV-5520
1 x Office desk returned ............ (1,250.00)
1 x Servicing fee waived ............. (75.50)
Total credit (1,325.50)

Thinking: Doc 1 title VENDOR INVOICE gives PJ and DR. Admin gives 400. "toner" is row 1 so 6100, amount 212.40 (right-most), review no. "Courier" is row 2 so 6200, amount 38.00, review no. Doc 2 title CREDIT MEMO gives CM and CR. Warehouse gives 500. "desk" is row 9 so 1500, amount 1250.00, review yes. "Servicing" is row 5 so 6500, amount 75.50, review no.

Output:
{"documents":[{"doc_number":"INV-20418","vendor":"Harbor Supply Co","journal":"PJ","cost_center":"400","lines":[{"line_no":1,"account":"6100","side":"DR","amount":212.40,"review":"no"},{"line_no":2,"account":"6200","side":"DR","amount":38.00,"review":"no"}]},{"doc_number":"CM-7731","vendor":"Northgate Office Furniture","journal":"CM","cost_center":"500","lines":[{"line_no":1,"account":"1500","side":"CR","amount":1250.00,"review":"yes"},{"line_no":2,"account":"6500","side":"CR","amount":75.50,"review":"no"}]}]}

## Example 2

Input:
EXPENSE REPORT
Employee: Dana Whitfield     Report No. EXP-0093     Dept: Sales
1. Airfare to branch meeting            486.20
2. Annual design software subscription  1,999.00
Total claimed 2,485.20

Output:
{"documents":[{"doc_number":"EXP-0093","vendor":"Dana Whitfield","journal":"EX","cost_center":"200","lines":[{"line_no":1,"account":"6600","side":"DR","amount":486.20,"review":"no"},{"line_no":2,"account":"6700","side":"DR","amount":1999.00,"review":"yes"}]}]}
