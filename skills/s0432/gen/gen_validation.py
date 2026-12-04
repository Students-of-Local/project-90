import argparse
import hashlib
import json

CUES = {
 'review_type': {
  'internal_review': ['internal quality review', 'pre-handoff QA review', 'company QA closeout review'],
  'jurisdiction_inspection': ['AHJ final inspection', 'final inspection by the building department', 'city final electrical inspection']
 },
 'mount_type': {
  'roof_mount': ['roof-mounted array', 'racking on the roof', 'rooftop array'],
  'ground_mount': ['ground-mounted array', 'pile-driven ground racking', 'ground mount on concrete piers'],
  'carport': ['solar carport', 'parking canopy array', 'carport structure']
 },
 'roof_material': {
  'composition_shingle': ['composition shingle roof', 'asphalt shingle'],
  'tile': ['concrete tile roof', 'clay tile', 'tile roof'],
  'standing_seam_metal': ['standing seam metal roof', 'standing-seam'],
  'flat_membrane': ['flat TPO roof', 'membrane roof', 'low-slope EPDM membrane'],
  'no_roof': ['no roof surface involved', 'not on a building roof']
 },
 'inverter_type': {
  'string_inverter': ['string inverter', 'string inverters'],
  'microinverter': ['microinverters', 'module-level microinverter'],
  'central_inverter': ['central inverter', 'central inverter skid']
 },
 'battery_storage': {
  'none': ['no battery storage', 'no energy storage installed'],
  'ac_coupled': ['AC-coupled battery', 'AC coupled storage'],
  'dc_coupled': ['DC-coupled battery', 'hybrid inverter with DC-coupled storage']
 },
 'interconnection': {
  'net_metered': ['net metered', 'net energy metering', 'exports to the grid'],
  'zero_export': ['zero export', 'export limiting', 'no export to the grid']
 },
 'occupancy': {
  'residential': ['single-family home', 'residential customer', 'homeowner'],
  'commercial': ['commercial building', 'commercial customer', 'warehouse', 'clinic']
 },
 'utility_status': {
  'pto_received': ['PTO letter received', 'permission to operate granted'],
  'pto_pending': ['PTO pending', 'awaiting permission to operate', 'PTO not yet issued']
 },
 'monitoring': {
  'monitoring_installed': ['monitoring installed', 'production monitoring gateway installed'],
  'no_monitoring': ['no monitoring', 'monitoring not included']
 }
}

NAMES = [
 'Cedar Ridge Community Center PV',
 'Maple Yard Logistics Solar',
 'Northgate Medical Office Array',
 'Harborview Cold Storage PV',
 'Oak Terrace Apartments Solar',
 'Riverbend Pump Station Array',
 'Sunset Market Rooftop PV',
 'Eastline Distribution Center Solar',
 'Pine Hollow School Array',
 'Westport Fire Station PV',
 'Brookfield Retail Park Solar',
 'Fox Run Water Treatment Array'
]

SIZES = [8.4, 12.6, 18.2, 24.8, 31.5, 36.5, 42.0, 55.3, 63.7, 71.2]
MODULES = [21, 34, 58, 72, 92, 108, 126, 144, 168, 190]
CIRCUITS = [2, 3, 4, 5, 6, 8, 10, 12]

SPECS = [
 {'review_type': 'jurisdiction_inspection', 'mount_type': 'roof_mount', 'roof_material': 'flat_membrane', 'inverter_type': 'string_inverter', 'battery_storage': 'none', 'interconnection': 'net_metered', 'occupancy': 'commercial', 'utility_status': 'pto_received', 'monitoring': 'monitoring_installed'},
 {'review_type': 'internal_review', 'mount_type': 'carport', 'roof_material': 'no_roof', 'inverter_type': 'microinverter', 'battery_storage': 'dc_coupled', 'interconnection': 'zero_export', 'occupancy': 'commercial', 'utility_status': 'pto_pending', 'monitoring': 'no_monitoring'},
 {'review_type': 'internal_review', 'mount_type': 'roof_mount', 'roof_material': 'tile', 'inverter_type': 'string_inverter', 'battery_storage': 'ac_coupled', 'interconnection': 'net_metered', 'occupancy': 'residential', 'utility_status': 'pto_received', 'monitoring': 'monitoring_installed'},
 {'review_type': 'jurisdiction_inspection', 'mount_type': 'ground_mount', 'roof_material': 'no_roof', 'inverter_type': 'central_inverter', 'battery_storage': 'none', 'interconnection': 'zero_export', 'occupancy': 'commercial', 'utility_status': 'pto_pending', 'monitoring': 'monitoring_installed'},
 {'review_type': 'internal_review', 'mount_type': 'roof_mount', 'roof_material': 'composition_shingle', 'inverter_type': 'microinverter', 'battery_storage': 'none', 'interconnection': 'net_metered', 'occupancy': 'residential', 'utility_status': 'pto_received', 'monitoring': 'no_monitoring'},
 {'review_type': 'jurisdiction_inspection', 'mount_type': 'carport', 'roof_material': 'no_roof', 'inverter_type': 'string_inverter', 'battery_storage': 'dc_coupled', 'interconnection': 'zero_export', 'occupancy': 'commercial', 'utility_status': 'pto_received', 'monitoring': 'monitoring_installed'},
 {'review_type': 'internal_review', 'mount_type': 'ground_mount', 'roof_material': 'no_roof', 'inverter_type': 'central_inverter', 'battery_storage': 'ac_coupled', 'interconnection': 'net_metered', 'occupancy': 'commercial', 'utility_status': 'pto_pending', 'monitoring': 'no_monitoring'},
 {'review_type': 'jurisdiction_inspection', 'mount_type': 'roof_mount', 'roof_material': 'standing_seam_metal', 'inverter_type': 'string_inverter', 'battery_storage': 'none', 'interconnection': 'net_metered', 'occupancy': 'residential', 'utility_status': 'pto_received', 'monitoring': 'monitoring_installed'},
 {'review_type': 'internal_review', 'mount_type': 'roof_mount', 'roof_material': 'flat_membrane', 'inverter_type': 'microinverter', 'battery_storage': 'dc_coupled', 'interconnection': 'zero_export', 'occupancy': 'commercial', 'utility_status': 'pto_pending', 'monitoring': 'monitoring_installed'},
 {'review_type': 'jurisdiction_inspection', 'mount_type': 'ground_mount', 'roof_material': 'no_roof', 'inverter_type': 'central_inverter', 'battery_storage': 'none', 'interconnection': 'zero_export', 'occupancy': 'residential', 'utility_status': 'pto_received', 'monitoring': 'no_monitoring'}
]

TEMPLATES = [
'''COMMISSIONING CLOSEOUT PACKET
Project header: {project}
Permit No. {permit}
Review requested: {review}
Site status: construction complete, ready for closeout
Mounting: {mount}
Roof covering: {roof}
Inverter architecture: {inverter}
Storage: {battery}
Interconnection: {interconnection}
Occupancy: {occupancy}
Utility: {utility}
Monitoring: {monitoring}
Nameplate DC size: {size} kW
PV modules installed: {modules}
{circuit_label}: {circuits}
Prepared by: Field Operations, Sheet 1 of 3.''',
'''AHJ FINAL INSPECTION REQUEST
To: Building Department, Plan Review Counter
Re: {project}
Permit No. {permit}
The contractor requests an {review} for the completed installation.
Array configuration: {mount}; covering: {roof}.
Power conversion: {inverter}. Energy storage: {battery}.
Grid service: {interconnection}. Building use: {occupancy}.
Utility release: {utility}. Site monitoring: {monitoring}.
Schedule cell A1: {size} kW DC; cell A2: {modules} modules; cell A3: {circuit_label} {circuits}.
Inspection window: Thursday AM.''',
'''VENDOR INVOICE AND SITE SURVEY EXCERPT
Invoice line 1: Engineering closeout support for {project}, permit {permit}.
Survey note: the array is a {mount} with {roof} below.
Equipment schedule: {inverter}; {battery}; {interconnection}.
Site classification: {occupancy}; {utility}; {monitoring}.
Measured totals: {size} kW, {modules} modules, {circuit_label} {circuits}.
Review path selected: {review}.
Remit to: Northline Field Services.''',
'''WORK ORDER PACKET
WO header: {project}
Permit reference: {permit}
Scope: complete {review} checklist for the finished solar installation.
Racking: {mount}. Roof interface: {roof}.
Inverters: {inverter}. Battery: {battery}.
Interconnection mode: {interconnection}. Occupancy class: {occupancy}.
PTO status: {utility}. Monitoring scope: {monitoring}.
Bill of materials summary: {size} kW DC, {modules} modules, {circuit_label} {circuits}.
Crew lead: J. Alvarez.''',
'''COMMERCIAL INVOICE AND COMMISSIONING REPORT
Seller: Sunfield Supply; buyer site: {project}; permit {permit}.
Commissioning report section 2: {review} to be issued after punch list.
Mounting detail: {mount}; roof material: {roof}.
Inverter line: {inverter}; storage line: {battery}.
Utility line: {interconnection}; occupancy: {occupancy}.
Closeout status: {utility}; monitoring: {monitoring}.
Quantity block: {size} kW; {modules} modules; {circuit_label} {circuits}.
Invoice total: see attached.''',
'''DELIVERY LOG AND RACKING SCHEDULE
Delivery destination: {project}, permit {permit}.
Log entry: materials received for a {mount}; surface noted as {roof}.
Schedule row 1: {inverter}; row 2: {battery}; row 3: {interconnection}.
Row 4: {occupancy}; row 5: {utility}; row 6: {monitoring}.
Totals column: {size} kW, {modules} modules, {circuit_label} {circuits}.
Next step: {review}.''',
'''PROJECT COST LEDGER AND EQUIPMENT REGISTER
Appropriation: {project}; permit {permit}.
Register tab 1: {review}; tab 2: {mount}; tab 3: {roof}.
Tab 4: {inverter}; tab 5: {battery}; tab 6: {interconnection}.
Tab 7: {occupancy}; tab 8: {utility}; tab 9: {monitoring}.
Cost code summary: {size} kW, {modules} modules, {circuit_label} {circuits}.
Status: construction complete.''',
'''RAW DATA EXPORT AND CODEBOOK
File: site_closeout.csv; record key {permit}; project {project}.
Codebook: review_type={review}; mount_type={mount}; roof_material={roof}.
inverter_type={inverter}; battery_storage={battery}; interconnection={interconnection}.
occupancy={occupancy}; utility_status={utility}; monitoring={monitoring}.
CSV columns: size_kw={size}; module_count={modules}; circuit_count={circuits} ({circuit_label}).
Note: export generated after completion.''',
'''INSPECTION CHECKLIST DRAFT
Draft for {project}, permit {permit}; requested action: {review}.
Site: {mount}, {roof}; equipment: {inverter}, {battery}.
Service: {interconnection}; use: {occupancy}; release: {utility}; monitoring: {monitoring}.
Count fields: {size} kW DC, {modules} modules, {circuit_label} {circuits}.
Reviewer initials: ___''',
'''HANDOFF PACKAGE COVER LETTER
Dear reviewer, the completed project {project} under permit {permit} is ready for {review}.
The installation uses a {mount} with {roof}; inverters are {inverter}; storage is {battery}.
It is {interconnection} for a {occupancy} site; {utility}; {monitoring}.
Final schedule: {size} kW, {modules} modules, {circuit_label} {circuits}.
Please find the as-built drawings attached.'''
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    args = p.parse_args()
    n = args.per_task
    enum_keys = ['review_type', 'mount_type', 'roof_material', 'inverter_type', 'battery_storage', 'interconnection', 'occupancy', 'utility_status', 'monitoring']
    for i in range(n):
        spec = SPECS[i % len(SPECS)]
        d = hashlib.sha256(f'{args.seed}-{i}'.encode()).digest()
        pos = 0
        vals = {}
        for key in enum_keys:
            val = spec[key]
            cues = CUES[key][val]
            vals[key] = cues[d[pos] % len(cues)]
            pos += 1
        project = NAMES[(d[0] + i) % len(NAMES)]
        if d[2] % 3 == 0:
            permit = f'EL-{51000 + d[3] % 8000}-{i + 1:02d}'
        elif d[2] % 3 == 1:
            permit = f'{2024 + d[4] % 2}-PV-{1000 + d[5] % 8000:04d}-{i + 1:02d}'
        else:
            permit = f'BP-{2100 + d[1] % 800}-{i + 11:02d}'
        size = SIZES[d[6] % len(SIZES)]
        modules = MODULES[d[7] % len(MODULES)]
        circuits = CIRCUITS[d[8] % len(CIRCUITS)]
        circuit_label = 'DC strings' if spec['inverter_type'] in ('string_inverter', 'central_inverter') else 'AC branch circuits'
        input_text = TEMPLATES[i % len(TEMPLATES)].format(
            project=project,
            permit=permit,
            review=vals['review_type'],
            mount=vals['mount_type'],
            roof=vals['roof_material'],
            inverter=vals['inverter_type'],
            battery=vals['battery_storage'],
            interconnection=vals['interconnection'],
            occupancy=vals['occupancy'],
            utility=vals['utility_status'],
            monitoring=vals['monitoring'],
            size=size,
            modules=modules,
            circuit_label=circuit_label,
            circuits=circuits
        )
        facts = {
            'project_name': project,
            'permit_number': permit,
            'review_type': spec['review_type'],
            'mount_type': spec['mount_type'],
            'roof_material': spec['roof_material'],
            'inverter_type': spec['inverter_type'],
            'battery_storage': spec['battery_storage'],
            'interconnection': spec['interconnection'],
            'occupancy': spec['occupancy'],
            'utility_status': spec['utility_status'],
            'monitoring': spec['monitoring'],
            'system_size_kw': size,
            'module_count': modules,
            'circuit_count': circuits
        }
        row = {
            'id': f'v-432-{i:02d}',
            'sample_no': 432,
            'input': input_text,
            'facts': facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
