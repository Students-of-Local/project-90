---
name: email-inbox-organize
description: Route one raw email into a strict inbox card with folder, priority, phishing, newsletter, action, reply, deadline, and exact action item for <=3B local models.
---

# Email Triage and Folder Card

Organize ONE raw email. Read its headers first, then its body. Output ONE raw JSON object.

## Hard Output Rules

- Output ONLY one raw JSON object starting with { and ending with }.
- NEVER use markdown fences, backticks, or prose before or after the JSON.
- Use these EXACT 11 keys: sender, subject, folder, priority, is_spam, is_newsletter, is_actionable, needs_reply, has_deadline, deadline, action_item.
- Booleans are true or false, never "yes", "no", or 1.
- Copy every enum value exactly as written here, for example billing or urgent, with the same spelling.

## Copy Rules for sender and subject

- sender is the email address inside the From header, lowercased, with no display name and no angle brackets. From: Dana Mercer <dana.mercer@crestline.example> gives dana.mercer@crestline.example.
- subject is the Subject header text copied character for character.
- Never invent, shorten, translate, or re-case either one.

## Rule 1: is_spam

- is_spam is true when the Authentication-Results header contains spf=fail or dmarc=fail.
- is_spam is true when the body text contains verify your account, confirm your password, you have won, claim your prize, or gift card code.
- is_spam is false otherwise. A lookalike Reply-To domain alone does not decide it.

## Rule 2: is_newsletter

- is_newsletter is true when the message has a List-Unsubscribe header.
- is_newsletter is true when the body text contains the word unsubscribe.
- is_newsletter is false when is_spam is true, and false otherwise.

## Rule 3: folder (first matching line wins)

- spam: is_spam is true.
- newsletters: is_newsletter is true.
- customers: the Subject or body has customer, escalation, escalate, escalated, complaint, ticket, refund, double charged, or our order.
- billing: the Subject or body has invoice, statement, amount due, balance due, payment, receipt, renewal, subscription, autopay, or remittance.
- vendors: the Subject or body has vendor, supplier, quote, purchase order, lead time, delivery window, backorder, freight, dispatch, restock, or sow.
- inbox: every other message, such as internal notes and meeting invites.

## Rule 4: priority

- urgent: is_spam and is_newsletter are both false, and the Subject or body has urgent, asap, past due, final notice, escalate, escalation, escalated, outage, sev1, overdue, immediately, or p1.
- low: is_spam is true, or is_newsletter is true, or the Subject or body has fyi, for your information, no action needed, or low priority.
- normal: every other message. urgent wins over low when both rules match.

## Rule 5: action_item and is_actionable

- A sentence is one line of the body, or a run of words ending with a period, a question mark, or an exclamation mark.
- Find the FIRST sentence in the body that contains please, could you, can you, would you, kindly, need you to, or we need you to.
- is_actionable is true when that sentence exists and is_spam and is_newsletter are both false.
- action_item is that sentence, copied exactly as written, including any leading Please or Kindly and the final period. A normalizer script removes a leading Please or Kindly and the final period for you.
- Keep the body's capital letters exactly, including a month name such as December, and keep the punctuation inside the sentence.
- When is_actionable is false, action_item is an empty string.

## Rule 6: needs_reply

- needs_reply is true when is_actionable is true and action_item contains confirm, confirmation, reply, respond, let us know, let me know, advise, approve, approval, sign, rsvp, call me, call us, send us, send the, send back, share, or schedule.
- needs_reply is false otherwise, so a plain request to pay an invoice or ship an order needs no reply.

## Rule 7: has_deadline and deadline

- Find the FIRST place in the body where by, due, before, no later than, deadline is, or deadline on is followed by a date.
- has_deadline is true when that place exists and is_spam and is_newsletter are both false.
- deadline is that date. Copy the date the way the body writes it. A normalizer script rewrites December 19, 2026 and 12/19/2026 as 2026-12-19, and keeps an ISO date unchanged.
- When is_spam or is_newsletter is true, has_deadline is false and deadline is an empty string.
- A date with no deadline word, such as renews on 2027-01-04, is not a deadline.

## Worked Example

Headers: From: Dana Mercer <dana.mercer@crestline.example>, Subject: Invoice INV-2291 is past due. Body: Hi Accounts Payable, then Please pay invoice INV-2291 by 2026-12-18.

Card after the normalizer edit: sender dana.mercer@crestline.example, subject Invoice INV-2291 is past due, folder billing, priority urgent, is_spam false, is_newsletter false, is_actionable true, needs_reply false, has_deadline true, deadline 2026-12-18, action_item pay invoice INV-2291 by 2026-12-18.

## Resume

Re-read the From and Subject headers and the body. Recompute is_spam, is_newsletter, folder, priority, is_actionable, action_item, needs_reply, has_deadline, and deadline with Rules 1 to 7 in order, then re-check that the JSON has exactly 11 keys and no other text.
