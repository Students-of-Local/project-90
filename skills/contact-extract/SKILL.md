---
name: contact-extract
description: Extract the primary sender from messy email threads and text signatures into 6-key JSON that renders into normalized JSON and vCard 3.0 on <=3B local models.
---

# Contact Signature Extraction (Project 90, <= 3B Tier)

Extract the primary sender's contact details into ONE raw JSON object.

## Hard Output Rules (CRITICAL)

- Output ONLY one compact single-line raw JSON object starting with { and ending with }.
- NEVER output backticks, markdown fences, inline doubts, or prose.
- Use these EXACT 6 keys: name, role, company, email, phone, url.
- Use null (never "" or "N/A") when any optional field is missing.
- NEVER copy an email address domain (such as name@foo.art -> foo.art) into company or url.
- A deterministic script normalizes your fields and builds the vCard 3.0 output.

## Step 1: Find the Primary Sender (Ignore Distractors)

1. Extract ONLY the primary sender or signer of the main/newest message (from the top From: header and the sign-off block ABOVE any forwarded or quoted divider).
2. NEVER pick the recipient in To:, Cc:, Hi ..., or Dear ... lines.
3. NEVER pick anyone below "Forwarded Email", "Forwarded message", "Original Message", "Begin forwarded message", or "On ... wrote:".
4. NEVER pick signature tool or device badges ("Sent via ...", "Get Outlook for ...").

## Step 2: Field Rules

1. name (required string):
   - Full person name in First Last order.
   - Omit honorific prefixes (Dr., Mr., Mrs., Ms., Prof.) and credential suffixes (PhD, MD, PMP, CPA, PE, Esq.).
2. role (string or null):
   - Copy ONLY the job title (example: "Operations Director"). Do NOT include the company name inside role. If there is only a company/studio/agency line under the name with no job title, set role to null.
3. company (string or null):
   - Copy the sender's organization name verbatim from the signature (including Studio/Labs/LLP/Inc/Group lines). Use null if absent.
4. email (string or null):
   - Copy the sender's email address (strip any mailto: or <> wrapper). Use null if absent.
5. phone (string or null):
   - Priority order: Direct / Dir / Cell / Mobile / M: > Office / Work / Tel / T: > Main / Switchboard. (Always prefer M: over T:!)
   - NEVER pick a Fax / F: number. If only a Fax number exists, output null.
   - Keep any extension on the chosen number (example: x304 or ext. 88).
6. url (string or null):
   - Pick the sender's company website, personal homepage, or LinkedIn profile URL.
   - NEVER pick unsubscribe, opt-out, privacy policy, tracking, or Zoom/Teams/Meet join links.
   - Do NOT turn an email domain into a URL if no web URL is printed.

## Examples (Raw JSON only, NO backticks)

Example 1 Input:
To: Ben Park <bpark@clientco.com>
Hi Ben, attached are the updated delivery slots for Tuesday.

Best,
Hannah Morales | Operations Director | Redwood Logistics
Direct: (415) 555-0111 | Fax: (415) 555-0190
hannah.morales@redwoodlogistics.net | redwoodlogistics.net
CONFIDENTIALITY: Intended solely for the named addressee.

Example 1 Output:
{"name": "Hannah Morales", "role": "Operations Director", "company": "Redwood Logistics", "email": "hannah.morales@redwoodlogistics.net", "phone": "(415) 555-0111", "url": "redwoodlogistics.net"}

Example 2 Input:
Please see the lab notes below.

--
Dr. Victor K. Osei, PhD
Principal Chemist, Solstice Labs
Office: (312) 555-0122 ext. 304
v.osei@solsticelabs.org

---------- Forwarded message ---------
From: Priya Nair <pnair@biopartner.com>
Priya Nair | Quality Lead | +1-312-555-0180

Example 2 Output:
{"name": "Victor K. Osei", "role": "Principal Chemist", "company": "Solstice Labs", "email": "v.osei@solsticelabs.org", "phone": "(312) 555-0122 ext. 304", "url": null}

Example 3 Input:
Happy to review the draft next week.

Claire Beaumont
Account Partner
E: claire@beaumontadvisory.co.uk
Tel: +44 20 7946 0118
Linkedin.com/in/ClaireBeaumont
Sent via SigCraft
To opt out, visit https://mailer.example.org/unsubscribe

Example 3 Output:
{"name": "Claire Beaumont", "role": "Account Partner", "company": null, "email": "claire@beaumontadvisory.co.uk", "phone": "+44 20 7946 0118", "url": "Linkedin.com/in/ClaireBeaumont"}

Example 4 Input:
Got the revised files, thank you.

Benny Morales
Cobalt Architecture
benny@cobaltarch.example
Privacy Policy: https://cobaltarch.example/privacy

Example 4 Output:
{"name": "Benny Morales", "role": null, "company": "Cobalt Architecture", "email": "benny@cobaltarch.example", "phone": null, "url": null}
