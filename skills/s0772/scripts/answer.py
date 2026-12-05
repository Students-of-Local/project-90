"""Answer key for s0772: patient profile / medication list maintenance."""
from __future__ import annotations


def _n(s):
    return ' '.join(str(s).lower().split())


def _s(s):
    return ''.join(str(s).lower().split())


def answer(facts):
    cur = facts['current_meds']
    tx = facts['transactions']
    cmap = {}
    for m in cur:
        cmap.setdefault(_n(m['drug']), m)
    acts = []
    for t in tx:
        m = cmap.get(_n(t['drug']))
        ev = t['event']
        same = m is not None and _s(m['strength']) == _s(t['strength'])
        if ev == 'new_prescription':
            a = 'review_with_pharmacist' if m is not None else 'add_to_list'
        elif ev == 'refill':
            if m is None:
                a = 'add_to_list'
            else:
                a = 'no_change' if same else 'change_strength'
        elif ev == 'dose_change':
            if m is None:
                a = 'review_with_pharmacist'
            else:
                a = 'no_change' if same else 'change_strength'
        else:
            a = 'remove_from_list' if m is not None else 'no_change'
        acts.append(a)
    review = []
    kept = 0
    for m in cur:
        k = _n(m['drug'])
        mine = [acts[i] for i, t in enumerate(tx) if _n(t['drug']) == k]
        if 'remove_from_list' in mine:
            o = 'remove'
        elif 'change_strength' in mine:
            o = 'update_strength'
        else:
            o = 'keep'
        if o != 'remove':
            kept += 1
        review.append({'drug': m['drug'], 'outcome': o})
    adds = set()
    for i, t in enumerate(tx):
        if acts[i] == 'add_to_list':
            adds.add(_n(t['drug']))
    if facts['profile_status'] == 'no_profile':
        pa = 'create_profile'
    elif any(a != 'no_change' for a in acts):
        pa = 'update_profile'
    else:
        pa = 'no_change'
    return {
        'patient_name': facts['patient_name'],
        'profile_action': pa,
        'transaction_actions': [
            {'drug': t['drug'], 'strength': t['strength'], 'list_action': acts[i]}
            for i, t in enumerate(tx)
        ],
        'existing_review': review,
        'final_list_count': kept + len(adds),
    }
