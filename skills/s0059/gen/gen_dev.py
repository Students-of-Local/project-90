import argparse
import hashlib
import json
import sys


AREAS = [
    "Eastfield Basin",
    "Silver Creek Valley",
    "North Shore Aquifer",
    "Highland Reservoir Zone",
    "Clearwater District",
    "Pine River Watershed",
    "Oakridge Subbasin",
    "Canyon Springs Sector",
    "Green Valley Catchment",
    "Misty Mountain Watershed",
    "Sunny Plains District",
    "Cedar Creek Zone",
]

MEASURES_INFO = [
    ("water_use", "water use", "MGD"),
    ("water_use", "usage", "gallons per capita"),
    ("demand", "demand", "acre-feet"),
    ("quality", "quality", "NTU"),
]

TEMPLATES = [
    "Water Resource Monitoring Summary\nArea: {area}\nParameter: {cue}\nMeasured Reading: {reading} {unit}\nOperating Threshold: {threshold} {unit}\nDate of Record: {report_date}\nObservation: Recorded {cue} in {area} was documented on {report_date}.",
    "Regional Hydrological Report - {report_date}\nLocation: {area}\nAssessment item: {cue}\nCurrent level: {reading} {unit}\nStandard threshold: {threshold} {unit}\nStatus notes: Monitoring station registered {cue} of {reading} {unit} compared to baseline target {threshold} {unit}.",
    "SURVEILLANCE LOG: {area}\nTIMESTAMP: {report_date}\nVARIABLE: {cue}\nCURRENT VALUE: {reading} {unit}\nMAX/BASE THRESHOLD: {threshold} {unit}\nDetails: Routine assessment of {cue} conducted at {area}.",
    "Field Officer Report for {area}\nDate: {report_date}\nTracked Metric: {cue}\nObserved Reading: {reading} {unit}\nRegulatory Threshold: {threshold} {unit}\nSummary: Analysis confirms {cue} at {reading} {unit} on {report_date}.",
    "MEMORANDUM\nTo: Water Resource Division\nDate: {report_date}\nSubject: Monitoring for {area}\nEvaluation of local {cue} showed a reading of {reading} {unit}. The established threshold stands at {threshold} {unit}.",
    "District Water Ledger [{report_date}]\nZone Monitored: {area}\nMetric: {cue}\nSensor Reading: {reading} {unit}\nPermitted Threshold: {threshold} {unit}\nLog note: The measured {cue} at {area} was verified by the hydrologist.",
]


def get_hash_int(seed: int, sample_no: int, index: int) -> int:
    h = hashlib.sha256(f"{seed}-{sample_no}-{index}".encode("utf-8")).hexdigest()
    return int(h[:12], 16)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    sample_no = 59
    seed = args.seed
    n = args.per_task

    for i in range(n):
        val = get_hash_int(seed, sample_no, i)
        row_id = f"d-s{seed}-t{sample_no}-{i:02d}"

        area = AREAS[(val + i) % len(AREAS)]
        measure_type, cue, default_unit = MEASURES_INFO[(val >> 3) % len(MEASURES_INFO)]
        template = TEMPLATES[(val >> 6) % len(TEMPLATES)]

        # Generate reading and threshold
        if measure_type == "quality":
            reading = round(1.0 + ((val % 80) / 10.0), 2)
            threshold = round(2.0 + (((val >> 2) % 60) / 10.0), 2)
        else:
            reading = round(10.0 + ((val % 400) / 5.0), 2)
            threshold = round(15.0 + (((val >> 2) % 350) / 5.0), 2)

        # Generate date in YYYY-MM-DD
        month = 1 + ((val >> 4) % 12)
        day = 1 + ((val >> 8) % 28)
        year = 2025 + ((val >> 10) % 3)
        report_date = f"{year:04d}-{month:02d}-{day:02d}"

        input_text = template.format(
            area=area,
            cue=cue,
            reading=reading,
            threshold=threshold,
            unit=default_unit,
            report_date=report_date,
        )

        facts = {
            "area": area,
            "measure": measure_type,
            "reading": reading,
            "threshold": threshold,
            "report_date": report_date,
        }

        item = {
            "id": row_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts,
        }

        sys.stdout.write(json.dumps(item) + "\n")


if __name__ == "__main__":
    main()
