#!/usr/bin/env python3
'''Blind validation cases for a customer-service change check.'''

import argparse
import hashlib
import json
import datetime

SAMPLE_NO = 1089

FIRSTS = (
    'Mara', 'Owen', 'Priya', 'Caleb', 'Nora', 'Felix', 'Helen', 'Jonas',
    'Ruth', 'Ivan', 'Leah', 'Marco', 'Tess', 'Adam', 'Willa', 'Hugo',
    'Nina', 'Paul', 'Edith', 'Carl',
)
LASTS = (
    'Ellison', 'Brooks', 'Okonkwo', 'Petrov', 'Lang', 'Duarte', 'Shah',
    'Keller', 'Ito', 'March', 'Nguyen', 'Hale', 'Ortega', 'Briggs',
    'Costa', 'Walsh', 'Berg', 'Cho', 'Adler', 'Quinn',
)
CATS = (
    'billing',
    'delivery',
    'product_defect',
    'account_access',
    'other',
)
CUES = {
    'billing': ('invoice', 'charge', 'refund'),
    'delivery': ('shipment', 'late', 'tracking'),
    'product_defect': ('broken', 'defective', 'faulty'),
    'account_access': ('login', 'password', 'locked'),
    'other': ('general',),
}
PHRASES = {
    'invoice': 'an extra invoice for the same renewal month',
    'charge': 'a card charge that posted again on the statement',
    'refund': 'a refund that accounting still has not finished',
    'shipment': 'a shipment that never reached the loading dock',
    'late': 'an order that arrived late against the promised window',
    'tracking': 'a parcel whose tracking has not moved since pickup',
    'broken': 'a mixer that was broken when the carton was opened',
    'defective': 'a heater the customer calls defective',
    'faulty': 'a thermostat the bench tagged faulty',
    'login': 'a login that fails on the account page',
    'password': 'a password reset that loops back to the same screen',
    'locked': 'a profile that stayed locked after repeated attempts',
    'general': 'a general question about weekend store hours',
}
PREFIXES = ('CS', 'SR', 'HK', 'RM', 'QA', 'LN', 'PF', 'WD', 'BV', 'JT')

TEMPLATES = (
'''HARBOR LANE SUPPORT
Problem resolution packet

Case {case_id}
Member name: {customer_name}
Opened {opened_date}

The customer contacted the office about {problem}. The problem stayed on the recovery board until the change register was filled in.
This packet is what the representative reviews when deciding whether the problem was actually resolved.
Review use: check the register to ensure the changes made are those that resolve this customer problem.

Changes required to resolve the problem: {changes_required}
Changes applied on the file: {changes_applied}
Days from opening to resolution: {resolved_on_time_days}
Follow-up check scheduled {follow_up_offset_days} days after resolution.''',
'''WEST ORCHARD MEMBER DESK
Night diary, member care

The night lead leaves this diary for the representative who checks the case in the morning.
Follow-up booked {follow_up_offset_days} days after resolution.
Caller {customer_name} reported {problem}.
The customer problem is still the reason this file waits for review.
Completed changes written in the diary: {changes_applied}
Changes the problem lists as required: {changes_required}
Open date {opened_date}
Resolution came {resolved_on_time_days} days from that open date.
Diary file {case_id}''',
'''LOW BRIDGE PARTS COUNTER
Corrective action ledger

Case | Opened | Required changes | Applied changes
{case_id} | {opened_date} | {changes_required} | {changes_applied}

Customer | Problem
{customer_name} | {problem}

Resolution days | Follow-up days
{resolved_on_time_days} | {follow_up_offset_days}

Counter staff file this ledger with the case so the change list can be reviewed against the customer problem.''',
'''COLD SPRING CARE DESK
Customer letter clipped to the office tally

The letter stays with the tally the representative checks before the file can close.
From {customer_name}: I am writing because of {problem}. Please resolve the problem.

File {case_id}
Opened on {opened_date}
Resolution recorded {resolved_on_time_days} days from open
Follow-up {follow_up_offset_days} days after resolution
Required changes {changes_required}
Applied changes {changes_applied}''',
'''FAIR MEADOW ROUTE DESK
Shift log

On {opened_date} the route desk picked up file {case_id} for {customer_name}, who described {problem}. The log shows {resolved_on_time_days} days from opening to resolution, and a follow-up placed {follow_up_offset_days} days after resolution. Changes already applied: {changes_applied}. Changes required for this customer problem: {changes_required}. Route-desk staff keep this log as the record a representative checks at handoff, to ensure appropriate changes were made for this customer problem.''',
'''RED CEDAR HOME GOODS
Bench packet, intake and shop copies

Shop and counter copies travel together so the representative can review the changes on the same packet.
Problem as told at the counter: {problem}
Customer name on the ticket: {customer_name}
The fix plan lists {changes_required} changes.
Ticket {case_id}
Shop marked {changes_applied} changes applied.
Follow-up offset {follow_up_offset_days} days after resolution.
Opened {opened_date}
Resolved in {resolved_on_time_days} days.''',
'''SILVER GLEN STATEMENT OFFICE
Auditor worksheet for a customer problem

Applied changes .......... {changes_applied}
Required changes ......... {changes_required}
Days to resolution ....... {resolved_on_time_days}
Follow-up days ........... {follow_up_offset_days}
Worksheet ................ {case_id}
Patron ................... {customer_name}
Date opened .............. {opened_date}
Issue .................... {problem}

The auditor pulls this worksheet when a representative must confirm the changes recorded for the problem.''',
'''NORTH WHARF ONLINE DESK
Callback card

Callback cards stay on the board until a representative reviews the change log for the customer problem.
Call again {follow_up_offset_days} days after resolution.
Resolution took {resolved_on_time_days} days from the open date.
Reference {case_id}
Problem: {problem}
Customer to ask for: {customer_name}
Opened on {opened_date}
Plan size {changes_required} changes
Done so far {changes_applied} changes''',
'''EAST ORCHARD STORE DESK
Binder page

Binder pages are the store copy a representative checks against the original customer problem.
{customer_name}
File number {case_id}
Applied changes recorded by the clerk: {changes_applied}
Problem written on the slip: {problem}
Open stamp {opened_date}
Required changes on the plan: {changes_required}
Revisit {follow_up_offset_days} days after resolution
Resolution age {resolved_on_time_days} days''',
'''HIGH BLUFF CASE REVIEW
Agenda item for this customer problem

The review meeting uses this page as the case a representative is assigned to check.
The huddle covers changes made to resolve customers' problems, and this file is the item on the table.
Meeting use: check the page to ensure the changes on file resolve the customer problem.
Discuss {case_id}
Background: {problem}
Follow-up is set {follow_up_offset_days} days after resolution
Customer speaking for the file: {customer_name}
Changes applied to date: {changes_applied}
Days to resolution: {resolved_on_time_days}
Opened {opened_date}
Changes the problem required: {changes_required}''',
)


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def counts(n, d):
    req_j = d[3] % 4
    extra = d[4] % 3
    span_j = d[5] % 10
    fol_j = d[6] % 12
    kind = n % 10
    if kind == 3:
        required, applied = 0, 0
    elif kind in (0, 2, 6, 9):
        required = 1 + req_j
        applied = required
    elif kind == 1:
        required = 2 + (extra % 2)
        applied = required - 1
    elif kind == 8:
        required = 1 + extra
        applied = 0
    elif kind == 5:
        required = 3 + (extra % 2)
        applied = 0
    else:
        required = 1 + req_j
        applied = required + 1 + (extra % 2)
    if kind == 1:
        span = 0
    elif kind == 6:
        span = 1
    elif kind == 9:
        span = 16 + (span_j % 5)
    else:
        span = 2 + span_j
    if kind == 2:
        follow = 0
    elif kind == 7:
        follow = 18 + fol_j
    else:
        follow = 2 + fol_j
    return required, applied, span, follow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    seed = args.seed
    total = args.per_task
    shift = digest(seed, 0)[0] % 5
    used = set()
    seen = {cat: 0 for cat in CATS}
    for n in range(total):
        d = digest(seed, n)
        fi = d[0] % len(FIRSTS)
        li = d[1] % len(LASTS)
        spins = 0
        while (fi, li) in used:
            li = (li + 1) % len(LASTS)
            spins += 1
            if spins % len(LASTS) == 0:
                fi = (fi + 1) % len(FIRSTS)
        used.add((fi, li))
        cat = CATS[(n + shift) % 5]
        opts = CUES[cat]
        cue = opts[(d[2] + seen[cat]) % len(opts)]
        seen[cat] += 1
        required, applied, span, follow = counts(n, d)
        day_j = int.from_bytes(d[7:9], 'big') % 640
        opened = (datetime.date(2025, 1, 6) + datetime.timedelta(days=day_j)).isoformat()
        serial = 20000 + n * 6000 + (int.from_bytes(d[9:11], 'big') % 5000)
        case_id = PREFIXES[n % 10] + '-' + str(serial)
        name = FIRSTS[fi] + ' ' + LASTS[li]
        facts = {
            'case_id': case_id,
            'customer_name': name,
            'problem_category': cat,
            'changes_required': required,
            'changes_applied': applied,
            'resolved_on_time_days': span,
            'follow_up_offset_days': follow,
            'opened_date': opened,
        }
        text = TEMPLATES[n % 10].format(
            case_id=case_id,
            customer_name=name,
            opened_date=opened,
            changes_required=required,
            changes_applied=applied,
            resolved_on_time_days=span,
            follow_up_offset_days=follow,
            problem=PHRASES[cue],
        )
        row = {
            'id': 'v-1089-%02d' % n,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=True))


if __name__ == '__main__':
    main()
