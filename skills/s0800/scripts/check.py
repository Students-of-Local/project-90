#!/usr/bin/env python3
# Two-layer checker for s0800 (neurodiagnostic report submission record).
# Layer 1 check_runtime: input + output only. Layer 2 check_grade: adds expected answer.
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

SEND_TO = ['ordering_physician', 'reading_physician']
GRADES = ['normal', 'mild', 'moderate', 'severe']
YESNO = ['yes', 'no']
QUALITY = ['adequate', 'limited']
OVERALL = ['normal', 'abnormal', 'critical']
PRIORITY = ['stat', 'expedited', 'routine']
VIA = ['phone_and_ehr', 'ehr_inbox', 'fax', 'secure_email']
OFFSET = {'stat': 0, 'expedited': 1, 'routine': 3}
TOP = ['accession_no', 'patient_id', 'ordering_physician', 'reading_physician', 'send_to',
       'measurements', 'events', 'abnormal_count', 'reportable_event_count', 'study_quality',
       'overall_impression', 'priority', 'submit_via', 'report_due']
STR_COPY = ['accession_no', 'patient_id', 'ordering_physician', 'reading_physician']
ENUMS = {'send_to': SEND_TO, 'study_quality': QUALITY, 'overall_impression': OVERALL,
         'priority': PRIORITY, 'submit_via': VIA}
DATE_RE = re.compile(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
ISO_FIND = re.compile(r'(?<![0-9])[0-9]{4}-[0-9]{2}-[0-9]{2}(?![0-9])')


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, 'FIX: Output is empty.'
    if text.startswith('```'):
        lines = text.split('\n')
        if len(lines) >= 3 and lines[-1].strip() == '```':
            text = '\n'.join(lines[1:-1])
    try:
        return json.loads(text), None
    except ValueError:
        return None, 'FIX: Reply must be exactly one JSON object with no extra text, no fences.'


def _schema_fixes(obj: Any) -> list[str]:
    if not isinstance(obj, dict):
        return ['FIX: Reply must be one JSON object.']
    fixes: list[str] = []
    for k in TOP:
        if k not in obj:
            fixes.append('FIX: Missing key ' + k + '.')
    for k in obj:
        if k not in TOP:
            fixes.append('FIX: Remove unknown key ' + str(k) + '.')
    if fixes:
        return fixes
    for k in STR_COPY:
        if not isinstance(obj[k], str) or not obj[k].strip():
            fixes.append('FIX: ' + k + ' must be a non-empty string copied from the packet.')
    for k, allowed in ENUMS.items():
        if not isinstance(obj[k], str) or obj[k] not in allowed:
            fixes.append('FIX: ' + k + ' must be one of ' + ', '.join(allowed) + '.')
    for k in ('abnormal_count', 'reportable_event_count'):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append('FIX: ' + k + ' must be a whole number 0 or more (not a string).')
    rd = obj['report_due']
    ok = isinstance(rd, str) and DATE_RE.match(rd) is not None
    if ok:
        try:
            date.fromisoformat(rd)
        except ValueError:
            ok = False
    if not ok:
        fixes.append('FIX: report_due must be a real date written YYYY-MM-DD.')
    ms = obj['measurements']
    if not isinstance(ms, list):
        fixes.append('FIX: measurements must be a list.')
    else:
        for i, m in enumerate(ms):
            if not isinstance(m, dict) or sorted(m.keys()) != ['grade', 'site']:
                fixes.append('FIX: measurements[' + str(i) + '] must have exactly site and grade.')
                continue
            if not isinstance(m['site'], str) or not m['site'].strip():
                fixes.append('FIX: measurements[' + str(i) + '].site must be a non-empty string.')
            if not isinstance(m['grade'], str) or m['grade'] not in GRADES:
                fixes.append('FIX: measurements[' + str(i) + '].grade must be normal, mild, moderate or severe.')
    ev = obj['events']
    if not isinstance(ev, list):
        fixes.append('FIX: events must be a list.')
    else:
        for i, e in enumerate(ev):
            if not isinstance(e, dict) or sorted(e.keys()) != ['clock_time', 'reportable']:
                fixes.append('FIX: events[' + str(i) + '] must have exactly clock_time and reportable.')
                continue
            if not isinstance(e['clock_time'], str) or not e['clock_time'].strip():
                fixes.append('FIX: events[' + str(i) + '].clock_time must be a non-empty string.')
            if not isinstance(e['reportable'], str) or e['reportable'] not in YESNO:
                fixes.append('FIX: events[' + str(i) + '].reportable must be yes or no.')
    return fixes


def _consistency(obj: dict, text: str) -> list[str]:
    fixes: list[str] = []
    ms = obj['measurements']
    ev = obj['events']
    bad = sum(1 for m in ms if m['grade'] != 'normal')
    rep = sum(1 for e in ev if e['reportable'] == 'yes')
    if int(obj['abnormal_count']) != bad:
        fixes.append('FIX: abnormal_count must equal the number of measurements graded other than normal (' + str(bad) + ').')
    if int(obj['reportable_event_count']) != rep:
        fixes.append('FIX: reportable_event_count must equal the number of events marked yes (' + str(rep) + ').')
    ov = obj['overall_impression']
    pr = obj['priority']
    via = obj['submit_via']
    if ov == 'normal' and (bad or rep):
        fixes.append('FIX: overall_impression cannot be normal when a result is abnormal or an event is reportable.')
    if ov == 'abnormal' and not bad and not rep:
        fixes.append('FIX: overall_impression abnormal needs an abnormal result or a reportable event; otherwise normal.')
    if ov == 'critical' and not rep:
        fixes.append('FIX: critical needs a seizure event (reportable yes).')
    if (ov == 'critical') != (pr == 'stat'):
        fixes.append('FIX: priority is stat exactly when overall_impression is critical.')
    if ov == 'abnormal' and pr == 'routine':
        fixes.append('FIX: an abnormal impression is never routine priority; use expedited.')
    if (ov == 'critical') != (via == 'phone_and_ehr'):
        fixes.append('FIX: submit_via is phone_and_ehr exactly when overall_impression is critical.')
    for k in STR_COPY:
        if obj[k] not in text:
            fixes.append('FIX: ' + k + ' "' + obj[k] + '" is not written that way in the packet; copy it exactly.')
    for m in ms:
        if m['site'] not in text:
            fixes.append('FIX: site "' + m['site'] + '" is not in the packet; copy the site label exactly.')
    for e in ev:
        if e['clock_time'] not in text:
            fixes.append('FIX: clock_time "' + e['clock_time'] + '" is not in the packet; copy it exactly.')
    found = set(ISO_FIND.findall(text))
    if len(found) == 1:
        try:
            base = date.fromisoformat(next(iter(found)))
            want = (base + timedelta(days=OFFSET[pr])).isoformat()
            if obj['report_due'] != want:
                fixes.append('FIX: report_due should be the study date plus ' + str(OFFSET[pr]) + ' day(s) for priority ' + pr + ' (' + want + ').')
        except ValueError:
            pass
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _schema_fixes(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    return _consistency(obj, text)


def _cmp(path: str, exp: Any, got: Any, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append('FAIL: ' + path + ' should be an object.')
            return
        for k in exp:
            if k not in got:
                errs.append('FAIL: ' + path + '.' + k + ' is missing.')
            else:
                _cmp(path + '.' + k, exp[k], got[k], errs)
        for k in got:
            if k not in exp:
                errs.append('FAIL: ' + path + '.' + str(k) + ' is not allowed.')
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append('FAIL: ' + path + ' should be a list of ' + str(len(exp)) + ' entries.')
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(path + '[' + str(i) + ']', a, b, errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append('FAIL: ' + path + ' differs.')
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append('FAIL: ' + path + ' expected ' + str(exp) + '.')
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append('FAIL: ' + path + ' expected ' + exp + '.')
    else:
        if got != exp:
            errs.append('FAIL: ' + path + ' differs.')


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case['input'], output)
    obj, err = _parse(output)
    if err:
        return errors
    exp = case['expected']
    if isinstance(exp, dict) and 'overall_impression' not in exp and isinstance(exp.get('answer'), dict):
        exp = exp['answer']
    cmp_errs: list[str] = []
    _cmp('answer', exp, obj, cmp_errs)
    return errors + cmp_errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['runtime', 'grade'])
    ap.add_argument('--case', required=True)
    ap.add_argument('--output', required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding='utf-8'))
    output = Path(args.output).read_text(encoding='utf-8')
    if args.phase == 'runtime':
        issues = check_runtime(case['input'], output)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print('PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
