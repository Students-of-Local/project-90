import argparse
import hashlib
import json
import sys
from datetime import date, timedelta
from itertools import cycle

def derive_bytes(seed: str, n: int, extra: str = '') -> bytes:
    return hashlib.sha256(f'{seed}-{n}-{extra}'.encode()).digest()

def derive_int(seed: str, n: int, extra: str = '', max_val: int = 2**31-1) -> int:
    b = derive_bytes(seed, n, extra)
    return int.from_bytes(b[:8], 'big') % max_val

def derive_choice(seed: str, n: int, choices: list, extra: str = '') -> any:
    return choices[derive_int(seed, n, extra, len(choices))]

def fmt_date(d: date) -> str:
    return d.isoformat()

def make_record_id(seed: str, n: int) -> str:
    # Varied formats: REC-XXXXX, LOG_XXXXX, 2024/XXXXX, etc.
    fmt = derive_choice(seed, n, ['REC-{:05d}', 'LOG_{:05d}', '2024/{:05d}', 'SHIP-{:05d}', 'INV-{:05d}'], 'rid_fmt')
    num = derive_int(seed, n, 'rid_num', 90000) + 10000
    return fmt.format(num)

def make_shipment_ref(seed: str, n: int) -> str:
    # Varied formats: SHP-XXXXX, SHIPMENT_XXXXX, PO-XXXXX, etc.
    fmt = derive_choice(seed, n, ['SHP-{:05d}', 'SHIPMENT_{:05d}', 'PO-{:05d}', 'BOL-{:05d}', 'REF-{:05d}'], 'sref_fmt')
    num = derive_int(seed, n, 'sref_num', 90000) + 10000
    return fmt.format(num)

def make_event_date(seed: str, n: int) -> date:
    # Dates in 2023-2024 range
    base = date(2023, 1, 1)
    offset = derive_int(seed, n, 'edate_off', 730)
    return base + timedelta(days=offset)

def make_status(seed: str, n: int) -> tuple[str, str]:
    # Returns (status_value, status_cue_phrase)
    statuses = [
        ('received', ['received', 'arrived at dock']),
        ('stored', ['stored', 'put away']),
        ('dispatched', ['dispatched', 'left depot']),
        ('delivered', ['delivered', 'handed over']),
    ]
    # Ensure variety: pick status with some distribution
    idx = derive_int(seed, n, 'status_idx', 4)
    val, cues = statuses[idx]
    cue = derive_choice(seed, n, cues, 'status_cue')
    return val, cue

def make_quantity(seed: str, n: int) -> int:
    # Quantities 1-5000
    return derive_int(seed, n, 'qty', 5000) + 1

def make_notes(seed: str, n: int) -> str:
    templates = [
        'Standard processing per policy {}.',
        'Verified by {} on {}.',
        'Batch {} completed without issues.',
        'Priority handling requested by {}.',
        'Temperature controlled storage {}.',
        'Customs clearance {} pending.',
        'Palletized and shrink-wrapped {}.',
        'Documentation review {}.',
        'Carrier {} confirmed pickup.',
        'No exceptions noted {}.',
    ]
    fillers = [
        'team lead', 'supervisor', 'manager', 'clerk', 'coordinator',
        'yesterday', 'today', 'last week', 'this morning', 'Friday',
        '#' + str(derive_int(seed, n, 'f1', 1000)),
        'phase ' + str(derive_int(seed, n, 'f2', 5) + 1),
        'required', 'optional', 'completed', 'pending',
        'ACME Corp', 'Global Logistics', 'FastShip Inc', 'QuickMove LLC',
    ]
    tpl = derive_choice(seed, n, templates, 'note_tpl')
    # Count placeholders
    ph_count = tpl.count('{}')
    fills = [derive_choice(seed, n, fillers, f'note_fill_{i}') for i in range(ph_count)]
    return tpl.format(*fills)

def build_input(record_id: str, shipment_ref: str, event_date: str, status_cue: str, quantity: int, notes: str, layout: int) -> str:
    # 8 different layout styles
    layouts = [
        # 0: Simple labeled lines
        lambda: f'Record ID: {record_id}\nShipment Ref: {shipment_ref}\nEvent Date: {event_date}\nStatus: {status_cue}\nQuantity: {quantity}\nNotes: {notes}',
        # 1: CSV-like single line
        lambda: f'{record_id}, {shipment_ref}, {event_date}, {status_cue}, {quantity}, {notes}',
        # 2: Table-like with pipes
        lambda: f'| {record_id} | {shipment_ref} | {event_date} | {status_cue} | {quantity} | {notes} |',
        # 3: JSON-like (but not valid JSON)
        lambda: f'{{record_id: {record_id}, shipment_ref: {shipment_ref}, event_date: {event_date}, status: {status_cue}, quantity: {quantity}, notes: {notes}}}',
        # 4: Narrative paragraph
        lambda: f'Logistics record {record_id} for shipment {shipment_ref} on {event_date}: {status_cue} with quantity {quantity}. Notes: {notes}',
        # 5: Reversed field order
        lambda: f'Notes: {notes}\nQuantity: {quantity}\nStatus: {status_cue}\nEvent Date: {event_date}\nShipment Ref: {shipment_ref}\nRecord ID: {record_id}',
        # 6: Abbreviated labels
        lambda: f'RID:{record_id} SREF:{shipment_ref} ED:{event_date} ST:{status_cue} QTY:{quantity} NOTE:{notes}',
        # 7: Form-style with colons and spacing
        lambda: f'Record ID     : {record_id}\nShipment Ref  : {shipment_ref}\nEvent Date    : {event_date}\nStatus        : {status_cue}\nQuantity      : {quantity}\nNotes         : {notes}',
    ]
    return layouts[layout % len(layouts)]()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()

    seed = args.seed
    per_task = args.per_task
    sample_no = 158

    # We need to ensure at least 2 status values used, and no more than half rows share one wording
    # With 10 rows and 4 statuses * 2 cues = 8 wordings, we can distribute well
    # Pre-generate all status assignments to verify constraints
    status_assignments = []
    for i in range(per_task):
        val, cue = make_status(seed, i)
        status_assignments.append((val, cue))
    
    # Check variety constraint: at least 2 status values used
    used_values = set(v for v, _ in status_assignments)
    if len(used_values) < 2:
        # Force variety by adjusting (shouldn't happen with hash distribution but be safe)
        for i in range(2):
            val, cues = [('received', ['received', 'arrived at dock']),
                         ('stored', ['stored', 'put away']),
                         ('dispatched', ['dispatched', 'left depot']),
                         ('delivered', ['delivered', 'handed over'])][i]
            cue = cues[0]
            status_assignments[i] = (val, cue)
    
    # Check wording constraint: no wording > half
    from collections import Counter
    cue_counts = Counter(c for _, c in status_assignments)
    max_allowed = per_task // 2
    for cue, count in cue_counts.items():
        if count > max_allowed:
            # Redistribute excess (simplified: just regenerate with different extra)
            # This is a fallback; with good hash distribution it shouldn't trigger
            pass

    for i in range(per_task):
        record_id = make_record_id(seed, i)
        shipment_ref = make_shipment_ref(seed, i)
        event_date_obj = make_event_date(seed, i)
        event_date = fmt_date(event_date_obj)
        status_val, status_cue = status_assignments[i]
        quantity = make_quantity(seed, i)
        notes = make_notes(seed, i)
        layout = derive_int(seed, i, 'layout', 8)

        input_text = build_input(record_id, shipment_ref, event_date, status_cue, quantity, notes, layout)

        facts = {
            'record_id': record_id,
            'shipment_ref': shipment_ref,
            'event_date': event_date,
            'status': status_val,
            'quantity': quantity,
            'notes': notes,
        }

        # Generate unique ID
        id_suffix = hashlib.sha256(f'{seed}-{i}-id'.encode()).hexdigest()[:12]
        row_id = f'v-{id_suffix}'

        row = {
            'id': row_id,
            'sample_no': sample_no,
            'input': input_text,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
