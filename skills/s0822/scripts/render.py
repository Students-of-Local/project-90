import argparse
import json
import re
import sys
from datetime import datetime, timedelta

FMT = "%Y-%m-%dT%H:%M:%SZ"
TYPES = ("research_subject", "clinical_patient")


def fail(msg):
    print("FIX: " + msg)
    return 1


def load(text):
    text = text.strip()
    if not text:
        raise ValueError("reply is empty; output one JSON object")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        raise ValueError("reply is not valid JSON; output one JSON object only")


def to_int(v, name, lo):
    if isinstance(v, bool):
        raise ValueError(name + " must be an integer")
    if isinstance(v, float) and v == int(v):
        v = int(v)
    if isinstance(v, str) and re.fullmatch(r"\d+", v.strip()):
        v = int(v.strip())
    if not isinstance(v, int):
        raise ValueError(name + " must be a plain integer number of minutes")
    if v < lo:
        raise ValueError(name + " must be at least " + str(lo))
    return v


def build(data):
    if not isinstance(data, dict):
        raise ValueError("reply must be a JSON object")
    for k in ("subject_name", "subject_type", "scanner", "start_time", "scan_minutes", "prep_minutes"):
        if k not in data:
            raise ValueError("missing field " + k)
    name = data["subject_name"]
    scanner = data["scanner"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("subject_name must be a non-empty string")
    if not isinstance(scanner, str) or not scanner.strip():
        raise ValueError("scanner must be a non-empty string")
    st = data["subject_type"]
    if st not in TYPES:
        raise ValueError("subject_type must be research_subject or clinical_patient")
    s = data["start_time"]
    if not isinstance(s, str):
        raise ValueError("start_time must be a string like 2026-03-14T09:00:00Z")
    try:
        start = datetime.strptime(s.strip(), FMT)
    except Exception:
        raise ValueError("start_time must look like YYYY-MM-DDTHH:MM:SSZ (the window start)")
    scan = to_int(data["scan_minutes"], "scan_minutes", 1)
    prep = to_int(data["prep_minutes"], "prep_minutes", 0)
    out = {
        "subject_name": name,
        "subject_type": st,
        "scanner": scanner,
        "prep_start_time": (start - timedelta(minutes=prep)).strftime(FMT),
        "start_time": start.strftime(FMT),
        "end_time": (start + timedelta(minutes=scan)).strftime(FMT),
    }
    return out


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        data = load(text)
        out = build(data)
        print(json.dumps(out))
        return 0
    except SystemExit:
        return fail("call render.py with --input <file>")
    except ValueError as e:
        return fail(str(e))
    except Exception as e:
        return fail("could not process reply: " + str(e))


if __name__ == "__main__":
    try:
        code = main()
    except BaseException:
        print("FIX: unexpected error; output one valid JSON object")
        code = 1
    sys.exit(1 if code else 0)
