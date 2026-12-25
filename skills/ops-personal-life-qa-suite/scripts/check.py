#!/usr/bin/env python3
"""Clean-room verifier for ops-personal-life-qa-suite."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

TITLE_MAP = {
    "Parent hands-free voice log transcript to timestamped feed/sleep CSV": "ops-omni-spoken-baby-feeding-log",
    "Voice note on pet medication/weight to exact dose mg & vet-log CSV": "ops-omni-spoken-pet-med-dose-log",
    "Post-run voice recap transcript to lap distances, split sec & RPE CSV": "ops-omni-spoken-run-lap-splits",
    "Gym set-by-set voice dictation to normalized lb/kg tonnage & RPE CSV": "ops-omni-spoken-lift-rpe-session",
    "Spoken meal diary transcript + USDA food table to calorie & macro CSV": "ops-omni-spoken-macro-meal-log",
    "Spoken pool/aquarium test dictation to pH, alkalinity & ppm log CSV": "ops-omni-spoken-water-chemistry",
    "Gas-pump voice memo to monotonic odometer, gallons*price==total CSV": "ops-omni-spoken-car-fuel-fillup",
    "Business trip voice expense recap to category-coded reimbursement CSV": "ops-omni-spoken-expense-reimburse",
    "Post-call consultant voice memo to 0.1h (6-min) rounded billing CSV": "ops-omni-spoken-client-timebill",
    "Move-in/out rental walkthrough dictation to room defect severity CSV": "ops-omni-spoken-property-walkthru",
    "Contractor punch-list voice walk transcript to trade & priority CSV": "ops-omni-spoken-home-inspect-punch",
    "Receiving dock damaged-freight voice note to SKU, qty & claim JSON": "ops-omni-spoken-warehouse-damage",
    "Market-farm harvest voice tally to crop, crate count & block weight CSV": "ops-omni-spoken-farm-harvest-log",
    "Factual voice intake memo (non-diagnostic) to med list & timeline JSON": "ops-omni-spoken-clinical-intake",
    "Teacher end-of-day voice note + roster CSV to factual parent-note CSV": "ops-omni-spoken-classroom-log",
    "Band rehearsal voice notes to song BPM, key & bar-number fix JSON": "ops-omni-spoken-music-rehearsal",
    "Voice memo rescheduling existing meetings + .ics to calendar diff JSON": "ops-omni-spoken-calendar-move",
    "Evening voice journal transcript to boolean & numeric habit tracker CSV": "ops-omni-spoken-habit-checkin",
    "Morning voice memo transcript to bedtime, wake time & net hours JSON": "ops-omni-spoken-sleep-log",
    "Pre-trip voice memo + existing packing JSON to add/remove item patch": "ops-omni-spoken-travel-pack-edit",
}
KNOWN = frozenset(TITLE_MAP.values())

SCHEMA: dict[str, dict[str, str]] = {
    "ops-omni-spoken-baby-feeding-log": {"baby_name": "str", "log_date": "str", "feeds": "str", "diaper_count": "int"},
    "ops-omni-spoken-pet-med-dose-log": {"pet_name": "str", "weight_kg_x10": "int", "dose_mg_per_kg_x10": "int", "doses_per_day": "int", "med_name": "str"},
    "ops-omni-spoken-run-lap-splits": {"runner_name": "str", "run_date": "str", "laps": "str", "rpe": "int"},
    "ops-omni-spoken-lift-rpe-session": {"athlete_name": "str", "session_date": "str", "sets": "str", "bodyweight_lb": "int"},
    "ops-omni-spoken-macro-meal-log": {"person_name": "str", "meal_date": "str", "items": "str", "calorie_target": "int"},
    "ops-omni-spoken-water-chemistry": {"site_name": "str", "sample_date": "str", "ph_x100": "int", "alkalinity_ppm": "int", "chlorine_ppm_x10": "int", "volume_gal": "int"},
    "ops-omni-spoken-car-fuel-fillup": {"vehicle_id": "str", "fill_date": "str", "odometer_mi": "int", "gallons_x1000": "int", "price_cents_per_gal": "int"},
    "ops-omni-spoken-expense-reimburse": {"employee_name": "str", "trip_id": "str", "expenses": "str", "currency": "str"},
    "ops-omni-spoken-client-timebill": {"consultant_name": "str", "bill_date": "str", "entries": "str", "hourly_rate_cents": "int"},
    "ops-omni-spoken-property-walkthru": {"property_id": "str", "inspection_date": "str", "rooms": "str", "inspector_name": "str"},
    "ops-omni-spoken-home-inspect-punch": {"project_id": "str", "walk_date": "str", "items": "str", "contractor_name": "str"},
    "ops-omni-spoken-warehouse-damage": {"shipment_id": "str", "received_date": "str", "damages": "str", "receiver_name": "str"},
    "ops-omni-spoken-farm-harvest-log": {"farm_name": "str", "harvest_date": "str", "lots": "str", "picker_count": "int"},
    "ops-omni-spoken-clinical-intake": {"patient_id": "str", "intake_date": "str", "meds": "str", "symptom_onset_date": "str", "reporter_name": "str"},
    "ops-omni-spoken-classroom-log": {"teacher_name": "str", "class_date": "str", "roster": "str", "absent_count": "int", "behavior_note_flag": "bool"},
    "ops-omni-spoken-music-rehearsal": {"band_name": "str", "rehearsal_date": "str", "songs": "str", "minutes_rehearsed": "int"},
    "ops-omni-spoken-calendar-move": {"owner_name": "str", "request_date": "str", "moves": "str", "timezone": "str"},
    "ops-omni-spoken-habit-checkin": {"user_name": "str", "checkin_date": "str", "habits": "str", "sleep_hours_x10": "int", "mood_score": "int"},
    "ops-omni-spoken-sleep-log": {"user_name": "str", "log_date": "str", "bedtime_hhmm": "str", "wake_hhmm": "str", "awakenings": "int"},
    "ops-omni-spoken-travel-pack-edit": {"traveler_name": "str", "trip_date": "str", "base_items": "str", "add_items": "str", "remove_items": "str"},
}


def parse_json_strict(raw: str) -> Any:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        seen: set[str] = set()
        d: dict[str, Any] = {}
        for key, val in pairs:
            if key in seen:
                raise ValueError("duplicate key")
            seen.add(key)
            d[key] = val
        return d

    def _const(token: str) -> Any:
        raise ValueError("bad const " + token)

    return json.loads(raw, object_pairs_hook=_hook, parse_constant=_const)


def deep_equal(a: Any, b: Any) -> bool:
    if type(a) != type(b):
        if isinstance(a, bool) or isinstance(b, bool):
            return type(a) == type(b) and a == b
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        for k in a:
            if not deep_equal(a[k], b[k]):
                return False
        return True
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        for i in range(len(a)):
            if not deep_equal(a[i], b[i]):
                return False
        return True
    return a == b


def extract_title(memo: str) -> str | None:
    for line in memo.replace("\r\n", "\n").split("\n"):
        s = line.strip()
        for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if s.startswith(prefix):
                return s[len(prefix):].strip()
    return None


def parse_bullets(memo: str) -> tuple[dict[str, Any] | None, list[str]]:
    lines = memo.replace("\r\n", "\n").split("\n")
    in_bullets = False
    fields: dict[str, Any] = {}
    errors: list[str] = []
    saw_raw_payload = False
    for line in lines:
        if line.startswith("- "):
            in_bullets = True
            m = re.match(r"^- ([A-Za-z0-9_]+):\s(.*)$", line)
            if not m:
                errors.append("bad_bullet_format")
                continue
            key = m.group(1)
            raw_val = m.group(2)
            if key in fields:
                errors.append("dup_key:" + key)
                continue
            if raw_val == "true":
                fields[key] = True
            elif raw_val == "false":
                fields[key] = False
            elif raw_val == "null":
                fields[key] = None
            elif len(raw_val) > 1 and raw_val[0] == "-" and all("0" <= c <= "9" for c in raw_val[1:]):
                fields[key] = int(raw_val) if len(raw_val) <= 12 else None
                if fields[key] is None:
                    errors.append("bad_int")
            elif len(raw_val) > 0 and all("0" <= c <= "9" for c in raw_val):
                if len(raw_val) > 12:
                    errors.append("bad_int")
                else:
                    fields[key] = int(raw_val)
            elif len(raw_val) >= 2 and raw_val[0] == '"' and raw_val[-1] == '"':
                try:
                    val = parse_json_strict(raw_val)
                except Exception:
                    errors.append("bad_string")
                    continue
                if not isinstance(val, str):
                    errors.append("bad_string_type")
                    continue
                fields[key] = val
            else:
                errors.append("unsupported_value:" + key)
        elif line.strip() == "(no details provided)":
            return {}, errors
        elif line.strip() == "(empty submission)":
            return {}, errors
        elif line.startswith("Raw payload note:"):
            saw_raw_payload = True
            payload = line[len("Raw payload note:"):].strip()
            if payload == "[]":
                return None, ["raw_payload_non_object"]
            if payload == "null":
                return None, errors
            if payload.startswith("{"):
                try:
                    obj = parse_json_strict(payload)
                except Exception:
                    return None, ["raw_payload_bad_json"]
                if isinstance(obj, dict):
                    return obj, errors
                return None, ["raw_payload_non_object"]
            if payload.startswith('"'):
                return None, ["raw_payload_non_object"]
            return None, ["raw_payload_bad"]
    if not in_bullets and not saw_raw_payload:
        for line in lines:
            if line.strip() == "(no details provided)":
                return {}, errors
    return fields, errors


def validate_extraction(memo: str, output_text: str) -> list[str]:
    try:
        out = parse_json_strict(output_text.strip())
    except Exception as exc:
        return ["FIX: output is not valid strict JSON: " + str(exc)]
    if not isinstance(out, dict):
        return ["FIX: output must be a JSON object"]

    title = extract_title(memo)
    if title is None:
        return ["FIX: memo has no recognizable subject/title line"]
    expected_wf = TITLE_MAP.get(title)
    if expected_wf is None:
        return [f"FIX: unknown memo title '{title}'"]

    # Accept rendered/final output that matches deterministic recompute from memo.
    if set(out.keys()) != {"workflow", "fields"}:
        memo_fields, parse_errs = parse_bullets(memo)
        if "raw_payload_non_object" in parse_errs:
            memo_fields = {}  # non-object payload -> empty/invalid path; recompute handles
        if memo_fields is None:
            memo_fields = {}
        recomputed = compute_expected(expected_wf, memo_fields if isinstance(memo_fields, dict) else {})
        if deep_equal(out, recomputed):
            return []
        # also allow valid rendered output whose task_id matches and is self-consistent? no - be strict
        if out.get("status") == "needs_more_data" and isinstance(memo_fields, dict) and len(memo_fields) > 0:
            return ["FIX: you omitted explicit memo bullet(s)! Copy EVERY '- key: value' bullet from the memo verbatim into fields (never output empty fields:{}). Emit compact single-line JSON only."]
        return ["FIX: output does not match the deterministic result for the bullets given. Copy every explicit '- key: value' bullet verbatim (keep quoted strings intact, omit only absent keys) as compact single-line JSON only."]

    wf = out.get("workflow")
    fields = out.get("fields")
    if not isinstance(wf, str):
        return ["FIX: workflow must be a string"]
    if wf not in KNOWN:
        return [f"FIX: unknown workflow '{wf}'"]
    if not isinstance(fields, dict):
        return ["FIX: fields must be an object"]
    if wf != expected_wf:
        return [f"FIX: workflow mismatch: expected '{expected_wf}' got '{wf}'"]
    memo_fields, parse_errs = parse_bullets(memo)
    if "raw_payload_non_object" in parse_errs:
        return ["FIX: memo payload is not an object; fields must not be fabricated"]
    if memo_fields is None:
        if fields != {}:
            return ["FIX: memo contained non-object raw payload; fields must be {}"]
        return []
    schema = SCHEMA[wf]
    for k in fields.keys():
        if k not in schema:
            return [f"FIX: unknown field '{k}' for workflow {wf}"]
    for k, v in fields.items():
        if k not in memo_fields:
            return [f"FIX: field '{k}' not present in memo bullets"]
        mv = memo_fields[k]
        if not deep_equal(v, mv):
            return [f"FIX: field '{k}' value mismatch vs memo"]
        want = schema[k]
        if want == "int":
            if not (isinstance(v, int) and not isinstance(v, bool)):
                return [f"FIX: field '{k}' must be integer"]
        elif want == "bool":
            if not isinstance(v, bool):
                return [f"FIX: field '{k}' must be boolean"]
        elif want == "str":
            if not isinstance(v, str):
                return [f"FIX: field '{k}' must be string"]
    for k in memo_fields.keys():
        if k not in fields:
            return [f"FIX: missing field '{k}' from memo"]
    return []


def _need_keys(fields: dict[str, Any], req: list[str]) -> list[str]:
    out = []
    for k in req:
        if k not in fields:
            out.append(k)
    return out

def _miss(workflow: str, names: list[str]) -> dict[str, Any]:
    return {"task_id": workflow, "status": "needs_more_data", "missing": sorted(names)}

def _inv(workflow: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": workflow, "status": "invalid", "error": code}

def _as_str(fields: dict[str, Any], key: str) -> str | None:
    v = fields.get(key)
    return v if isinstance(v, str) and v.strip() != "" else None

def _as_int(fields: dict[str, Any], key: str, lo: int, hi: int) -> int | None:
    v = fields.get(key)
    if isinstance(v, bool) or not isinstance(v, int):
        return None
    if v < lo or v > hi:
        return None
    return v

def _as_bool(fields: dict[str, Any], key: str) -> bool | None:
    v = fields.get(key)
    return v if isinstance(v, bool) else None

def _all_digits(s: str) -> bool:
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)

def _date_ok(s: str) -> bool:
    if not isinstance(s, str) or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return False
    parts = (s[0:4], s[5:7], s[8:10])
    if not all(p and all("0" <= c <= "9" for c in p) for p in parts):
        return False
    y, m, d = (int(parts[0]), int(parts[1]), int(parts[2]))
    if y < 1900 or y > 2100 or m < 1 or m > 12 or d < 1 or d > 31:
        return False
    if m in (4, 6, 9, 11) and d > 30:
        return False
    if m == 2:
        leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
        if d > (29 if leap else 28):
            return False
    return True

def _hhmm_min(s: str) -> int | None:
    if not isinstance(s, str) or len(s) != 5 or s[2] != ":":
        return None
    hh, mm = s[:2], s[3:]
    if not (hh and mm and all("0" <= c <= "9" for c in hh + mm)):
        return None
    h = int(hh); m = int(mm)
    if h > 23 or m > 59:
        return None
    return h * 60 + m

def _round_half_even(numer: int, denom: int) -> int:
    q = numer // denom
    rem = numer % denom
    twice = rem * 2
    if twice < denom:
        return q
    if twice > denom:
        return q + 1
    return q if q % 2 == 0 else q + 1

def _split_fields(item: str, n: int) -> list[str] | None:
    parts = item.split("|")
    return parts if len(parts) == n and all(p != "" for p in parts) else None

def compute_expected(workflow: str, fields: dict[str, Any]) -> dict[str, Any]:
    fn = COMPUTE.get(workflow)
    if fn is None:
        return {"task_id": workflow, "status": "invalid", "error": "bad_workflow"}
    if fields is None:
        fields = {}
    if not isinstance(fields, dict):
        return {"task_id": workflow, "status": "invalid", "error": "bad_shape"}
    return fn(workflow, fields)

def local_verify_expected(workflow: str, fields: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    if not isinstance(expected, dict):
        return ["FIX: expected must be object"]
    if expected.get("task_id") != workflow:
        return ["FIX: expected.task_id mismatch"]
    status = expected.get("status")
    if status not in ("valid", "invalid", "needs_more_data"):
        return ["FIX: expected.status bad"]
    got = compute_expected(workflow, fields)
    if not deep_equal(got, expected):
        return ["FIX: expected does not match deterministic recompute"]
    return []

def check_runtime(memo: str, output_text: str) -> list[str]:
    return validate_extraction(memo, output_text)

def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    try:
        out = parse_json_strict(output_text.strip())
    except Exception as exc:
        return ["FIX: output not parseable: " + str(exc)]
    expected = case_obj.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: case missing expected dict"]
    if "workflow" not in out:
        if deep_equal(out, expected):
            return []
        return [f"FIX: rendered output mismatch for {case_obj.get('id', '<unknown>')}"]
    return local_verify_expected(out["workflow"], out["fields"], expected)

# --- compute fns (distinct structure) ---
def c_baby(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["baby_name","log_date","feeds","diaper_count"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    name=_as_str(f,"baby_name"); d=_as_str(f,"log_date"); feed_s=_as_str(f,"feeds"); diapers=_as_int(f,"diaper_count",0,50)
    if None in (name,d,feed_s,diapers) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in feed_s.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; total=0; prev=-1
    for ch in chunks:
        parts=_split_fields(ch,3)
        if parts is None: return _inv(wf)
        tm,ml_s,kind=parts; tmin=_hhmm_min(tm)
        if tmin is None or tmin < prev or kind not in ("formula","breast","solid"): return _inv(wf)
        if not _all_digits(ml_s): return _inv(wf)
        ml=int(ml_s)
        if ml<0 or ml>500: return _inv(wf)
        rows.append({"time":tm,"ml":ml,"kind":kind}); total+=ml; prev=tmin
    return {"task_id":wf,"status":"valid","baby_name":name,"log_date":d,"feed_count":len(rows),"total_ml":total,"diaper_count":diapers,"rows":rows}

def c_pet(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req=["pet_name","weight_kg_x10","dose_mg_per_kg_x10","doses_per_day","med_name"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    pet=_as_str(f,"pet_name"); w=_as_int(f,"weight_kg_x10",1,2000); rate=_as_int(f,"dose_mg_per_kg_x10",1,5000); dper=_as_int(f,"doses_per_day",1,6); med=_as_str(f,"med_name")
    if None in (pet,w,rate,dper,med): return _inv(wf)
    dose=w*rate
    return {"task_id":wf,"status":"valid","pet_name":pet,"med_name":med,"dose_mg_x100":dose,"doses_per_day":dper,"daily_mg_x100":dose*dper}

def c_run(wf:str,f:dict[str,Any]) -> dict[str,Any]:
    req=["runner_name","run_date","laps","rpe"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    name=_as_str(f,"runner_name"); d=_as_str(f,"run_date"); laps_s=_as_str(f,"laps"); rpe=_as_int(f,"rpe",1,10)
    if None in (name,d,laps_s,rpe) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in laps_s.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; tm=0; dist=0
    for ch in chunks:
        p=_split_fields(ch,2)
        if p is None: return _inv(wf)
        m_s,s_s=p
        if not (_all_digits(m_s) and _all_digits(s_s)): return _inv(wf)
        meters=int(m_s); secs=int(s_s)
        if meters<100 or meters>10000 or secs<10 or secs>7200: return _inv(wf)
        rows.append({"meters":meters,"seconds":secs}); tm+=secs; dist+=meters
    return {"task_id":wf,"status":"valid","runner_name":name,"run_date":d,"lap_count":len(rows),"total_meters":dist,"total_seconds":tm,"pace_sec_per_km":_round_half_even(tm*1000,dist),"rpe":rpe}

def c_lift(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["athlete_name","session_date","sets","bodyweight_lb"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    name=_as_str(f,"athlete_name"); d=_as_str(f,"session_date"); sets_s=_as_str(f,"sets"); bw=_as_int(f,"bodyweight_lb",50,500)
    if None in (name,d,sets_s,bw) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in sets_s.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; ton=0; reps_total=0
    for ch in chunks:
        p=_split_fields(ch,4)
        if p is None: return _inv(wf)
        lift,wt_s,reps_s,rpe_s=p
        if lift not in ("squat","bench","deadlift","press","row"): return _inv(wf)
        if not (_all_digits(wt_s) and _all_digits(reps_s) and _all_digits(rpe_s)): return _inv(wf)
        wt=int(wt_s); reps=int(reps_s); rpe=int(rpe_s)
        if wt<1 or wt>1500 or reps<1 or reps>50 or rpe<1 or rpe>10: return _inv(wf)
        t=wt*reps
        rows.append({"lift":lift,"weight_lb":wt,"reps":reps,"rpe":rpe,"tonnage_lb":t}); ton+=t; reps_total+=reps
    return {"task_id":wf,"status":"valid","athlete_name":name,"session_date":d,"set_count":len(rows),"total_reps":reps_total,"total_tonnage_lb":ton,"tonnage_xbw_x100":_round_half_even(ton*100,bw),"sets":rows}

def c_macro(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["person_name","meal_date","items","calorie_target"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    name=_as_str(f,"person_name"); d=_as_str(f,"meal_date"); items_s=_as_str(f,"items"); target=_as_int(f,"calorie_target",800,6000)
    if None in (name,d,items_s,target) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in items_s.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; cal=prot=carb=fat=0
    for ch in chunks:
        p=_split_fields(ch,5)
        if p is None: return _inv(wf)
        item,cal_s,p_s,c_s,f_s=p
        if not all(_all_digits(x) for x in (cal_s,p_s,c_s,f_s)): return _inv(wf)
        cv, pv, cvb, fv = int(cal_s),int(p_s),int(c_s),int(f_s)
        if cv<0 or cv>3000 or pv<0 or pv>400 or cvb<0 or cvb>500 or fv<0 or fv>300: return _inv(wf)
        rows.append({"item":item,"calories":cv,"protein_g":pv,"carbs_g":cvb,"fat_g":fv}); cal+=cv; prot+=pv; carb+=cvb; fat+=fv
    return {"task_id":wf,"status":"valid","person_name":name,"meal_date":d,"item_count":len(rows),"calories_total":cal,"protein_g_total":prot,"carbs_g_total":carb,"fat_g_total":fat,"calorie_target":target,"calorie_delta":cal-target,"rows":rows}

def c_water(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["site_name","sample_date","ph_x100","alkalinity_ppm","chlorine_ppm_x10","volume_gal"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    site=_as_str(f,"site_name"); d=_as_str(f,"sample_date"); ph=_as_int(f,"ph_x100",0,1400); alk=_as_int(f,"alkalinity_ppm",0,500); chl=_as_int(f,"chlorine_ppm_x10",0,200); vol=_as_int(f,"volume_gal",1,100000)
    if None in (site,d,ph,alk,chl,vol) or not _date_ok(d): return _inv(wf)
    dose = _round_half_even((80-alk)*24*vol,10000) if alk < 80 else 0
    return {"task_id":wf,"status":"valid","site_name":site,"sample_date":d,"ph_x100":ph,"alkalinity_ppm":alk,"chlorine_ppm_x10":chl,"ph_in_range":700<=ph<=780,"alkalinity_in_range":80<=alk<=120,"chlorine_in_range":10<=chl<=40,"soda_ash_dose_oz_x10":dose}

def c_fuel(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["vehicle_id","fill_date","odometer_mi","gallons_x1000","price_cents_per_gal"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    vid=_as_str(f,"vehicle_id"); d=_as_str(f,"fill_date"); odo=_as_int(f,"odometer_mi",0,999999); gal=_as_int(f,"gallons_x1000",1,200000); price=_as_int(f,"price_cents_per_gal",1,2000)
    if None in (vid,d,odo,gal,price) or not _date_ok(d): return _inv(wf)
    return {"task_id":wf,"status":"valid","vehicle_id":vid,"fill_date":d,"odometer_mi":odo,"gallons_x1000":gal,"price_cents_per_gal":price,"total_cents":_round_half_even(gal*price,1000)}

def c_expense(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["employee_name","trip_id","expenses","currency"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    emp=_as_str(f,"employee_name"); trip=_as_str(f,"trip_id"); raw=_as_str(f,"expenses"); cur=_as_str(f,"currency")
    if None in (emp,trip,raw,cur) or cur not in ("USD","EUR","GBP","CAD"): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; total=0; by={}
    for ch in chunks:
        p=_split_fields(ch,3)
        if p is None: return _inv(wf)
        cat,amt_s,note=p
        if cat not in ("meals","lodging","transport","supplies","other") or not _all_digits(amt_s): return _inv(wf)
        amt=int(amt_s)
        if amt<1 or amt>500000: return _inv(wf)
        rows.append({"category":cat,"amount_cents":amt,"note":note}); total+=amt; by[cat]=by.get(cat,0)+amt
    cats=[{"category":k,"amount_cents":by[k]} for k in sorted(by.keys())]
    return {"task_id":wf,"status":"valid","employee_name":emp,"trip_id":trip,"currency":cur,"line_count":len(rows),"total_cents":total,"category_totals":cats,"rows":rows}

def c_timebill(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["consultant_name","bill_date","entries","hourly_rate_cents"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    name=_as_str(f,"consultant_name"); d=_as_str(f,"bill_date"); raw=_as_str(f,"entries"); rate=_as_int(f,"hourly_rate_cents",1000,200000)
    if None in (name,d,raw,rate) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; total_actual=0; total_bill=0; total_cents=0
    for ch in chunks:
        p=_split_fields(ch,2)
        if p is None: return _inv(wf)
        task,min_s=p
        if not _all_digits(min_s): return _inv(wf)
        minutes=int(min_s)
        if minutes<1 or minutes>600: return _inv(wf)
        billable=((minutes+5)//6)*6
        amount=_round_half_even(rate*billable,60)
        rows.append({"task":task,"minutes":minutes,"billable_minutes":billable,"amount_cents":amount}); total_actual+=minutes; total_bill+=billable; total_cents+=amount
    return {"task_id":wf,"status":"valid","consultant_name":name,"bill_date":d,"entry_count":len(rows),"total_actual_minutes":total_actual,"total_billable_minutes":total_bill,"hourly_rate_cents":rate,"total_cents":total_cents,"rows":rows}

def c_property(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["property_id","inspection_date","rooms","inspector_name"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    prop=_as_str(f,"property_id"); d=_as_str(f,"inspection_date"); raw=_as_str(f,"rooms"); insp=_as_str(f,"inspector_name")
    if None in (prop,d,raw,insp) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; sev_sum=0; high=0
    for ch in chunks:
        p=_split_fields(ch,3)
        if p is None: return _inv(wf)
        room,issue,sev_s=p
        if not _all_digits(sev_s): return _inv(wf)
        sev=int(sev_s)
        if sev<1 or sev>5: return _inv(wf)
        rows.append({"room":room,"issue":issue,"severity":sev}); sev_sum+=sev
        if sev>=4: high+=1
    rows_sorted=sorted(rows,key=lambda r:(-r["severity"],r["room"],r["issue"]))
    return {"task_id":wf,"status":"valid","property_id":prop,"inspection_date":d,"inspector_name":insp,"room_count":len(rows_sorted),"high_severity_count":high,"avg_severity_x10":_round_half_even(sev_sum*10,len(rows_sorted)),"rooms":rows_sorted}

def c_punch(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["project_id","walk_date","items","contractor_name"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    proj=_as_str(f,"project_id"); d=_as_str(f,"walk_date"); raw=_as_str(f,"items"); contr=_as_str(f,"contractor_name")
    if None in (proj,d,raw,contr) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; open_count=0
    for ch in chunks:
        p=_split_fields(ch,4)
        if p is None: return _inv(wf)
        area,trade,pri_s,status=p
        if not _all_digits(pri_s): return _inv(wf)
        pri=int(pri_s)
        if pri<1 or pri>5 or status not in ("open","done") or trade not in ("electrical","plumbing","paint","carpentry","hvac","general"): return _inv(wf)
        rows.append({"area":area,"trade":trade,"priority":pri,"status":status})
        if status=="open": open_count+=1
    rows_sorted=sorted(rows,key=lambda r:(-r["priority"],r["trade"],r["area"],r["status"]))
    return {"task_id":wf,"status":"valid","project_id":proj,"walk_date":d,"contractor_name":contr,"item_count":len(rows_sorted),"open_count":open_count,"items":rows_sorted}

def c_warehouse(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["shipment_id","received_date","damages","receiver_name"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    sid=_as_str(f,"shipment_id"); d=_as_str(f,"received_date"); raw=_as_str(f,"damages"); recv=_as_str(f,"receiver_name")
    if None in (sid,d,raw,recv) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; tq=0; tc=0
    for ch in chunks:
        p=_split_fields(ch,3)
        if p is None: return _inv(wf)
        sku,qty_s,claim_s=p
        if not (_all_digits(qty_s) and _all_digits(claim_s)): return _inv(wf)
        qty=int(qty_s); claim=int(claim_s)
        if qty<1 or qty>10000 or claim<0 or claim>10000000: return _inv(wf)
        rows.append({"sku":sku,"qty":qty,"claim_cents":claim}); tq+=qty; tc+=claim
    rows_sorted=sorted(rows,key=lambda r:(r["sku"],r["qty"],r["claim_cents"]))
    return {"task_id":wf,"status":"valid","shipment_id":sid,"received_date":d,"receiver_name":recv,"line_count":len(rows_sorted),"total_qty":tq,"total_claim_cents":tc,"damages":rows_sorted}

def c_harvest(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["farm_name","harvest_date","lots","picker_count"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    farm=_as_str(f,"farm_name"); d=_as_str(f,"harvest_date"); raw=_as_str(f,"lots"); pickers=_as_int(f,"picker_count",1,200)
    if None in (farm,d,raw,pickers) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; crates=0; weight=0
    for ch in chunks:
        p=_split_fields(ch,3)
        if p is None: return _inv(wf)
        crop,cr_s,w_s=p
        if not (_all_digits(cr_s) and _all_digits(w_s)): return _inv(wf)
        cr=int(cr_s); wt=int(w_s)
        if cr<1 or cr>5000 or wt<1 or wt>200000: return _inv(wf)
        rows.append({"crop":crop,"crates":cr,"weight_lb":wt}); crates+=cr; weight+=wt
    rows_sorted=sorted(rows,key=lambda r:(r["crop"],-r["weight_lb"]))
    return {"task_id":wf,"status":"valid","farm_name":farm,"harvest_date":d,"picker_count":pickers,"lot_count":len(rows_sorted),"total_crates":crates,"total_weight_lb":weight,"crates_per_picker_x10":_round_half_even(crates*10,pickers),"lots":rows_sorted}

def c_clinical(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["patient_id","intake_date","meds","symptom_onset_date","reporter_name"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    pid=_as_str(f,"patient_id"); d=_as_str(f,"intake_date"); raw=_as_str(f,"meds"); onset=_as_str(f,"symptom_onset_date"); reporter=_as_str(f,"reporter_name")
    if None in (pid,d,raw,onset,reporter) or not _date_ok(d) or not _date_ok(onset): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]
    for ch in chunks:
        p=_split_fields(ch,3)
        if p is None: return _inv(wf)
        med,dose_s,freq_s=p
        if not (_all_digits(dose_s) and _all_digits(freq_s)): return _inv(wf)
        dose=int(dose_s); freq=int(freq_s)
        if dose<1 or dose>5000 or freq<1 or freq>24: return _inv(wf)
        rows.append({"med_name":med,"dose_mg":dose,"times_per_day":freq})
    rows_sorted=sorted(rows,key=lambda r:(r["med_name"].lower(),r["dose_mg"]))
    return {"task_id":wf,"status":"valid","patient_id":pid,"intake_date":d,"symptom_onset_date":onset,"reporter_name":reporter,"med_count":len(rows_sorted),"meds":rows_sorted}

def c_classroom(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["teacher_name","class_date","roster","absent_count","behavior_note_flag"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    teacher=_as_str(f,"teacher_name"); d=_as_str(f,"class_date"); raw=_as_str(f,"roster"); absent=_as_int(f,"absent_count",0,200); flag=_as_bool(f,"behavior_note_flag")
    if None in (teacher,d,raw,absent) or flag is None or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; present=0
    for ch in chunks:
        p=_split_fields(ch,2)
        if p is None: return _inv(wf)
        student,status=p
        if status not in ("present","absent","tardy"): return _inv(wf)
        rows.append({"student":student,"status":status})
        if status=="present": present+=1
    rows_sorted=sorted(rows,key=lambda r:(r["student"].lower(),r["status"]))
    return {"task_id":wf,"status":"valid","teacher_name":teacher,"class_date":d,"roster_count":len(rows_sorted),"present_count":present,"absent_count":absent,"behavior_note_flag":flag,"roster":rows_sorted}

def c_music(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["band_name","rehearsal_date","songs","minutes_rehearsed"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    band=_as_str(f,"band_name"); d=_as_str(f,"rehearsal_date"); raw=_as_str(f,"songs"); minutes=_as_int(f,"minutes_rehearsed",1,600)
    if None in (band,d,raw,minutes) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; bpm_sum=0
    for ch in chunks:
        p=_split_fields(ch,3)
        if p is None: return _inv(wf)
        song,bpm_s,key=p
        if not _all_digits(bpm_s): return _inv(wf)
        bpm=int(bpm_s)
        if bpm<40 or bpm>240 or key not in ("C","G","D","A","E","F","Bb","Eb","Am","Em","Dm"): return _inv(wf)
        rows.append({"song":song,"bpm":bpm,"key":key}); bpm_sum+=bpm
    rows_sorted=sorted(rows,key=lambda r:(r["song"].lower(),r["bpm"]))
    return {"task_id":wf,"status":"valid","band_name":band,"rehearsal_date":d,"song_count":len(rows_sorted),"minutes_rehearsed":minutes,"avg_bpm":_round_half_even(bpm_sum,len(rows_sorted)),"songs":rows_sorted}

def c_calendar(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["owner_name","request_date","moves","timezone"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    owner=_as_str(f,"owner_name"); d=_as_str(f,"request_date"); raw=_as_str(f,"moves"); tz=_as_str(f,"timezone")
    if None in (owner,d,raw,tz) or not _date_ok(d): return _inv(wf)
    if tz not in ("UTC","America/New_York","America/Chicago","America/Denver","America/Los_Angeles"): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]
    for ch in chunks:
        p=_split_fields(ch,4)
        if p is None: return _inv(wf)
        meeting,from_t,to_t,day=p
        fmin=_hhmm_min(from_t); tmin=_hhmm_min(to_t)
        if fmin is None or tmin is None or not _date_ok(day): return _inv(wf)
        rows.append({"meeting":meeting,"from_time":from_t,"to_time":to_t,"day":day,"delta_minutes":tmin-fmin})
    rows_sorted=sorted(rows,key=lambda r:(r["day"],r["to_time"],r["meeting"]))
    return {"task_id":wf,"status":"valid","owner_name":owner,"request_date":d,"timezone":tz,"move_count":len(rows_sorted),"moves":rows_sorted}

def c_habit(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["user_name","checkin_date","habits","sleep_hours_x10","mood_score"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    user=_as_str(f,"user_name"); d=_as_str(f,"checkin_date"); raw=_as_str(f,"habits"); sleep=_as_int(f,"sleep_hours_x10",0,240); mood=_as_int(f,"mood_score",1,5)
    if None in (user,d,raw,sleep,mood) or not _date_ok(d): return _inv(wf)
    chunks=[x for x in raw.split(";") if x]
    if not chunks: return _inv(wf)
    rows=[]; done=0
    for ch in chunks:
        p=_split_fields(ch,2)
        if p is None: return _inv(wf)
        habit,val=p
        if val not in ("true","false"): return _inv(wf)
        dv=(val=="true")
        rows.append({"habit":habit,"done":dv})
        if dv: done+=1
    rows_sorted=sorted(rows,key=lambda r:r["habit"].lower())
    return {"task_id":wf,"status":"valid","user_name":user,"checkin_date":d,"habit_count":len(rows_sorted),"done_count":done,"completion_pct_x100":_round_half_even(done*10000,len(rows_sorted)),"sleep_hours_x10":sleep,"mood_score":mood,"habits":rows_sorted}

def c_sleep(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["user_name","log_date","bedtime_hhmm","wake_hhmm","awakenings"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    user=_as_str(f,"user_name"); d=_as_str(f,"log_date"); bed=_as_str(f,"bedtime_hhmm"); wake=_as_str(f,"wake_hhmm"); aw=_as_int(f,"awakenings",0,20)
    if None in (user,d,bed,wake,aw) or not _date_ok(d): return _inv(wf)
    bmin=_hhmm_min(bed); wmin=_hhmm_min(wake)
    if bmin is None or wmin is None: return _inv(wf)
    duration=(24*60-bmin+wmin) if wmin <= bmin else (wmin-bmin)
    net=duration-aw*10
    if net < 0: net=0
    return {"task_id":wf,"status":"valid","user_name":user,"log_date":d,"bedtime_hhmm":bed,"wake_hhmm":wake,"awakenings":aw,"gross_minutes":duration,"net_sleep_minutes":net}

def c_travel(wf:str,f:dict[str,Any])->dict[str,Any]:
    req=["traveler_name","trip_date","base_items","add_items","remove_items"]; missing=_need_keys(f,req)
    if missing: return _miss(wf,missing)
    traveler=_as_str(f,"traveler_name"); d=_as_str(f,"trip_date"); base_s=_as_str(f,"base_items"); add_s=_as_str(f,"add_items"); rem_s=_as_str(f,"remove_items")
    if None in (traveler,d,base_s,add_s,rem_s) or not _date_ok(d): return _inv(wf)
    base=[x for x in base_s.split("|") if x]; adds=[x for x in add_s.split("|") if x]; rems=[x for x in rem_s.split("|") if x]
    if not base: return _inv(wf)
    base_set=[]; seen=set()
    for x in base:
        if x not in seen:
            seen.add(x); base_set.append(x)
    remove_set=set(rems)
    final=[x for x in base_set if x not in remove_set]
    final_seen=set(final)
    for x in adds:
        if x not in final_seen and x not in remove_set:
            final_seen.add(x); final.append(x)
    final_sorted=sorted(final, key=lambda s:s.lower())
    return {"task_id":wf,"status":"valid","traveler_name":traveler,"trip_date":d,"base_count":len(base_set),"add_count":len(adds),"remove_count":len(rems),"final_count":len(final_sorted),"final_items":final_sorted}

COMPUTE = {
    "ops-omni-spoken-baby-feeding-log": c_baby,
    "ops-omni-spoken-pet-med-dose-log": c_pet,
    "ops-omni-spoken-run-lap-splits": c_run,
    "ops-omni-spoken-lift-rpe-session": c_lift,
    "ops-omni-spoken-macro-meal-log": c_macro,
    "ops-omni-spoken-water-chemistry": c_water,
    "ops-omni-spoken-car-fuel-fillup": c_fuel,
    "ops-omni-spoken-expense-reimburse": c_expense,
    "ops-omni-spoken-client-timebill": c_timebill,
    "ops-omni-spoken-property-walkthru": c_property,
    "ops-omni-spoken-home-inspect-punch": c_punch,
    "ops-omni-spoken-warehouse-damage": c_warehouse,
    "ops-omni-spoken-farm-harvest-log": c_harvest,
    "ops-omni-spoken-clinical-intake": c_clinical,
    "ops-omni-spoken-classroom-log": c_classroom,
    "ops-omni-spoken-music-rehearsal": c_music,
    "ops-omni-spoken-calendar-move": c_calendar,
    "ops-omni-spoken-habit-checkin": c_habit,
    "ops-omni-spoken-sleep-log": c_sleep,
    "ops-omni-spoken-travel-pack-edit": c_travel,
}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        print("FIX: specify --mode runtime|grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output_text = Path(args.output).read_text(encoding="utf-8")
    if phase == "runtime":
        problems = check_runtime(case_obj["input"], output_text)
    else:
        problems = check_grade(case_obj, output_text)
    if problems:
        for p in problems:
            print(p)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
