"""Answer key for s0702: check a kindergarten draft unit outline against guidelines."""
from __future__ import annotations

MATERIALS = ['picture_cards', 'manipulatives', 'visual_schedule', 'no_materials']


def answer(facts):
    table = {}
    for s in facts['standards']:
        if s['code'] not in table:
            table[s['code']] = s
    acts = []
    total = 0
    aligned = 0
    counts = {m: 0 for m in MATERIALS}
    for a in facts['activities']:
        row = table.get(a['standard_code'])
        found = row is not None
        measurable = a['objective_wording'] == 'measurable'
        if found and measurable:
            action = 'ready'
        elif (not found) and measurable:
            action = 'fix_code'
        elif found and (not measurable):
            action = 'fix_objective'
        else:
            action = 'fix_both'
        acts.append({
            'name': a['name'],
            'code_status': 'found' if found else 'not_found',
            'domain': row['domain'] if found else 'none',
            'week': int(row['week']) if found else 0,
            'objective_status': 'measurable' if measurable else 'needs_rewrite',
            'action': action,
        })
        total += int(a['minutes'])
        if found:
            aligned += int(a['minutes'])
        counts[a['materials']] += 1
    required = int(facts['required_minutes'])
    meets = aligned >= required
    return {
        'activities': acts,
        'total_minutes': total,
        'aligned_minutes': aligned,
        'minutes_status': 'meets' if meets else 'short',
        'minutes_short_by': 0 if meets else required - aligned,
        'materials': [{'material': m, 'count': counts[m]} for m in MATERIALS],
    }
