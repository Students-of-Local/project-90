"""Reference answer for s0055: schedule each protocol visit for a subject."""
from __future__ import annotations

from datetime import date, timedelta


def answer(facts):
    base = date.fromisoformat(facts['baseline_date'])
    closed = set(date.fromisoformat(s) for s in facts['closed_dates'])
    out = []
    for v in facts['visits']:
        target = base + timedelta(days=int(v['day']))
        before = int(v['window_before'])
        after = int(v['window_after'])
        w_open = target - timedelta(days=before)
        w_close = target + timedelta(days=after)
        candidates = [target + timedelta(days=i) for i in range(0, after + 1)]
        candidates += [target - timedelta(days=i) for i in range(1, before + 1)]
        chosen = None
        for c in candidates:
            if c not in closed:
                chosen = c
                break
        if chosen is None:
            chosen = target
            status = 'no_open_day'
        elif chosen == target:
            status = 'on_target'
        else:
            status = 'moved_within_window'
        if v['visit_type'] == 'inpatient_stay':
            end = chosen + timedelta(days=int(v['nights']))
        else:
            end = chosen
        out.append({
            'name': v['name'],
            'visit_type': v['visit_type'],
            'scheduled_date': chosen.isoformat(),
            'window_open': w_open.isoformat(),
            'window_close': w_close.isoformat(),
            'end_date': end.isoformat(),
            'status': status,
        })
    return {'subject_id': facts['subject_id'], 'visits': out}
