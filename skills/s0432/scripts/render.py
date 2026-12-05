from __future__ import annotations

import argparse
import json
import re
import sys

MOUNTS = ('rooftop', 'ground', 'carport')
INVERTERS = ('string', 'micro', 'central')
BATTERIES = ('with_battery', 'no_battery')
LINKS = ('grid_tied', 'off_grid')
PURPOSES = ('document_review', 'field_inspection', 'combined')


def parse_reply(text):
    text = text.strip()
    if not text:
        raise ValueError('the reply is empty; output one JSON object with the 8 fields')
    start = text.find('{')
    end = text.rfind('}')
    if start < 0 or end <= start:
        raise ValueError('the reply has no JSON object; output one JSON object with the 8 fields')
    try:
        data = json.loads(text[start:end + 1])
    except Exception:
        raise ValueError('the reply is not valid JSON; output one valid JSON object')
    if not isinstance(data, dict):
        raise ValueError('the reply must be a JSON object')
    return data


def get_kw(data):
    v = data.get('system_kw')
    if isinstance(v, bool) or v is None:
        raise ValueError('system_kw must be a number such as 38.4')
    if isinstance(v, str):
        s = v.replace(',', '').strip()
        m = re.match(r'^([0-9]+(?:\.[0-9]+)?|\.[0-9]+)\s*(?:kw[a-z]*)?$', s, re.I)
        if not m:
            raise ValueError('system_kw must be a plain number such as 38.4')
        v = float(m.group(1))
    if not isinstance(v, (int, float)):
        raise ValueError('system_kw must be a number such as 38.4')
    if v != v or v < 0 or v in (float('inf'),):
        raise ValueError('system_kw must be a non-negative number')
    return v


def get_enum(data, key, allowed):
    v = data.get(key)
    if isinstance(v, str):
        norm = re.sub(r'[\s\-]+', '_', v.strip().lower())
        if norm in allowed:
            return norm
    raise ValueError('%s must be exactly one of: %s' % (key, ', '.join(allowed)))


def get_text(data, key):
    v = data.get(key)
    if not isinstance(v, str) or not v.strip():
        raise ValueError('%s must be a non-empty string copied from the record' % key)
    v = v.strip().rstrip('. ').strip()
    if not v:
        raise ValueError('%s must be a non-empty string copied from the record' % key)
    return v


def build(data):
    pid = get_text(data, 'project_id')
    site = get_text(data, 'site_name')
    purpose = get_enum(data, 'purpose', PURPOSES)
    kw = get_kw(data)
    mount = get_enum(data, 'mount_type', MOUNTS)
    inv = get_enum(data, 'inverter_type', INVERTERS)
    bat = get_enum(data, 'battery', BATTERIES)
    link = get_enum(data, 'interconnection', LINKS)

    doc = ['PERMIT_FINAL_SIGNOFF', 'AS_BUILT_DRAWINGS', 'EQUIPMENT_DATASHEET_MATCH']
    if link == 'grid_tied':
        doc.append('UTILITY_PTO_LETTER')
    if mount in ('ground', 'carport'):
        doc.append('STRUCTURAL_ENGINEER_LETTER')
    if kw >= 25:
        doc.append('ARC_FLASH_STUDY_REVIEW')
    if bat == 'with_battery':
        doc.append('BATTERY_PERMIT_AND_SPEC_REVIEW')
    doc.append('WARRANTY_AND_MANUAL_PACKET')

    field = ['MODULE_RACKING_TORQUE']
    if mount == 'rooftop':
        field += ['ROOF_FLASHING_SEALANT', 'FIRE_SETBACK_PATHWAYS']
    if mount == 'ground':
        field.append('GROUND_FOUNDATION_FENCING')
    if mount == 'carport':
        field.append('CARPORT_FOOTING_CLEARANCE')
    field.append('GROUNDING_BONDING_CONTINUITY')
    if inv in ('string', 'central'):
        field.append('STRING_VOC_IV_TEST')
    if inv == 'micro':
        field.append('MICROINVERTER_COMM_CHECK')
    if mount in ('rooftop', 'carport'):
        field.append('RAPID_SHUTDOWN_TEST')
    field.append('INVERTER_COMMISSIONING')
    if bat == 'with_battery':
        field.append('BATTERY_INSTALL_VENTING')
    field.append('LABELS_AND_SIGNAGE')
    if kw >= 25:
        field.append('PRODUCTION_METER_CHECK')
    if link == 'off_grid':
        field.append('OFFGRID_AUTONOMY_TEST')

    if purpose == 'document_review':
        items = doc
    elif purpose == 'field_inspection':
        items = field
    else:
        items = doc + field
    return {'project_id': pid, 'site_name': site, 'purpose': purpose, 'checklist': items}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument('--input', required=True)
        args = ap.parse_args()
    except BaseException:
        print('FIX: run with --input <file>')
        return 1
    try:
        with open(args.input, 'r', encoding='utf-8') as fh:
            text = fh.read()
        data = parse_reply(text)
        out = build(data)
        print(json.dumps(out))
        return 0
    except ValueError as exc:
        print('FIX: ' + str(exc))
        return 1
    except BaseException as exc:
        print('FIX: could not read the reply (' + type(exc).__name__ + '); output one JSON object with the 8 fields')
        return 1


if __name__ == '__main__':
    try:
        code = main()
    except BaseException:
        print('FIX: unexpected error; output one JSON object with the 8 fields')
        code = 1
    sys.exit(0 if code == 0 else 1)
