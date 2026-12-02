import argparse
import hashlib
import json
import sys

CUES = {
    "on_time_delivery_rate": ["on-time delivery rate", "on time delivery", "OTD rate"],
    "order_fulfillment_rate": ["order fulfillment rate", "fill rate", "order fill rate"],
    "inventory_turns": ["inventory turns", "inventory turnover", "turnover ratio"],
    "defect_percentage": ["defect percentage", "defect rate percent", "percent defective"],
    "average_defects_per_unit": ["average defects per unit", "average defect count", "mean defects per unit"],
}

TASK_CONFIG = {
    159: {
        "task_id": "15902",
        "allowed_types": ["on_time_delivery_rate", "order_fulfillment_rate", "inventory_turns"],
    },
    1435: {
        "task_id": "20303",
        "allowed_types": ["defect_percentage", "average_defects_per_unit"],
    },
}

TEMPLATES = {
    "on_time_delivery_rate": [
        "Operations Report for log {metric_id}: We tracked {num} on-time shipments out of {den} total shipments to calculate the {cue}.",
        "Shipment evaluation #{metric_id}: Out of {den} consignments dispatched, {num} arrived on schedule. Determine the {cue}.",
        "Logistics metric record {metric_id} notes {num} successful timely deliveries among {den} total dispatches to evaluate {cue}.",
        "Tracking record {metric_id} - Total shipments recorded: {den}. Successful on-time shipments: {num}. Please compute the {cue}.",
        "Facility status {metric_id}: Monitored {num} on-time dispatches across {den} total freight orders for measuring {cue}.",
    ],
    "order_fulfillment_rate": [
        "Fulfillment report {metric_id}: The distribution center fulfilled {num} orders out of {den} placed orders to compute the {cue}.",
        "Warehouse audit {metric_id}: Out of {den} customer purchase requests received, {num} were fulfilled completely. Find the {cue}.",
        "Distribution log {metric_id} shows {num} fulfilled shipments from a total requirement of {den} orders for calculating {cue}.",
        "Order management summary {metric_id}: Received {den} total customer orders, successfully processed and fulfilled {num}. Assess the {cue}.",
        "Weekly dispatch review {metric_id}: {num} fulfilled requests against {den} total client orders recorded. Calculate {cue}.",
    ],
    "inventory_turns": [
        "Financial review {metric_id}: Annual Cost of Goods Sold is recorded at {num} against an average inventory value of {den} to establish the {cue}.",
        "Inventory ledger {metric_id}: With COGS reaching {num} and holding an average inventory worth {den}, compute the {cue}.",
        "Supply chain audit {metric_id} indicates total cost of sales of {num} alongside {den} in mean inventory balance for the {cue}.",
        "Fiscal analysis {metric_id}: Calculated goods cost totaled {num} whereas average inventory on hand was {den}. Compute {cue}.",
        "Annual operations assessment {metric_id}: With total COGS reported as {num} and average inventory at {den}, determine {cue}.",
    ],
    "defect_percentage": [
        "Quality control inspection {metric_id}: Technicians detected {num} defective units during an inspection run of {den} total manufactured pieces. Compute the {cue}.",
        "Batch assurance audit {metric_id}: Among {den} examined items, exactly {num} were identified as defective parts. Determine the {cue}.",
        "QA station log {metric_id} reports {num} non-conforming parts discovered out of {den} inspected products to establish the {cue}.",
        "Production line check {metric_id}: Checked a sample batch of {den} units, discovering {num} flawed items. Evaluate the {cue}.",
        "Inspection log sheet {metric_id}: A total of {den} components were reviewed, showing {num} defective items. Find the {cue}.",
    ],
    "average_defects_per_unit": [
        "Defect analysis report {metric_id}: QA recorded a cumulative count of {num} flaws across {den} inspected assemblies. Compute the {cue}.",
        "Testing summary sheet {metric_id}: Across {den} finished units inspected, auditors tallied {num} total blemishes to measure the {cue}.",
        "Reliability lab log {metric_id} details {num} observed defect instances encountered over {den} tested devices for the {cue}.",
        "Manufacturing defect log {metric_id}: Observed {num} total flaw occurrences while evaluating {den} finished boards. Calculate {cue}.",
        "Component audit {metric_id}: Total defects recorded reached {num} across {den} sampling units. Determine the {cue}.",
    ],
}


def get_hash_int(seed: int, sample_no: int, index: int, offset: int = 0) -> int:
    h = hashlib.sha256(f"{seed}-{sample_no}-{index}-{offset}".encode()).hexdigest()
    return int(h, 16)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    seed = args.seed
    n_cases = args.per_task

    for sample_no in [159, 1435]:
        cfg = TASK_CONFIG[sample_no]
        allowed_types = cfg["allowed_types"]

        for i in range(n_cases):
            case_id = f"d-s{seed}-t{sample_no}-{i:02d}"
            metric_id = f"MET-{sample_no}-{seed}{i}"

            # Pick metric type ensuring diversity across cases
            type_idx = (seed * n_cases + i) % len(allowed_types)
            mtype = allowed_types[type_idx]

            # Pick cue phrase
            cue_list = CUES[mtype]
            cue_idx = get_hash_int(seed, sample_no, i, 1) % len(cue_list)
            cue = cue_list[cue_idx]

            # Generate numbers
            rnd_val = get_hash_int(seed, sample_no, i, 2)
            if mtype in ["on_time_delivery_rate", "order_fulfillment_rate"]:
                den = 200 + (rnd_val % 800)
                num = int(den * (0.80 + ((rnd_val >> 10) % 20) / 100.0))
            elif mtype == "inventory_turns":
                den = 50000 + ((rnd_val % 200) * 1000)
                turns_factor = 3 + ((rnd_val >> 8) % 8)
                num = den * turns_factor + ((rnd_val >> 16) % 10) * 1000
            elif mtype == "defect_percentage":
                den = 300 + (rnd_val % 700)
                num = 5 + ((rnd_val >> 10) % 45)
            else:  # average_defects_per_unit
                den = 50 + (rnd_val % 200)
                num = den + ((rnd_val >> 10) % (den * 2))

            # Pick template
            templates = TEMPLATES[mtype]
            tpl_idx = (seed + i) % len(templates)
            template = templates[tpl_idx]

            text = template.format(metric_id=metric_id, num=num, den=den, cue=cue)

            facts = {
                "metric_id": metric_id,
                "metric_type": mtype,
                "numerator": num,
                "denominator": den,
            }

            row = {
                "id": case_id,
                "sample_no": sample_no,
                "input": text,
                "facts": facts,
            }
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
