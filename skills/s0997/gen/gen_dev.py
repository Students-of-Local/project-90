import argparse
import hashlib
import json
import sys


def get_hash_int(seed, n, salt=""):
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode("utf-8")).hexdigest()
    return int(h, 16)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()

    seed = args.seed
    per_task = args.per_task
    sample_no = 997

    # Pools of data for variety
    orgs = [
        ("Advanced Genomics Institute", "logistics@adgenomics.org"),
        ("Nexus Materials Core Facility", "operations@nexusmaterials.edu"),
        ("Apex Precision BioLabs", "receiving@apexbio.com"),
        ("Cascade Analytical Instruments Lab", "procurement@cascadeanalytica.org"),
        ("Starlight Molecular Therapeutics", "materials@starlightmol.com"),
        ("Vanguard Clinical Pathology", "supplychain@vanguardpath.net"),
        ("Horizon Particle Physics Center", "inventory@horizonphysics.ac.uk"),
        ("BioSynthetix Research Group", "labops@biosynthetix.io"),
        ("Frontier Forensic Science Bureau", "orders@frontierforensics.gov"),
        ("Zenith Environmental Testing Lab", "qa@zenithenv.com"),
        ("Alpha Nanotech Laboratories", "inbound@alphananotech.org"),
        ("Sovereign Biochemical Institute", "purchasing@sovereignbio.edu"),
    ]

    carriers = [
        ("BioSpeed Logistics", "BS"),
        ("Apex Secure Freight", "ASF"),
        ("Global Courier Express", "GCX"),
        ("CryoTrans Specialist Cargo", "CTSC"),
        ("Quantum Priority Freight", "QPF"),
        ("ThermoFleet Distribution", "TFD"),
    ]

    delivery_cues = [
        ("on_schedule", ["on schedule", "normal transit", "standard timeline"]),
        ("delayed", ["carrier delay", "customs hold", "weather delay", "delayed"]),
        ("expedited", ["rush shipment", "express courier", "priority overnight", "expedited"]),
    ]

    service_tiers = [
        ("basic", ["Standard Tech Support", "Basic Tier"], [24, 48]),
        ("preventive_maintenance", ["Scheduled Maintenance", "Preventive Maintenance Package"], [12, 24]),
        ("comprehensive_calibration", ["NIST Traceable Calibration", "Full Comprehensive Calibration"], [4, 8]),
        ("none", ["No Service Contract", "Waived Service Package"], [0]),
    ]

    warranty_types = [
        ("manufacturer_standard", ["Factory Warranty", "Standard OEM Warranty"], [12, 24]),
        ("extended_limited", ["Extended Parts Warranty", "Limited Component Warranty"], [24, 36]),
        ("full_system", ["Total System Assurance", "Full System Replacement Warranty"], [36, 48, 60]),
    ]

    compliance_certs = [
        ("iso_17025", ["ISO/IEC 17025 Accredited Calibration", "ISO-17025 Testing Standard"]),
        ("glp_gmp", ["Good Laboratory Practice / GMP Validated", "GLP/GMP Ready"]),
        ("ce_ivd", ["In Vitro Diagnostic CE Marked", "CE-IVD Certified"]),
        ("rohs_reach", ["RoHS and REACH Compliant", "Hazardous Substance Directive Compliant"]),
        ("none", ["Unregulated General Lab Equipment", "Standard Industrial Spec"]),
    ]

    hazmat_classes = [
        ("non_hazardous", ["Non-hazardous scientific device", "No special transport restrictions"]),
        ("class_7_radioactive", ["Class 7 Radioactive Tracer Source", "Radioisotope Package"]),
        ("class_8_corrosive", ["Class 8 Corrosive Reagent System", "Corrosive Liquid Included"]),
        ("class_9_misc_dry_ice", ["Class 9 Dry Ice Refrigeration", "UN 1845 Carbon Dioxide Solid"]),
    ]

    comm_channels = [
        ("email", ["Email Dispatch", "Electronic Mail Advisory"]),
        ("customer_portal", ["Buyer Enterprise Portal", "Client Portal Notification"]),
        ("electronic_data_interchange", ["EDI 856 ASN Notice", "Automated EDI Transmission"]),
    ]

    instruments = [
        "High-Performance Liquid Chromatograph Model HPLC-400",
        "Automated Cryogenic Tissue Storage System XT-20",
        "Inductively Coupled Plasma Mass Spectrometer ICP-MS-88",
        "Multiphoton Confocal Imaging Microscope Z-Scan",
        "Benchtop Flow Cytometry Analyzer FC-550",
        "High-Throughput Next-Gen Sequencer NGS-9000",
        "Ultra-Low Temperature Freezer Matrix -86C",
        "Quadrupole Time-of-Flight Mass Spectrometer Q-TOF-3",
    ]

    for i in range(per_task):
        case_id = f"d-s{seed}-t997-{i:02d}"
        h_idx = get_hash_int(seed, i, "base")

        cust_idx = (h_idx + i) % len(orgs)
        cust_name, cust_email = orgs[cust_idx]

        car_idx = (h_idx // 3 + i) % len(carriers)
        carrier_name, car_code = carriers[car_idx]
        tracking_num = 100000 + (h_idx % 899999)
        tracking_ref = f"{car_code}-{tracking_num}"

        po_num = 1000 + ((h_idx // 7 + i * 13) % 9000)
        order_id = f"ORD-SCIENTIFIC-{po_num}"

        month = 1 + (h_idx % 12)
        day = 1 + ((h_idx // 12) % 27)
        dispatch_date = f"2026-{month:02d}-{day:02d}"
        transit_days = 2 + (h_idx % 6)

        deliv_obj = delivery_cues[(h_idx + i) % len(delivery_cues)]
        delivery_status_cue = deliv_obj[0]
        deliv_cue_phrase = deliv_obj[1][(h_idx // 2) % len(deliv_obj[1])]

        svc_obj = service_tiers[(h_idx + i * 2) % len(service_tiers)]
        service_tier = svc_obj[0]
        svc_phrase = svc_obj[1][(h_idx // 5) % len(svc_obj[1])]
        sla_choices = svc_obj[2]
        service_sla_hours = sla_choices[(h_idx // 3) % len(sla_choices)]
        service_duration_months = 0 if service_tier == "none" else (6 if (i % 2 == 0) else 12)

        warr_obj = warranty_types[(h_idx + i * 3) % len(warranty_types)]
        warranty_type = warr_obj[0]
        warr_phrase = warr_obj[1][(h_idx // 4) % len(warr_obj[1])]
        warr_choices = warr_obj[2]
        warranty_months = warr_choices[(h_idx // 7) % len(warr_choices)]

        comp_obj = compliance_certs[(h_idx + i * 4) % len(compliance_certs)]
        compliance_cert = comp_obj[0]
        comp_phrase = comp_obj[1][(h_idx // 6) % len(comp_obj[1])]

        haz_obj = hazmat_classes[(h_idx + i * 5) % len(hazmat_classes)]
        hazmat_class = haz_obj[0]
        haz_phrase = haz_obj[1][(h_idx // 8) % len(haz_obj[1])]

        comm_obj = comm_channels[(h_idx + i * 6) % len(comm_channels)]
        comm_channel = comm_obj[0]
        comm_phrase = comm_obj[1][(h_idx // 9) % len(comm_obj[1])]

        inst = instruments[(h_idx + i) % len(instruments)]

        # Format number variants
        value_num = 125000 + (h_idx % 75000)
        if i % 2 == 0:
            value_str = f"${value_num:,}"
            weight_str = f"{1200 + (h_idx % 400):,} lbs"
        else:
            value_str = f"${value_num}"
            weight_str = f"{1200 + (h_idx % 400)} lbs"

        facts = {
            "order_id": order_id,
            "customer_name": cust_name,
            "customer_contact_email": cust_email,
            "dispatch_date": dispatch_date,
            "transit_days": transit_days,
            "delivery_status_cue": delivery_status_cue,
            "shipping_carrier": carrier_name,
            "tracking_reference": tracking_ref,
            "service_tier": service_tier,
            "service_sla_hours": service_sla_hours,
            "service_duration_months": service_duration_months,
            "warranty_type": warranty_type,
            "warranty_months": warranty_months,
            "compliance_cert": compliance_cert,
            "hazmat_class": hazmat_class,
            "comm_channel": comm_channel,
        }

        layout_style = (i + seed) % 3

        if layout_style == 0:
            # Style 0: Customer name first / Manifest & Work Order style packet
            input_text = (
                f"{cust_name} - SCIENTIFIC SALES & FULFILLMENT ADVISORY FILE\n"
                f"=================================================================\n"
                f"DOCUMENT REFERENCE: Technical Sales Order Advisory Packet\n"
                f"Sales Order identifier: {order_id}\n"
                f"Purchasing Enterprise Account: {cust_name}\n"
                f"Buyer Contact Recipient Email: {cust_email}\n"
                f"Purchased Instrument System: {inst}\n"
                f"Contract Valuation: {value_str} (Gross Weight: {weight_str})\n\n"
                f"SECTION 1: LOGISTICS & SHIPMENT TRACKING DISPATCH\n"
                f"-----------------------------------------------------------------\n"
                f"Carrier Partner: {carrier_name}\n"
                f"Tracking / Consignment Number: {tracking_ref}\n"
                f"Warehouse Outbound Dispatch Date: {dispatch_date}\n"
                f"Projected Shipping Route Duration: {transit_days} transit days\n"
                f"Operational Transit Progression Cue: {deliv_cue_phrase}\n\n"
                f"SECTION 2: TECHNICAL SERVICE LEVEL AGREEMENT & CONTRACT\n"
                f"-----------------------------------------------------------------\n"
                f"Contracted Service Level Package: {svc_phrase}\n"
                f"Guaranteed Technical Helpdesk Response Window: {service_sla_hours} hours\n"
                f"Total Service Agreement Term: {service_duration_months} months\n\n"
                f"SECTION 3: WARRANTY COVERAGE & REGULATORY ACCREDITATION\n"
                f"-----------------------------------------------------------------\n"
                f"Equipment Warranty Classification: {warr_phrase}\n"
                f"Warranty Period Coverage Limit: {warranty_months} months from fulfillment\n"
                f"Laboratory Regulatory Standard: {comp_phrase}\n"
                f"Transport Hazard Class Designation: {haz_phrase}\n\n"
                f"SECTION 4: CLIENT ADVISORY NOTIFICATION SPECIFICATION\n"
                f"-----------------------------------------------------------------\n"
                f"Mandated Advisory Outbound Channel: {comm_phrase}\n"
                f"Action Required: Sales representative must notify customer of estimated arrival,\n"
                f"service maintenance contract coverage, warranty terms, and regulatory compliance notices."
            )
        elif layout_style == 1:
            # Style 1: Running prose / Sales Representative Briefing Memo
            input_text = (
                f"CONFIDENTIAL SALES MEMORANDUM // PRODUCT DELIVERY & SERVICE BRIEFING\n\n"
                f"Regarding Sales Order {order_id}, prepared by Technical Accounts Sales Desk.\n"
                f"We are issuing this briefing to inform our client, {cust_name}, regarding\n"
                f"the fulfillment logistics, warranty protections, and service agreements for their recent acquisition\n"
                f"of the {inst}. All direct operational communications should route to primary recipient\n"
                f"{cust_email} via designated channel {comm_phrase}.\n\n"
                f"Logistics Status Summary:\n"
                f"Outbound freight has been assigned to designated logistics carrier {carrier_name}\n"
                f"under master tracking reference {tracking_ref}. The physical equipment has a scheduled\n"
                f"dispatch date of {dispatch_date}, with standard transportation estimated at {transit_days} transit days.\n"
                f"Carrier monitoring indicates that the transit pipeline is currently {deliv_cue_phrase}.\n"
                f"Declared commercial valuation stands at {value_str} with freight load calculated at {weight_str}.\n\n"
                f"Support, Maintenance & Warranty Terms:\n"
                f"The purchasing enterprise has contracted for the {svc_phrase}, establishing an active SLA term of\n"
                f"{service_duration_months} months with guaranteed response turnaround within {service_sla_hours} hours.\n"
                f"Furthermore, hardware integrity is protected under our {warr_phrase} for a duration of\n"
                f"{warranty_months} months post-delivery.\n\n"
                f"Regulatory Accreditation & Handling Requirements:\n"
                f"The shipped laboratory apparatus has completed factory certification under {comp_phrase}.\n"
                f"Handling crews and receiving technicians must note that shipment involves: {haz_phrase}.\n"
                f"Please prepare the comprehensive customer notification schedule accordingly."
            )
        else:
            # Style 2: Tabular / Structured Register Layout
            input_text = (
                f"COMMERCIAL TECHNICAL SALES FULFILLMENT REGISTER\n"
                f"RECORD RUN ID: #REG-2026-T997-V{i}\n"
                f"========================================================================================\n"
                f"| FIELD ATTRIBUTE              | REGISTER ENTRY VALUE                                  |\n"
                f"+------------------------------+-------------------------------------------------------+\n"
                f"| Master PO / Order Ref        | {order_id:<53} |\n"
                f"| Purchasing Entity            | {cust_name:<53} |\n"
                f"| Authorized Buyer Contact     | {cust_email:<53} |\n"
                f"| Hardware Model Description   | {inst:<53} |\n"
                f"| Net Asset Value / Qty Weight | {value_str} / {weight_str:<41} |\n"
                f"| Designated Logistics Partner | {carrier_name:<53} |\n"
                f"| Waybill / Tracking Num       | {tracking_ref:<53} |\n"
                f"| Scheduled Dispatch Date      | {dispatch_date:<53} |\n"
                f"| Transit Duration Days        | {transit_days} transit days{' ' * 39} |\n"
                f"| Freight Milestone Indicator  | {deliv_cue_phrase:<53} |\n"
                f"| Service Support Contract     | {svc_phrase:<53} |\n"
                f"| Contract Duration Window     | {service_duration_months} months{' ' * 45} |\n"
                f"| SLA Helpdesk Target          | {service_sla_hours} hours{' ' * 46} |\n"
                f"| Product Warranty Class       | {warr_phrase:<53} |\n"
                f"| Warranty Coverage Period     | {warranty_months} months{' ' * 45} |\n"
                f"| Standard / Compliance Cert   | {comp_phrase:<53} |\n"
                f"| Hazardous Materials Review   | {haz_phrase:<53} |\n"
                f"| Transmittal Notice Channel   | {comm_phrase:<53} |\n"
                f"+------------------------------+-------------------------------------------------------+\n"
                f"Notice: Representative must inform customer of delivery timetable, service terms, and warranties."
            )

        row = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
