from __future__ import annotations

import argparse
import json
import re
import sys

SOURCE = {
    "bank_statement": "bank",
    "cancelled_check": "bank",
    "wire_record": "bank",
    "invoice": "vendor",
    "payroll_register": "client_accounting",
    "general_ledger": "client_accounting",
    "expense_report": "client_accounting",
    "tax_return": "tax_authority",
}
NOT_FINANCIAL = ("email", "meeting_notes")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


class Bad(Exception):
    pass


def norm_name(s):
    s = re.sub(r"\s+", " ", s.strip())
    s = s.rstrip(".,;: ")
    return s.casefold()


def norm_key(s):
    return re.sub(r"[\s\-]+", "_", s.strip().lower())


def parse(text):
    text = text.strip()
    if not text:
        raise Bad("the reply is empty; send one JSON object with subject_name, related_parties, scope_start, scope_end, documents")
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise Bad("the reply is not a JSON object")
    try:
        obj = json.loads(text[start:end + 1])
    except Exception:
        raise Bad("the reply is not valid JSON; send one JSON object only")
    if not isinstance(obj, dict):
        raise Bad("the reply must be a JSON object")
    return obj


def need_str(d, key, where):
    v = d.get(key)
    if not isinstance(v, str) or not v.strip():
        raise Bad("%s must have a non-empty string field '%s'" % (where, key))
    return v.strip()


def need_date(d, key, where):
    v = need_str(d, key, where)
    if not DATE_RE.fullmatch(v):
        raise Bad("%s field '%s' must be YYYY-MM-DD, got '%s'" % (where, key, v))
    return v


def build(obj):
    subject = need_str(obj, "subject_name", "reply")
    parties = obj.get("related_parties")
    if not isinstance(parties, list) or not all(isinstance(p, str) for p in parties):
        raise Bad("related_parties must be a list of name strings (use [] if none)")
    allowed = {norm_name(subject)} | {norm_name(p) for p in parties}
    start = need_date(obj, "scope_start", "reply")
    end = need_date(obj, "scope_end", "reply")
    docs = obj.get("documents")
    if not isinstance(docs, list) or not docs:
        raise Bad("documents must be a non-empty list with one entry per tracker row")
    out = []
    count = 0
    for i, d in enumerate(docs):
        where = "documents[%d]" % i
        if not isinstance(d, dict):
            raise Bad("%s must be an object" % where)
        doc_id = need_str(d, "doc_id", where)
        dtype = norm_key(need_str(d, "doc_type", where))
        if dtype == "wire_transfer_record":
            dtype = "wire_record"
        holder = need_str(d, "holder", where)
        ddate = need_date(d, "doc_date", where)
        status = norm_key(need_str(d, "status", where))
        if status in ("received", "on_file"):
            status = "in_file"
        elif status in ("outstanding", "not_yet_obtained"):
            status = "not_in_file"
        if dtype not in SOURCE and dtype not in NOT_FINANCIAL:
            raise Bad("%s doc_type '%s' is not one of the allowed values" % (where, dtype))
        if status not in ("in_file", "not_in_file"):
            raise Bad("%s status must be in_file or not_in_file" % where)
        if dtype in NOT_FINANCIAL or norm_name(holder) not in allowed or ddate < start or ddate > end:
            action, source = "exclude", "none"
        elif status == "in_file":
            action, source = "already_held", "none"
        else:
            action, source = "gather", SOURCE[dtype]
            count += 1
        out.append({"doc_id": doc_id, "action": action, "source": source})
    return {"documents": out, "gather_count": count}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        try:
            with open(args.input, encoding="utf-8") as f:
                text = f.read()
        except Exception:
            print("FIX: could not read the reply file")
            return 1
        result = build(parse(text))
        print(json.dumps(result))
        return 0
    except Bad as e:
        print("FIX: " + str(e))
        return 1
    except SystemExit:
        print("FIX: bad command line")
        return 1
    except Exception:
        print("FIX: the reply could not be processed; send one JSON object in the documented shape")
        return 1


if __name__ == "__main__":
    sys.exit(main())
