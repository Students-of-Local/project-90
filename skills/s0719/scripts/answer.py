#!/usr/bin/env python3
# Answer key for s0719. All conventions live here.
# Rule: a repair is major (notify the supervisor) when the estimate is at or above
# the policy threshold (equal counts) or the unit is out of service.
from __future__ import annotations


def answer(facts):
    threshold = facts['notify_threshold']
    items = []
    count = 0
    for line in facts['lines']:
        major = line['estimate'] >= threshold or line['status'] == 'out_of_service'
        if major:
            count += 1
        items.append({
            'asset_id': line['asset_id'],
            'action': 'notify_supervisor' if major else 'log_only',
        })
    return {'notifications': items, 'notify_count': count}
