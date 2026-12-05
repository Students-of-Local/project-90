"""Answer key for s1134: decide layout modifications from a monitor review log."""
from __future__ import annotations

CHANGE_FOR = {
    'image_ppi': 'replace_image',
    'margin_mm': 'adjust_margin',
    'font_size_pt': 'change_font_size',
    'bleed_mm': 'extend_bleed',
}


def _spec_ok(item):
    prop = item['property']
    shown = float(item['shown_value'])
    req = float(item['required_value'])
    if prop == 'image_ppi' and item['stage'] == 'draft':
        return True
    if prop in ('image_ppi', 'bleed_mm'):
        return shown >= req - 1e-9
    return abs(shown - req) < 1e-9


def answer(facts):
    out_items = []
    count = 0
    for item in facts['items']:
        if not _spec_ok(item):
            action = 'modify_to_spec'
        elif item['feedback'] == 'change_requested':
            action = 'modify_per_feedback'
        else:
            action = 'keep'
        if action == 'keep':
            change = 'none'
        else:
            change = CHANGE_FOR[item['property']]
            count += 1
        out_items.append({'item_id': item['item_id'], 'action': action, 'change': change})
    return {
        'job_title': facts['job_title'],
        'items': out_items,
        'modification_count': count,
        'job_status': 'needs_revision' if count > 0 else 'ready_for_output',
    }
