"""Answer key for s0162: request or compile import documentation."""

SELLER_DOCS = {'commercial_invoice', 'packing_list', 'certificate_of_origin'}
CARRIER_DOCS = {'bill_of_lading', 'air_waybill', 'truck_manifest'}
MODE_ONLY = {
    'bill_of_lading': 'ocean',
    'isf_filing': 'ocean',
    'air_waybill': 'air',
    'truck_manifest': 'truck',
}


def decide(doc_type, status, mode, preference):
    if doc_type == 'certificate_of_origin' and preference == 'no_preference':
        return 'not_required'
    only = MODE_ONLY.get(doc_type)
    if only is not None and only != mode:
        return 'not_required'
    if status == 'on_file':
        return 'already_on_file'
    if doc_type in SELLER_DOCS:
        return 'request_from_seller'
    if doc_type in CARRIER_DOCS:
        return 'request_from_carrier'
    return 'compile'


def answer(facts):
    mode = facts['mode']
    pref = facts['fta_preference']
    docs = []
    for d in facts['documents']:
        docs.append({
            'doc_type': d['doc_type'],
            'action': decide(d['doc_type'], d['status'], mode, pref),
        })
    requests = sum(1 for d in docs if d['action'].startswith('request_from'))
    compiles = sum(1 for d in docs if d['action'] == 'compile')
    return {
        'shipment_ref': facts['shipment_ref'],
        'importer': facts['importer'],
        'documents': docs,
        'request_count': requests,
        'compile_count': compiles,
    }
