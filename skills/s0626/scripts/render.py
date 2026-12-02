from __future__ import annotations

import argparse
import json
import re
import sys

TOPICS = ["architectural history", "building technology", "urban design", "sustainable design", "architectural theory"]
AUTHORS = ["A. Ortega", "M. Lindqvist", "J. Achebe", "R. Sato", "T. Brandt"]
TITLES = ["Form and Measure", "Concrete Cities", "The Stressed Frame", "Light and Shelter", "Public Space Reconsidered"]


def fail(msg):
    print("FIX: " + msg)
    sys.exit(1)


def parse(text):
    text = text.strip()
    if not text:
        fail("the reply is empty; output one JSON object with course_topic, sources_needed and entries.")
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    a = text.find("{")
    b = text.rfind("}")
    if a != -1 and b > a:
        try:
            return json.loads(text[a:b + 1])
        except Exception:
            pass
    fail("the reply is not valid JSON; output only one JSON object.")


def build(data):
    if not isinstance(data, dict):
        fail("the reply must be a JSON object with course_topic, sources_needed and entries.")
    expected = {"course_topic", "sources_needed", "entries"}
    missing = expected - set(data)
    if missing:
        fail("missing key(s): " + ", ".join(sorted(missing)) + ".")
    extra = set(data) - expected
    if extra:
        fail("remove extra key(s): " + ", ".join(sorted(extra)) + ".")
    topic = data["course_topic"]
    if topic not in TOPICS:
        fail("course_topic must be exactly one of: " + ", ".join(TOPICS) + ".")
    n = data["sources_needed"]
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        fail("sources_needed must be a positive integer (the number of sources requested).")
    entries = data["entries"]
    if not isinstance(entries, list) or not entries:
        fail("entries must be a non-empty list of every candidate in input order.")
    out = []
    for i, e in enumerate(entries):
        if not isinstance(e, dict) or set(e) != {"author", "title", "year"}:
            fail("entry %d must have exactly author, title, year." % (i + 1))
        if e["author"] not in AUTHORS:
            fail("entry %d author must be one of: %s." % (i + 1, ", ".join(AUTHORS)))
        if e["title"] not in TITLES:
            fail("entry %d title must be one of: %s." % (i + 1, ", ".join(TITLES)))
        y = e["year"]
        if isinstance(y, bool) or not isinstance(y, int) or y < 1900 or y > 2030:
            fail("entry %d year must be an integer between 1900 and 2030." % (i + 1))
        out.append({"author": e["author"], "title": e["title"], "year": y})
    return {"course_topic": topic, "entries": out[:n]}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument("--input", required=True)
        args = ap.parse_args()
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
        result = build(parse(text))
        print(json.dumps(result))
        sys.exit(0)
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
        sys.exit(0 if code == 0 else 1)
    except Exception:
        print("FIX: could not read the reply; output one JSON object with course_topic, sources_needed and entries.")
        sys.exit(1)


main()
