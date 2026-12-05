---
name: s1139
description: Read a printer transmittal log for a publication master and report delivery method, dispatch date, receipt status, and file and page totals.
---

# Publication Master Transmittal Report (Project 90)

## Output Format

Return one JSON object with exactly these keys, in this order:

{"publication": ..., "printer": ..., "delivery_method": ..., "dispatch_date": ..., "receipt_status": ..., "file_count": ..., "total_pages": ...}

No markdown fences, no prose.

## Steps

1. Find the publication title. Copy it exactly, with its original capitalization.
2. Find the printer name. Copy it exactly, including its suffix such as Co or Ltd.
3. Find the delivery method. Map it to one value:
   - courier: courier, overnight, express carrier
   - ftp: ftp, sftp, file transfer
   - email: email, e-mail, attached
   - mail: mailed, postal, usps
   - hand_delivery: hand delivered, by hand, dropped off
4. Find the dispatch date. Write it as YYYY-MM-DD.
5. Find the receipt status. Map it to one value:
   - received: receipt confirmed, received by printer, signed for
   - pending: awaiting receipt, no confirmation yet
   - failed: bounced, transfer failed, not received
   Note: "pending" holds when the log says no confirmation has come yet, even if the file was sent.
6. List every file in the manifest, in the order given. Count them for file_count.
7. Read each file's page count. Keep every digit. Add them for total_pages.
8. Check: file_count equals the number of listed files; total_pages equals the sum of the per-file pages.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not change the capitalization of the publication or printer name.
- Do not drop digits from page counts. "1,248" becomes 1248.
- Do not map "sent" to received; "sent" alone is pending.
- Do not add files that are not in the manifest.

## Examples

### Example 1
Input: Publication Harbor Quarterly Review sent to Lindqvist Print Co by FTP on 2026-03-04. Confirmation: receipt confirmed. Files: hqr_cover.pdf (2 pages), hqr_body.pdf (1,148 pages).
Output: {"publication": "Harbor Quarterly Review", "printer": "Lindqvist Print Co", "delivery_method": "ftp", "dispatch_date": "2026-03-04", "receipt_status": "received", "file_count": 2, "total_pages": 1150}

### Example 2
Input: Dispatched Marlow Annual by courier to Quillon Press Ltd on 2026-01-19. Status: awaiting receipt. Files: marlow_text.indd (96 pages).
Output: {"publication": "Marlow Annual", "printer": "Quillon Press Ltd", "delivery_method": "courier", "dispatch_date": "2026-01-19", "receipt_status": "pending", "file_count": 1, "total_pages": 96}
