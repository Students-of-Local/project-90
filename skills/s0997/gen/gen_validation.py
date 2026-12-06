import argparse
import hashlib
import json
import datetime

def digest(seed, n, salt):
    return hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).digest()

def make_facts(seed, n):
    names = [
        ('Aster Bioanalytics Laboratory', 'logistics@asterbio.example'),
        ('Cobalt Materials Research Center', 'operations@cobaltmaterials.example'),
        ('Delta Genomics Core Facility', 'shipping@deltagenomics.example'),
        ('Evergreen Analytical Institute', 'procurement@evergreenanalytical.example'),
        ('Falcon Scientific Instruments', 'orders@falconsci.example'),
        ('Granite Peak Testing Laboratory', 'logistics@granitepeak.example'),
        ('Harborview Clinical Research', 'supply@harborviewclinical.example'),
        ('Indigo Polymer Research Group', 'receiving@indigopolymer.example'),
        ('Juniper Environmental Labs', 'dispatch@juniperenvironmental.example'),
        ('Keystone Calibration Services', 'service@keystonecal.example'),
        ('Lumen Photonics Laboratory', 'orders@lumenphotonics.example'),
        ('Maple Ridge Materials Science', 'logistics@mapleridgems.example'),
        ('Nimbus Analytical Chemistry', 'purchasing@nimbusanalytical.example'),
        ('Orion Semiconductor Test Lab', 'shipping@orionsemiconductor.example'),
        ('Pinecrest Biotechnology Center', 'operations@pinecrestbio.example'),
        ('Quartz Ridge Metrology', 'service@quartzridgetm.example'),
        ('Redwood Applied Physics', 'orders@redwoodphysics.example'),
        ('Silverline Diagnostics Research', 'logistics@silverlinedx.example'),
        ('Tundra Cold Chain Laboratory', 'dispatch@tundracoldchain.example'),
        ('Umber Field Testing Station', 'receiving@umberfield.example')
    ]
    name, email = names[(digest(seed, n, 'name')[0] + n) % len(names)]
    prefixes = ['PO', 'ORD', 'SO', 'REQ']
    prefix = prefixes[(digest(seed, n, 'prefix')[0] + n) % len(prefixes)]
    num = 1000 + (digest(seed, n, 'num')[0] % 8000) + n * 13
    order_id = f'{prefix}-{num}-X'
    base = datetime.date(2026, 1, 1)
    dispatch = base + datetime.timedelta(days=(digest(seed, n, 'date')[0] % 300) + n * 7)
    dispatch_date = dispatch.isoformat()
    transit_days = 2 + (digest(seed, n, 'transit')[0] % 8) + (n % 3)
    statuses = [
        ('on_schedule', 'on schedule'),
        ('on_schedule', 'normal transit'),
        ('on_schedule', 'standard timeline'),
        ('delayed', 'carrier delay'),
        ('delayed', 'customs hold'),
        ('delayed', 'weather delay'),
        ('delayed', 'delayed'),
        ('expedited', 'rush shipment'),
        ('expedited', 'express courier'),
        ('expedited', 'priority overnight'),
        ('expedited', 'expedited')
    ]
    status_val, status_cue = statuses[(digest(seed, n, 'status')[0] + n) % len(statuses)]
    carriers = ['BioSpeed Logistics', 'Apex Secure Freight', 'Northline Scientific Courier', 'Meridian Cold Chain', 'Vector Analytical Transport']
    carrier = carriers[(digest(seed, n, 'carrier')[0] + n) % len(carriers)]
    tracking = f'TRK-{100000 + (digest(seed, n, 'track')[0] % 800000) + n * 17}-US'
    service_options = [
        ('basic', 'Standard Tech Support', [8, 12, 24], [6, 12]),
        ('basic', 'Basic Tier', [12, 24, 48], [6, 12]),
        ('preventive_maintenance', 'Scheduled Maintenance', [4, 8, 12], [12, 24]),
        ('preventive_maintenance', 'Preventive Maintenance Package', [8, 16, 24], [12, 24]),
        ('comprehensive_calibration', 'NIST Traceable Calibration', [4, 8, 12], [12, 24, 36]),
        ('comprehensive_calibration', 'Full Comprehensive Calibration', [8, 16, 24], [12, 24, 36]),
        ('none', 'No Service Contract', [0], [0]),
        ('none', 'Waived Service Package', [0], [0])
    ]
    st_val, st_cue, slas, durs = service_options[(digest(seed, n, 'service')[0] + n) % len(service_options)]
    sla = slas[(digest(seed, n, 'sla')[0] + n) % len(slas)]
    dur = durs[(digest(seed, n, 'dur')[0] + n) % len(durs)]
    warranty_options = [
        ('manufacturer_standard', 'Factory Warranty', [12, 24]),
        ('manufacturer_standard', 'Standard OEM Warranty', [12, 24]),
        ('extended_limited', 'Extended Parts Warranty', [24, 36]),
        ('extended_limited', 'Limited Component Warranty', [24, 36]),
        ('full_system', 'Total System Assurance', [24, 36, 48]),
        ('full_system', 'Full System Replacement Warranty', [24, 36, 48])
    ]
    w_val, w_cue, w_months_list = warranty_options[(digest(seed, n, 'warranty')[0] + n) % len(warranty_options)]
    warranty_months = w_months_list[(digest(seed, n, 'wmonths')[0] + n) % len(w_months_list)]
    compliance_options = [
        ('iso_17025', 'ISO/IEC 17025 Accredited Calibration'),
        ('iso_17025', 'ISO-17025 Testing Standard'),
        ('glp_gmp', 'Good Laboratory Practice / GMP Validated'),
        ('glp_gmp', 'GLP/GMP Ready'),
        ('ce_ivd', 'In Vitro Diagnostic CE Marked'),
        ('ce_ivd', 'CE-IVD Certified'),
        ('rohs_reach', 'RoHS and REACH Compliant'),
        ('rohs_reach', 'Hazardous Substance Directive Compliant'),
        ('none', 'Unregulated General Lab Equipment'),
        ('none', 'Standard Industrial Spec')
    ]
    c_val, c_cue = compliance_options[(digest(seed, n, 'compliance')[0] + n) % len(compliance_options)]
    hazmat_options = [
        ('non_hazardous', 'Non-hazardous scientific device'),
        ('non_hazardous', 'No special transport restrictions'),
        ('class_7_radioactive', 'Class 7 Radioactive Tracer Source'),
        ('class_7_radioactive', 'Radioisotope Package'),
        ('class_8_corrosive', 'Class 8 Corrosive Reagent System'),
        ('class_8_corrosive', 'Corrosive Liquid Included'),
        ('class_9_misc_dry_ice', 'Class 9 Dry Ice Refrigeration'),
        ('class_9_misc_dry_ice', 'UN 1845 Carbon Dioxide Solid')
    ]
    h_val, h_cue = hazmat_options[(digest(seed, n, 'hazmat')[0] + n) % len(hazmat_options)]
    comm_options = [
        ('email', 'Email Dispatch'),
        ('email', 'Electronic Mail Advisory'),
        ('customer_portal', 'Buyer Enterprise Portal'),
        ('customer_portal', 'Client Portal Notification'),
        ('electronic_data_interchange', 'EDI 856 ASN Notice'),
        ('electronic_data_interchange', 'Automated EDI Transmission')
    ]
    cm_val, cm_cue = comm_options[(digest(seed, n, 'comm')[0] + n) % len(comm_options)]
    facts = {
        'order_id': order_id,
        'customer_name': name,
        'customer_contact_email': email,
        'dispatch_date': dispatch_date,
        'transit_days': transit_days,
        'delivery_status_cue': status_val,
        'shipping_carrier': carrier,
        'tracking_reference': tracking,
        'service_tier': st_val,
        'service_sla_hours': sla,
        'service_duration_months': dur,
        'warranty_type': w_val,
        'warranty_months': warranty_months,
        'compliance_cert': c_val,
        'hazmat_class': h_val,
        'comm_channel': cm_val
    }
    cues = {
        'delivery_status_cue': status_cue,
        'service_tier': st_cue,
        'warranty_type': w_cue,
        'compliance_cert': c_cue,
        'hazmat_class': h_cue,
        'comm_channel': cm_cue
    }
    return facts, cues

def make_input(tidx, facts, cues):
    oid = facts['order_id']
    cust = facts['customer_name']
    email = facts['customer_contact_email']
    dd = facts['dispatch_date']
    td = facts['transit_days']
    carrier = facts['shipping_carrier']
    tracking = facts['tracking_reference']
    sla = facts['service_sla_hours']
    dur = facts['service_duration_months']
    wm = facts['warranty_months']
    status_cue = cues['delivery_status_cue']
    service_cue = cues['service_tier']
    warranty_cue = cues['warranty_type']
    compliance_cue = cues['compliance_cert']
    hazmat_cue = cues['hazmat_class']
    comm_cue = cues['comm_channel']
    if tidx == 0:
        return (
            'DISPATCH AND SERVICE ADVISORY\n'
            f'Prepared for {cust} concerning sales order {oid}.\n'
            f'The consignment moves under {carrier} bill of lading {tracking}. Scheduled dispatch is {dd}. Current movement is {status_cue}. Estimated transit is {td} days.\n'
            f'Coverage: {service_cue}; response commitment {sla} hours across {dur} months. Warranty: {warranty_cue} for {wm} months.\n'
            f'Regulatory file: {compliance_cue}. Transport class: {hazmat_cue}.\n'
            f'Notice channel: {comm_cue}. Contact: {email}.\n'
        )
    if tidx == 1:
        return (
            'SHIPPING AND SERVICE SCHEDULE PACKET\n'
            f'Account: {cust}. Reference: {oid}. Buyer contact: {email}.\n'
            f'Carrier: {carrier}. Tracking or bill of lading: {tracking}. Dispatch date: {dd}. Transit estimate: {td} days. Status note: {status_cue}.\n'
            f'Service agreement: {service_cue}. SLA response: {sla} hours. Term: {dur} months.\n'
            f'Warranty classification: {warranty_cue}. Warranty term: {wm} months.\n'
            f'Compliance: {compliance_cue}. Hazard note: {hazmat_cue}. Transmission: {comm_cue}.\n'
        )
    if tidx == 2:
        return (
            'CUSTOMER PORTAL MESSAGE\n'
            f'To {cust}, order {oid} is moving with {carrier} under reference {tracking}.\n'
            f'Planned dispatch: {dd}. Estimated transit: {td} days. Delivery progression: {status_cue}.\n'
            f'Your service level is {service_cue}, with a {sla} hour response target and a {dur} month term.\n'
            f'Product warranty is {warranty_cue} for {wm} months. Accreditation: {compliance_cue}. Shipping hazard: {hazmat_cue}.\n'
            f'This message is delivered by {comm_cue}. Reply contact: {email}.\n'
        )
    if tidx == 3:
        return (
            'EDI 856 ASN NOTICE SUMMARY\n'
            f'Buyer: {cust}. Order: {oid}. Contact address: {email}.\n'
            f'Shipment: {carrier}, reference {tracking}, dispatch {dd}, transit {td} days, condition {status_cue}.\n'
            f'Contract terms: {service_cue}, response {sla} hours, duration {dur} months.\n'
            f'Warranty: {warranty_cue}, {wm} months. Regulatory: {compliance_cue}. Hazard code note: {hazmat_cue}.\n'
            f'Advisory sent via {comm_cue}.\n'
        )
    if tidx == 4:
        return (
            'WORK ORDER PACKET\n'
            f'Customer {cust} placed order {oid}; contact {email}.\n'
            f'Line item dispatch: {carrier} tracking {tracking}, scheduled {dd}, transit {td} days, status {status_cue}.\n'
            f'Service line: {service_cue}; response {sla} hours; term {dur} months.\n'
            f'Warranty line: {warranty_cue}; coverage {wm} months.\n'
            f'Compliance line: {compliance_cue}. Hazard line: {hazmat_cue}. Communication line: {comm_cue}.\n'
        )
    if tidx == 5:
        return (
            'DELIVERY LOG ENTRY\n'
            f'Entry for {cust}, order {oid}, contact {email}.\n'
            f'Carrier {carrier} logged reference {tracking}. Dispatch {dd}. Transit estimate {td} days. Movement note {status_cue}.\n'
            f'Service contract note {service_cue}; response {sla} hours; duration {dur} months.\n'
            f'Warranty note {warranty_cue}; period {wm} months. Compliance note {compliance_cue}. Hazard note {hazmat_cue}. Channel note {comm_cue}.\n'
        )
    if tidx == 6:
        return (
            'COMMERCIAL INVOICE AND SERVICE SCHEDULE EXCERPT\n'
            f'Invoice for {cust}, order {oid}, buyer contact {email}.\n'
            f'Freight terms: {carrier}, bill of lading {tracking}, dispatch {dd}, transit {td} days, status {status_cue}.\n'
            f'Service schedule: {service_cue}, {sla} hour response, {dur} month term.\n'
            f'Warranty schedule: {warranty_cue}, {wm} months. Compliance schedule: {compliance_cue}. Transport schedule: {hazmat_cue}. Notice schedule: {comm_cue}.\n'
        )
    if tidx == 7:
        return (
            'ORDER ACKNOWLEDGMENT LETTER\n'
            f'Dear {cust}, we acknowledge order {oid}. Your contact of record is {email}.\n'
            f'The shipment will move by {carrier} with tracking {tracking}. Dispatch is set for {dd}; estimated transit is {td} days. Status is {status_cue}.\n'
            f'Service coverage is {service_cue} with {sla} hour response and {dur} month duration. Warranty coverage is {warranty_cue} for {wm} months.\n'
            f'Compliance documentation is {compliance_cue}. Transport classification is {hazmat_cue}. We are informing you through {comm_cue}.\n'
        )
    if tidx == 8:
        return (
            'VENDOR DISPATCH BULLETIN\n'
            f'Bulletin for {cust} on order {oid}; contact {email}.\n'
            f'Dispatch bulletin: {carrier}, reference {tracking}, date {dd}, transit {td} days, status {status_cue}.\n'
            f'Service bulletin: {service_cue}, response {sla} hours, term {dur} months.\n'
            f'Warranty bulletin: {warranty_cue}, {wm} months. Compliance bulletin: {compliance_cue}. Hazard bulletin: {hazmat_cue}. Channel bulletin: {comm_cue}.\n'
        )
    if tidx == 9:
        return (
            'CUSTOMER SERVICE CONTRACT SUMMARY MEMO\n'
            f'Memo to {cust} regarding {oid}. Contact: {email}.\n'
            f'Delivery schedule: {carrier} reference {tracking}, dispatch {dd}, transit {td} days, progression {status_cue}.\n'
            f'Service contract: {service_cue}, response {sla} hours, duration {dur} months.\n'
            f'Warranty: {warranty_cue}, {wm} months. Other product information: {compliance_cue}; {hazmat_cue}. Notice transmitted by {comm_cue}.\n'
        )
    return ''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        facts, cues = make_facts(args.seed, n)
        tidx = (digest(args.seed, n, 'tpl')[0] + n) % 10
        inp = make_input(tidx, facts, cues)
        row = {
            'id': f'v-997-{n:02d}',
            'sample_no': 997,
            'input': inp,
            'facts': facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
