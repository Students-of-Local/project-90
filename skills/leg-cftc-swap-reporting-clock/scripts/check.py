#!/usr/bin/env python3
"""Two-layer checker for the twenty legal and regulatory compliance copier cards.

Layer 1, runtime: reads only the case brief, re-parses its four lines with the same tolerant
parser, recomputes every answer row and the proof digest, and compares the candidate card
exactly. It never reads the expected answer and prints only rule-based FIX lines.
Layer 2, grade: runs runtime, then one dedicated grader per task that rechecks the domain
tie-outs and the exact expected card. Pure standard library, read-only.
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path

TASK_IDS = (
    "leg-cftc-swap-reporting-clock",
    "leg-charity-990-sched-b-redact",
    "leg-charter-share-headroom-qa",
    "leg-ci-runner-isolation-audit",
    "leg-circular-definition-graph",
    "leg-ciria-state-cyber-report",
    "leg-cjis-vendor-compliance-chk",
    "leg-cla-dco-roster-audit",
    "leg-class-settlement-waterfall",
    "leg-cle-cpe-license-credits",
    "leg-clean-room-dpa-prohibit",
    "leg-cleanroom-provenance-audit",
    "leg-clery-act-crime-geo-audit",
    "leg-clinical-trial-budget-terms",
    "leg-clm-erp-billing-parity",
    "leg-cloud-bucket-public-lock",
    "leg-cloud-egress-termination-fee",
    "leg-cloud-marketplace-offer",
    "leg-cmmc-sprs-score-calc",
    "leg-cmp-beacon-sync-audit",
)

CUES = {
    "leg-cftc-swap-reporting-clock": "CFTC swap clock",
    "leg-charity-990-sched-b-redact": "Schedule B redact",
    "leg-charter-share-headroom-qa": "Charter share headroom",
    "leg-ci-runner-isolation-audit": "Runner fork isolation",
    "leg-circular-definition-graph": "Definition cycle graph",
    "leg-ciria-state-cyber-report": "CIRIA cyber clock",
    "leg-cjis-vendor-compliance-chk": "CJIS vendor controls",
    "leg-cla-dco-roster-audit": "CLA DCO roster",
    "leg-class-settlement-waterfall": "Class fund waterfall",
    "leg-cle-cpe-license-credits": "CLE CPE credits",
    "leg-clean-room-dpa-prohibit": "Clean room reID ban",
    "leg-cleanroom-provenance-audit": "Clean room provenance",
    "leg-clery-act-crime-geo-audit": "Clery geography rollup",
    "leg-clinical-trial-budget-terms": "Trial budget terms",
    "leg-clm-erp-billing-parity": "CLM billing parity",
    "leg-cloud-bucket-public-lock": "Bucket public lock",
    "leg-cloud-egress-termination-fee": "Egress waiver exit",
    "leg-cloud-marketplace-offer": "Marketplace drawdown",
    "leg-cmmc-sprs-score-calc": "SPRS score calc",
    "leg-cmp-beacon-sync-audit": "CMP beacon diff",
}

PARAM = {
    "leg-cftc-swap-reporting-clock": "cftc_sla",
    "leg-charity-990-sched-b-redact": "schedb_policy",
    "leg-charter-share-headroom-qa": "charter_caps",
    "leg-ci-runner-isolation-audit": "runner_policy",
    "leg-circular-definition-graph": "graph_rules",
    "leg-ciria-state-cyber-report": "ciria_clock",
    "leg-cjis-vendor-compliance-chk": "cjis_controls",
    "leg-cla-dco-roster-audit": "cla_policy",
    "leg-class-settlement-waterfall": "fund_terms",
    "leg-cle-cpe-license-credits": "cle_rule",
    "leg-clean-room-dpa-prohibit": "dpa_terms",
    "leg-cleanroom-provenance-audit": "provenance_bans",
    "leg-clery-act-crime-geo-audit": "clery_geo",
    "leg-clinical-trial-budget-terms": "cta_terms",
    "leg-clm-erp-billing-parity": "clm_terms",
    "leg-cloud-bucket-public-lock": "bucket_policy",
    "leg-cloud-egress-termination-fee": "exit_terms",
    "leg-cloud-marketplace-offer": "offer_terms",
    "leg-cmmc-sprs-score-calc": "sprs_scale",
    "leg-cmp-beacon-sync-audit": "cmp_vendors",
}

DATA = {
    "leg-cftc-swap-reporting-clock": "cftc_swaps",
    "leg-charity-990-sched-b-redact": "schedb_donors",
    "leg-charter-share-headroom-qa": "charter_classes",
    "leg-ci-runner-isolation-audit": "runner_jobs",
    "leg-circular-definition-graph": "definition_edges",
    "leg-ciria-state-cyber-report": "ciria_incidents",
    "leg-cjis-vendor-compliance-chk": "cjis_staff",
    "leg-cla-dco-roster-audit": "cla_contributors",
    "leg-class-settlement-waterfall": "settlement_claims",
    "leg-cle-cpe-license-credits": "cle_courses",
    "leg-clean-room-dpa-prohibit": "dpa_clauses",
    "leg-cleanroom-provenance-audit": "provenance_events",
    "leg-clery-act-crime-geo-audit": "clery_crimes",
    "leg-clinical-trial-budget-terms": "cta_items",
    "leg-clm-erp-billing-parity": "erp_fields",
    "leg-cloud-bucket-public-lock": "bucket_rows",
    "leg-cloud-egress-termination-fee": "exit_clauses",
    "leg-cloud-marketplace-offer": "offer_installments",
    "leg-cmmc-sprs-score-calc": "sprs_controls",
    "leg-cmp-beacon-sync-audit": "cmp_hosts",
}

CUES_NORM = {value.casefold(): key for key, value in CUES.items()}
SKIP_LABELS = {"task", "task id", "cue"}
DATE_LABELS = {"date", "release date"}

BULLET_RE = re.compile(r"^(?:-[ \t]+|\*[ \t]+|\+[ \t]+)")
HEAD_RE = re.compile(r"^#+[ \t]*")
SEP_RE = re.compile(r"^[-=*_#\s]+$")
LINE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _&.-]*):[ \t]*(.+)$")
EQ_RE = re.compile(r"^([A-Za-z][A-Za-z0-9 _&.-]*)=[ \t]*(.+)$")
KV_START_RE = re.compile(r"^[A-Za-z0-9_.-]+=")
ENTITY_RE = re.compile(r"^(.+?)[ ]*\|[ ]*Date:[ ]*(\d{4}-\d{2}-\d{2})$")
ENTITY_VALUE_RE = re.compile(r"^(.+?)[ ]*\|[ ]*(?:Date|Release date)[ ]*[:=]?[ ]*(\d{4}-\d{2}-\d{2})$")
ENTITY_BARE_RE = re.compile(r"^(.+?)[ ]*\|[ ]*(\d{4}-\d{2}-\d{2})$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

ZERO = Decimal(0)
CRIME_SET = ("burglary", "robbery", "fondling", "assault", "arson", "mvtheft")
CLERY_GEO = ("on", "house", "non", "pub")


class CardError(Exception):
    """A task card that cannot be solved exactly as printed."""


def _fail(message):
    raise CardError(message)


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).strip().casefold()).strip()


CANONICAL = frozenset(_norm(label) for label in list(PARAM.values()) + list(DATA.values()))


def _clean(raw):
    line = str(raw).replace("\r", " ").strip()
    while line[:2] in ("- ", "* ", "+ "):
        line = line[2:].strip()
    if not line:
        return ""
    if line.startswith("#"):
        return ""
    if SEP_RE.fullmatch(line):
        return ""
    while BULLET_RE.match(line):
        line = BULLET_RE.sub("", line, count=1).strip()
    return line


def _split_pair(part):
    marks = [i for i in (part.find(":"), part.find("=")) if i > 0]
    if not marks:
        return None
    cut = min(marks)
    return part[:cut].strip(), part[cut + 1 :].strip()


def _dec(text, label):
    try:
        value = Decimal(str(text))
    except InvalidOperation:
        _fail(label + " must be a number")
    if not value.is_finite():
        _fail(label + " must be a finite number")
    return value


def _int(text, label):
    try:
        return int(str(text))
    except ValueError:
        _fail(label + " must be an integer")


def _date(text, label):
    try:
        return date.fromisoformat(str(text).strip())
    except ValueError:
        _fail(label + " must be an ISO date")


def _datetime(text, label):
    try:
        return datetime.fromisoformat(str(text).strip())
    except ValueError:
        _fail(label + " must be an ISO date and time")


def _q(value, places):
    with localcontext() as ctx:
        ctx.prec = 40
        return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _s(value, places):
    return format(_q(value, places), "f")


def _pct(part, whole, places=2):
    if whole == 0:
        _fail("the ratio needs a nonzero base")
    return _s(Decimal(part) * Decimal(100) / Decimal(whole), places)


def _month(text, label):
    match = re.fullmatch(r"(\d{4})-(\d{2})", str(text).strip())
    if match is None:
        _fail(label + " must be a YYYY-MM month")
    year = int(match.group(1))
    month = int(match.group(2))
    if not 1 <= month <= 12:
        _fail(label + " must be a YYYY-MM month")
    return date(year, month, 1)


def _next_business(day):
    step = day + timedelta(days=1)
    while step.weekday() >= 5:
        step += timedelta(days=1)
    return step


def _add_months(day, months):
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _entity_text(entry):
    for pattern in (ENTITY_VALUE_RE, ENTITY_BARE_RE):
        whole = pattern.match(entry)
        if whole is None:
            continue
        name = whole.group(1).strip()
        if name and ":" not in name and ";" not in name and "|" not in name:
            return "Entity", name + " | Date: " + whole.group(2)
    return None


def _pair_from_entry(entry):
    """Classify one cleaned brief entry as a pair, a cue token or a spare raw line."""
    whole = _entity_text(entry)
    if whole is not None and entry.count("|") == 1:
        return "pair", whole[0], whole[1]
    match = LINE_RE.match(entry)
    if match is not None:
        label = match.group(1).strip()
        value = match.group(2).strip()
        name = _norm(label)
        if name in SKIP_LABELS:
            return "cue", "", value
        if "|" in label:
            shaped = _entity_text(entry)
            if shaped is not None:
                return "pair", shaped[0], shaped[1]
            return "spare", "", entry
        if name == "entity":
            shaped = _entity_text(value)
            if shaped is not None:
                return "pair", shaped[0], shaped[1]
            return "pair", "Entity", value
        if name in DATE_LABELS:
            return "pair", "Date", value
        if name in CANONICAL:
            return "pair", label, value
        if "|" in entry or "=" in entry:
            return "spare", "", entry
        return "text", "", entry
    equal = EQ_RE.match(entry)
    if equal is not None:
        name = _norm(equal.group(1))
        if name in CANONICAL:
            return "pair", equal.group(1).strip(), equal.group(2).strip()
        return "spare", "", entry
    if "|" in entry or "=" in entry or ";" in entry:
        return "spare", "", entry
    return "cue", "", entry


def _stitch(lines):
    stitched = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every lines entry must be a string")
        for part in str(raw).replace("\r", "\n").split("\n"):
            entry = _clean(part)
            if not entry:
                continue
            if not entry.isascii():
                _fail("every lines entry must be ASCII text")
            if "<" in entry or ">" in entry:
                _fail("copy real data lines from the brief, never angle-bracket placeholders")
            previous = stitched[-1].rstrip() if stitched else ""
            joined = previous[-1:] in ";,"
            wrapped = bool(entry) and entry[0] in ";,"
            if not wrapped and joined and (KV_START_RE.match(entry) is not None or ("|" in entry and ":" not in entry)):
                wrapped = True
            if stitched and wrapped:
                tail = entry[1:].strip() if entry[0] in ";," else entry
                stitched[-1] = previous + " " + tail
            else:
                stitched.append(entry)
    return stitched


def _merge_entity_date(pairs):
    entity_at = next((i for i, (name, _) in enumerate(pairs) if _norm(name) == "entity"), None)
    date_at = next((i for i, (name, _) in enumerate(pairs) if _norm(name) in DATE_LABELS), None)
    if date_at is None:
        return pairs
    day = pairs[date_at][1].strip()
    if entity_at is not None and ISO_DATE_RE.match(day):
        name = pairs[entity_at][1].strip()
        if "|" not in name:
            pairs[entity_at] = ("Entity", name + " | Date: " + day)
    return [pair for index, pair in enumerate(pairs) if index != date_at]


def _brief_pairs(lines, task_id):
    """Parse a copied brief card into canonical pairs, resolving the task from its unique keys."""
    stitched = _stitch(lines)
    pairs = []
    spare = []
    cue_hits = []
    for entry in stitched:
        kind, label, value = _pair_from_entry(entry)
        if kind == "pair":
            pairs.append((label, value))
        elif kind == "cue":
            if value:
                cue_hits.append(value.strip())
            elif entry.strip():
                cue_hits.append(entry.strip())
        elif kind == "spare":
            spare.append(entry)
    for cue in cue_hits:
        text = cue.strip()
        other = CUES_NORM.get(text.casefold())
        if other is None and text in TASK_IDS:
            other = text
        if other is not None and other != task_id:
            _fail("set task_id to " + other)
    observed = {_norm(label) for label, _ in pairs}
    full = [
        other
        for other in TASK_IDS
        if other != task_id
        and observed_values(pairs, other) == {_norm(PARAM[other]), _norm(DATA[other])}
    ]
    if full:
        _fail("set task_id to " + full[0])
    partial = [
        other
        for other in TASK_IDS
        if other != task_id and (_norm(PARAM[other]) in observed or _norm(DATA[other]) in observed)
    ]
    if partial:
        _fail("set task_id to " + partial[0])
    have = {_norm(label) for label, _ in pairs}
    param_label = PARAM.get(task_id, "")
    data_label = DATA.get(task_id, "")
    if _norm(param_label) not in have:
        found = [entry for entry in spare if "=" in entry and "|" not in entry]
        if len(found) == 1:
            pairs.append((param_label, found[0]))
            spare.remove(found[0])
    if _norm(data_label) not in have:
        found = [entry for entry in spare if "|" in entry and "=" not in entry]
        if len(found) == 1:
            pairs.append((data_label, found[0]))
    pairs = _merge_entity_date(pairs)
    if not pairs:
        _fail("the card has no KEY: value row")
    return pairs


def observed_values(pairs, task):
    """Normalized param and data labels for one task found among the parsed pairs."""
    want = {_norm(PARAM[task]), _norm(DATA[task])}
    return {_norm(label) for label, _ in pairs if _norm(label) in want}


def _check_keys(pairs, task_id):
    have = {_norm(label) for label, _ in pairs}
    want = {"entity", _norm(PARAM[task_id]), _norm(DATA[task_id])}
    if have == want:
        return
    for other in TASK_IDS:
        if other != task_id and have == {"entity", _norm(PARAM[other]), _norm(DATA[other])}:
            _fail("set task_id to " + other)
    _fail("the lines are missing a task key")


def _one(pairs, label):
    want = _norm(label)
    found = [value for name, value in pairs if _norm(name) == want]
    if len(found) != 1:
        _fail("the brief needs exactly one " + label + " line")
    return found[0]


def _entity_date(pairs):
    raw = _one(pairs, "Entity")
    match = ENTITY_RE.match(raw)
    if match is None:
        _fail("the Entity line must hold a name and a Date: YYYY-MM-DD")
    name = match.group(1).strip()
    if not name or "|" in name:
        _fail("the Entity line needs a clean name")
    return name, _date(match.group(2), "Date").isoformat()


def _fields(text, label):
    out = {}
    for token in str(text).split(";"):
        token = token.strip()
        if not token:
            continue
        if "=" not in token:
            _fail(label + " must hold key=value pairs separated by semicolons")
        key, value = token.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or not value or key in out:
            _fail(label + " must hold unique filled key=value pairs")
        out[key] = value
    if not out:
        _fail(label + " must hold at least one key=value pair")
    return out


def _rows(text, label, width):
    out = []
    seen = set()
    for token in str(text).split(";"):
        token = token.strip()
        if not token:
            continue
        parts = [part.strip() for part in token.split("|")]
        if len(parts) != width:
            _fail(label + " rows must hold " + str(width) + " pipe fields")
        if any(part == "" for part in parts):
            _fail(label + " rows must not hold an empty field")
        if parts[0] in seen:
            _fail(label + " must not repeat a row id")
        seen.add(parts[0])
        out.append(tuple(parts))
    if not out:
        _fail(label + " must hold at least one row")
    return out


def _ids(rows):
    return ",".join(row[0] for row in rows)


def _flags(value, label):
    if value not in ("yes", "no"):
        _fail(label + " must be yes or no")
    return value == "yes"


def _canon_inputs(pairs, task_id):
    params = _fields(_one(pairs, PARAM[task_id]), PARAM[task_id])
    raw = _one(pairs, DATA[task_id])
    data = []
    for token in str(raw).split(";"):
        token = token.strip()
        if token:
            data.append([part.strip() for part in token.split("|")])
    return params, data


def proof_of(task_id, entity, day, params, data, lines):
    payload = {
        "data": data,
        "date": day,
        "entity": entity,
        "lines": lines,
        "params": params,
        "task_id": task_id,
    }
    canonical = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()[:16]


# ---------------------------------------------------------------- 1. cftc swap clock


def _solve_cftc(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "cftc_sla"), "cftc_sla")
    if set(params) != {"fast", "slow"}:
        _fail("cftc_sla needs fast and slow")
    fast = _int(params["fast"], "fast")
    slow = _int(params["slow"], "slow")
    if fast <= 0 or slow < fast:
        _fail("cftc_sla clock bounds are invalid")
    rows = _rows(_one(pairs, "cftc_swaps"), "cftc_swaps", 5)
    on_time = 0
    late = 0
    bad_ids = 0
    worst = 0
    for row in rows:
        if row[1] not in ("on", "otc"):
            _fail("cftc_swaps venue must be on or otc")
        latency = _int(row[2], "latency")
        if latency < 0:
            _fail("latency must be zero or above")
        limit = fast if row[1] == "on" else slow
        if latency <= limit:
            on_time += 1
        else:
            late += 1
        if _int(row[3], "uti length") != 20 or _int(row[4], "lei length") != 20:
            bad_ids += 1
        worst = max(worst, latency)
    due = _next_business(_date(day, "Date"))
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("swaps", str(len(rows))),
        ("on_time", str(on_time)),
        ("late", str(late)),
        ("bad_ids", str(bad_ids)),
        ("deadline", due.isoformat()),
        ("worst_min", str(worst)),
        ("verdict", "PASS" if late == 0 and bad_ids == 0 else "FAIL"),
    ]


# ---------------------------------------------------------------- 2. schedule b redact


def _solve_schedb(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "schedb_policy"), "schedb_policy")
    if set(params) != {"names", "addr", "total"}:
        _fail("schedb_policy needs names, addr and total")
    if _int(params["names"], "names") != 0 or _int(params["addr"], "addr") != 0:
        _fail("a public copy must redact names and addresses")
    stated = _int(params["total"], "total")
    rows = _rows(_one(pairs, "schedb_donors"), "schedb_donors", 4)
    total = 0
    leaks = 0
    for row in rows:
        shown_name = _int(row[1], "name flag")
        shown_addr = _int(row[2], "address flag")
        amount = _int(row[3], "amount")
        if shown_name not in (0, 1) or shown_addr not in (0, 1):
            _fail("redaction flags must be 0 or 1")
        if amount < 0:
            _fail("donor amounts must be zero or above")
        if shown_name or shown_addr:
            leaks += 1
        total += amount
    tie = total == stated
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("donors", str(len(rows))),
        ("leaks", str(leaks)),
        ("total", str(total)),
        ("stated", str(stated)),
        ("tie", "yes" if tie else "no"),
        ("verdict", "PASS" if leaks == 0 and tie else "FAIL"),
    ]


# ---------------------------------------------------------------- 3. charter headroom


def _solve_charter(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "charter_caps"), "charter_caps")
    if set(params) != {"common", "preferred"}:
        _fail("charter_caps needs common and preferred")
    caps = {key: _int(value, key) for key, value in params.items()}
    if min(caps.values()) < 0:
        _fail("authorized shares must be zero or above")
    rows = _rows(_one(pairs, "charter_classes"), "charter_classes", 5)
    exposure = {}
    for row in rows:
        if row[1] not in caps:
            _fail("charter_classes class must be common or preferred")
        values = [_int(row[index], "share count") for index in (2, 3, 4)]
        if min(values) < 0:
            _fail("share counts must be zero or above")
        exposure[row[1]] = exposure.get(row[1], 0) + sum(values)
    authorized = sum(caps[key] for key in caps)
    issued = sum(exposure.values())
    headroom = authorized - issued
    over = sum(1 for key in caps if exposure.get(key, 0) > caps[key])
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("classes", str(len(rows))),
        ("exposure", str(issued)),
        ("authorized", str(authorized)),
        ("headroom", str(headroom)),
        ("over", str(over)),
        ("util_pct", _pct(issued, authorized)),
        ("verdict", "PASS" if over == 0 else "FAIL"),
    ]


# ---------------------------------------------------------------- 4. runner isolation


def _solve_runner(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "runner_policy"), "runner_policy")
    if set(params) != {"allow_self", "allow_fork"}:
        _fail("runner_policy needs allow_self and allow_fork")
    allow_self = _int(params["allow_self"], "allow_self")
    allow_fork = _int(params["allow_fork"], "allow_fork")
    if allow_self < 0 or allow_fork < 0:
        _fail("runner allowances must be zero or above")
    rows = _rows(_one(pairs, "runner_jobs"), "runner_jobs", 5)
    self_n = 0
    exposed = 0
    prt_secrets = 0
    for row in rows:
        if row[1] not in ("self", "github"):
            _fail("runner_jobs hosting must be self or github")
        if row[3] not in ("pr", "prt"):
            _fail("runner_jobs trigger must be pr or prt")
        fork = _flags(row[2], "fork_pr")
        secret = _flags(row[4], "secret")
        if row[1] == "self":
            self_n += 1
            if fork:
                exposed += 1
        if row[3] == "prt" and secret:
            prt_secrets += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("runners", str(len(rows))),
        ("self", str(self_n)),
        ("exposed", str(exposed)),
        ("prt_secrets", str(prt_secrets)),
        ("verdict", "PASS" if exposed <= allow_self and prt_secrets <= allow_fork else "FAIL"),
    ]


# ---------------------------------------------------------------- 5. definition graph


def _solve_graph(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "graph_rules"), "graph_rules")
    if set(params) != {"nodes", "max_cycles"}:
        _fail("graph_rules needs nodes and max_cycles")
    expected_nodes = _int(params["nodes"], "nodes")
    max_cycles = _int(params["max_cycles"], "max_cycles")
    rows = _rows(_one(pairs, "definition_edges"), "definition_edges", 2)
    edges = []
    self_loops = 0
    nodes = set()
    for row in rows:
        nodes.add(row[0])
        targets = [] if row[1] == "-" else [part.strip() for part in row[1].split(",") if part.strip()]
        for target in targets:
            nodes.add(target)
            edges.append((row[0], target))
            if target == row[0]:
                self_loops += 1
    indegree = {node: 0 for node in nodes}
    outgoing = {node: [] for node in nodes}
    for source, target in edges:
        outgoing[source].append(target)
        indegree[target] = indegree.get(target, 0) + 1
    queue = sorted(node for node in nodes if indegree[node] == 0)
    seen = 0
    while queue:
        node = queue.pop(0)
        seen += 1
        for target in outgoing[node]:
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    cycles = len(nodes) - seen
    roots = sum(1 for node in nodes if not any(target == node for _, target in edges))
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("nodes", str(len(nodes))),
        ("edges", str(len(edges))),
        ("roots", str(roots)),
        ("cycles", str(cycles)),
        ("self_loops", str(self_loops)),
        ("verdict", "PASS" if cycles <= max_cycles and len(nodes) == expected_nodes else "FAIL"),
    ]


# ---------------------------------------------------------------- 6. ciria cyber clock


def _solve_ciria(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "ciria_clock"), "ciria_clock")
    if set(params) != {"cyber", "ransom", "state"}:
        _fail("ciria_clock needs cyber, ransom and state")
    cyber = _int(params["cyber"], "cyber")
    ransom = _int(params["ransom"], "ransom")
    state_hours = _int(params["state"], "state")
    if min(cyber, ransom, state_hours) <= 0:
        _fail("reporting clocks must be positive hours")
    base = datetime(*_date(day, "Date").timetuple()[:3])
    rows = _rows(_one(pairs, "ciria_incidents"), "ciria_incidents", 5)
    cyber_n = 0
    ransom_n = 0
    state_n = 0
    late = 0
    dues = []
    for row in rows:
        if row[1] not in ("cyber", "ransom", "both"):
            _fail("ciria_incidents kind must be cyber, ransom or both")
        hour = _int(row[2], "hour")
        reported = _int(row[3], "reported hours")
        if not 0 <= hour <= 23 or reported < 0:
            _fail("incident hour and reported hours are out of range")
        required = _flags(row[4], "state required")
        clocks = []
        if row[1] in ("cyber", "both"):
            clocks.append(cyber)
            cyber_n += 1
        if row[1] in ("ransom", "both"):
            clocks.append(ransom)
            ransom_n += 1
        if required:
            clocks.append(state_hours)
            state_n += 1
        for clock in sorted(set(clocks)):
            dues.append(base + timedelta(hours=hour + clock))
        if reported > min(clocks):
            late += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("incidents", str(len(rows))),
        ("cyber_n", str(cyber_n)),
        ("ransom_n", str(ransom_n)),
        ("state_n", str(state_n)),
        ("late", str(late)),
        ("first_due", min(dues).strftime("%Y-%m-%dT%H:%M")),
        ("last_due", max(dues).strftime("%Y-%m-%dT%H:%M")),
        ("verdict", "PASS" if late == 0 else "FAIL"),
    ]


# ---------------------------------------------------------------- 7. cjis controls


def _solve_cjis(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "cjis_controls"), "cjis_controls")
    if set(params) != {"aes", "fips"}:
        _fail("cjis_controls needs aes and fips")
    aes_min = _int(params["aes"], "aes")
    fips_min = _int(params["fips"], "fips")
    if aes_min < 128 or fips_min not in (2, 3):
        _fail("cjis_controls floor values are invalid")
    rows = _rows(_one(pairs, "cjis_staff"), "cjis_staff", 6)
    cleared = 0
    aes_fail = 0
    fips_fail = 0
    aa_fail = 0
    fp_fail = 0
    add_fail = 0
    for row in rows:
        bits = _int(row[1], "aes bits")
        level = _int(row[2], "fips level")
        aa = _flags(row[3], "advanced authentication")
        fp = _flags(row[4], "fingerprint")
        add = _flags(row[5], "addendum")
        good = bits >= aes_min and level >= fips_min and aa and fp and add
        if bits < aes_min:
            aes_fail += 1
        if level < fips_min:
            fips_fail += 1
        if not aa:
            aa_fail += 1
        if not fp:
            fp_fail += 1
        if not add:
            add_fail += 1
        if good:
            cleared += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("staff", str(len(rows))),
        ("cleared", str(cleared)),
        ("aes_fail", str(aes_fail)),
        ("fips_fail", str(fips_fail)),
        ("aa_fail", str(aa_fail)),
        ("fp_fail", str(fp_fail)),
        ("add_fail", str(add_fail)),
        ("verdict", "PASS" if cleared == len(rows) else "FAIL"),
    ]


# ---------------------------------------------------------------- 8. cla dco roster


def _solve_cla(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "cla_policy"), "cla_policy")
    if set(params) != {"corp", "dco"}:
        _fail("cla_policy needs corp and dco")
    corp_ok = _int(params["corp"], "corp") == 1
    dco_ok = _int(params["dco"], "dco") == 1
    rows = _rows(_one(pairs, "cla_contributors"), "cla_contributors", 4)
    signed = 0
    unsigned = 0
    corp_n = 0
    ind_n = 0
    for row in rows:
        if "@" not in row[1]:
            _fail("cla_contributors needs an email address")
        if row[2] not in ("ind", "corp", "missing"):
            _fail("cla_contributors cla must be ind, corp or missing")
        state = _int(row[3], "signed flag")
        if state not in (0, 1):
            _fail("signed flag must be 0 or 1")
        if row[2] == "corp":
            corp_n += 1
        if row[2] == "ind":
            ind_n += 1
        valid = state == 1 and (row[2] == "ind" or (row[2] == "corp" and corp_ok))
        if state == 0 and row[2] == "missing" and dco_ok:
            valid = True
        if valid:
            signed += 1
        else:
            unsigned += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("contributors", str(len(rows))),
        ("signed", str(signed)),
        ("unsigned", str(unsigned)),
        ("corp_n", str(corp_n)),
        ("ind_n", str(ind_n)),
        ("dco", "yes" if dco_ok else "no"),
        ("verdict", "PASS" if unsigned == 0 else "FAIL"),
    ]


# ---------------------------------------------------------------- 9. class waterfall


def _solve_waterfall(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "fund_terms"), "fund_terms")
    if set(params) != {"gross", "fees", "costs", "awards", "admin"}:
        _fail("fund_terms needs gross, fees, costs, awards and admin")
    gross = _int(params["gross"], "gross")
    fees = _int(params["fees"], "fees")
    costs = _int(params["costs"], "costs")
    awards = _int(params["awards"], "awards")
    admin = _int(params["admin"], "admin")
    if min(gross, fees, costs, awards, admin) < 0:
        _fail("fund terms must be zero or above")
    net = gross - fees - costs - awards - admin
    if net < 0:
        _fail("the fund deductions exceed the gross fund")
    rows = _rows(_one(pairs, "settlement_claims"), "settlement_claims", 2)
    claims = []
    for row in rows:
        amount = _int(row[1], "claim")
        if amount < 0:
            _fail("claims must be zero or above")
        claims.append((row[0], amount))
    claim_total = sum(amount for _, amount in claims)
    if claim_total <= 0:
        _fail("claims must total above zero")
    base = []
    remainders = []
    for index, (row_id, amount) in enumerate(claims):
        numerator = net * amount
        base.append(numerator // claim_total)
        remainders.append((-(numerator % claim_total), index))
    leftover = net - sum(base)
    allocate = [0] * len(claims)
    for _, index in sorted(remainders)[:leftover]:
        allocate[index] = 1
    paid = sum(base) + sum(allocate)
    residual = net - paid
    penny_rows = sum(allocate)
    top_index = max(range(len(claims)), key=lambda i: (base[i] + allocate[i], -i))
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("claims_cents", str(claim_total)),
        ("net_cents", str(net)),
        ("paid_cents", str(paid)),
        ("residual", str(residual)),
        ("top_claim", claims[top_index][0]),
        ("penny_rows", str(penny_rows)),
        ("verdict", "PASS" if paid == net else "FAIL"),
    ]


# ---------------------------------------------------------------- 10. cle cpe credits


def _solve_cle(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "cle_rule"), "cle_rule")
    if set(params) != {"general", "ethics", "bias", "carry"}:
        _fail("cle_rule needs general, ethics, bias and carry")
    minimum = {key: _dec(params[key], key) for key in ("general", "ethics", "bias")}
    carry_cap = _dec(params["carry"], "carry")
    if min(minimum.values()) < 0 or carry_cap < 0:
        _fail("cle_rule minimums must be zero or above")
    cycle_month = _month(day[:7], "Date")
    rows = _rows(_one(pairs, "cle_courses"), "cle_courses", 4)
    sums = {"general": ZERO, "ethics": ZERO, "bias": ZERO}
    in_cycle = 0
    for row in rows:
        done = _month(row[1], "completed month")
        if row[2] not in sums:
            _fail("cle_courses category must be general, ethics or bias")
        credits = _dec(row[3], "credits")
        if credits < 0:
            _fail("credits must be zero or above")
        if done <= cycle_month:
            in_cycle += 1
            sums[row[2]] += credits
    excess = sum(max(ZERO, sums[key] - minimum[key]) for key in sums)
    carry = min(carry_cap, excess)
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("courses", str(len(rows))),
        ("in_cycle", str(in_cycle)),
        ("general", _s(sums["general"], 2)),
        ("ethics", _s(sums["ethics"], 2)),
        ("bias", _s(sums["bias"], 2)),
        ("total", _s(sums["general"] + sums["ethics"] + sums["bias"], 2)),
        ("carry", _s(carry, 2)),
        ("verdict", "PASS" if all(sums[key] >= minimum[key] for key in sums) else "FAIL"),
    ]


# ---------------------------------------------------------------- 11. clean room dpa


def _solve_dpa(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "dpa_terms"), "dpa_terms")
    if set(params) != {"reid", "cell", "notice"}:
        _fail("dpa_terms needs reid, cell and notice")
    if params["reid"] != "ban":
        _fail("dpa_terms reid must be ban")
    cell_min = _int(params["cell"], "cell")
    notice_max = _int(params["notice"], "notice")
    rows = _rows(_one(pairs, "dpa_clauses"), "dpa_clauses", 3)
    found = {}
    for row in rows:
        if row[1] not in ("reid", "cell", "notice"):
            _fail("dpa_clauses clause must be reid, cell or notice")
        if row[1] in found:
            _fail("dpa_clauses must not repeat a clause")
        found[row[1]] = row[2]
    missing = sum(1 for key in ("reid", "cell", "notice") if key not in found)
    reid_ok = found.get("reid") == "ban"
    cell_ok = "cell" in found and _int(found["cell"], "cell") >= cell_min
    notice_ok = "notice" in found and _int(found["notice"], "notice") <= notice_max
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("clauses", str(len(rows))),
        ("missing", str(missing)),
        ("reid_ok", "yes" if reid_ok else "no"),
        ("cell_ok", "yes" if cell_ok else "no"),
        ("notice_ok", "yes" if notice_ok else "no"),
        ("verdict", "PASS" if missing == 0 and reid_ok and cell_ok and notice_ok else "FAIL"),
    ]


# ---------------------------------------------------------------- 12. clean room provenance


def _solve_provenance(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "provenance_bans"), "provenance_bans")
    if set(params) != {"taint", "max"}:
        _fail("provenance_bans needs taint and max")
    taint = [part.strip() for part in params["taint"].split(",") if part.strip()]
    if not taint:
        _fail("provenance_bans taint must list at least one member")
    allowed = _int(params["max"], "max")
    if allowed < 0:
        _fail("provenance_bans max must be zero or above")
    rows = _rows(_one(pairs, "provenance_events"), "provenance_events", 3)
    commits = 0
    reviews = 0
    hits = 0
    for row in rows:
        if row[2] not in ("commit", "review", "comment"):
            _fail("provenance_events kind must be commit, review or comment")
        if row[2] == "commit":
            commits += 1
        if row[2] == "review":
            reviews += 1
        if row[1] in taint:
            hits += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("events", str(len(rows))),
        ("commits", str(commits)),
        ("reviews", str(reviews)),
        ("tainted", str(len(taint))),
        ("hits", str(hits)),
        ("verdict", "PASS" if hits <= allowed else "FAIL"),
    ]


# ---------------------------------------------------------------- 13. clery geography


def _solve_clery(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "clery_geo"), "clery_geo")
    if set(params) != {"on", "house", "non", "pub"}:
        _fail("clery_geo needs on, house, non and pub")
    required = {key: _int(value, key) == 1 for key, value in params.items()}
    rows = _rows(_one(pairs, "clery_crimes"), "clery_crimes", 3)
    counts = {key: 0 for key in CLERY_GEO}
    unknown = 0
    for row in rows:
        bad = row[1] not in counts or row[2] not in CRIME_SET
        if row[1] in counts:
            counts[row[1]] += 1
        if bad:
            unknown += 1
    gap = sum(1 for key in counts if required[key] and counts[key] == 0)
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("crimes", str(len(rows))),
        ("on_n", str(counts["on"])),
        ("housing_n", str(counts["house"])),
        ("non_n", str(counts["non"])),
        ("public_n", str(counts["pub"])),
        ("unknown", str(unknown)),
        ("verdict", "PASS" if unknown == 0 and gap == 0 else "FAIL"),
    ]


# ---------------------------------------------------------------- 14. trial budget terms


def _solve_cta(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "cta_terms"), "cta_terms")
    if set(params) != {"sponsor", "pub", "own", "indem"}:
        _fail("cta_terms needs sponsor, pub, own and indem")
    sponsor = params["sponsor"].strip()
    pub_days = _int(params["pub"], "pub")
    owner = params["own"]
    indem = params["indem"]
    if not sponsor:
        _fail("cta_terms sponsor must be filled")
    if owner not in ("sponsor", "site"):
        _fail("cta_terms own must be sponsor or site")
    if indem != "subject":
        _fail("cta_terms indem must cover subject injury")
    rows = _rows(_one(pairs, "cta_items"), "cta_items", 4)
    per_patient = 0
    for row in rows:
        visits = _int(row[2], "visits")
        fee = _int(row[3], "fee")
        if visits <= 0 or fee < 0:
            _fail("cta_items visits must be positive and fees zero or above")
        per_patient += visits * fee
    pub_ok = 30 <= pub_days <= 90
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("items", str(len(rows))),
        ("sponsor", sponsor),
        ("per_patient", str(per_patient)),
        ("pub_days", str(pub_days)),
        ("pub_ok", "yes" if pub_ok else "no"),
        ("owner", owner),
        ("verdict", "PASS" if pub_ok else "FAIL"),
    ]


# ---------------------------------------------------------------- 15. clm billing parity


def _solve_clm(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "clm_terms"), "clm_terms")
    if set(params) != {"acv", "seats", "renew"}:
        _fail("clm_terms needs acv, seats and renew")
    contract = {
        "acv": _int(params["acv"], "acv"),
        "seats": _int(params["seats"], "seats"),
        "renew": _date(params["renew"], "renew").isoformat(),
    }
    if contract["acv"] < 0 or contract["seats"] < 0:
        _fail("clm_terms values must be zero or above")
    rows = _rows(_one(pairs, "erp_fields"), "erp_fields", 3)
    billed = {}
    for row in rows:
        if row[1] not in contract:
            _fail("erp_fields field must be acv, seats or renew")
        if row[1] in billed:
            _fail("erp_fields must not repeat a field")
        billed[row[1]] = row[2]
    if set(billed) != set(contract):
        _fail("erp_fields must hold acv, seats and renew")
    billed_acv = _int(billed["acv"], "billed acv")
    billed_seats = _int(billed["seats"], "billed seats")
    billed_renew = _date(billed["renew"], "billed renew").isoformat()
    mismatches = 0
    if billed_acv != contract["acv"]:
        mismatches += 1
    if billed_seats != contract["seats"]:
        mismatches += 1
    if billed_renew != contract["renew"]:
        mismatches += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("fields", str(len(rows))),
        ("mismatches", str(mismatches)),
        ("acv_delta", str(billed_acv - contract["acv"])),
        ("seat_delta", str(billed_seats - contract["seats"])),
        ("renew_ok", "yes" if billed_renew == contract["renew"] else "no"),
        ("verdict", "PASS" if mismatches == 0 else "FAIL"),
    ]


# ---------------------------------------------------------------- 16. bucket public lock


def _solve_bucket(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "bucket_policy"), "bucket_policy")
    if set(params) != {"kms", "lock_days"}:
        _fail("bucket_policy needs kms and lock_days")
    kms_required = _int(params["kms"], "kms") == 1
    lock_days = _int(params["lock_days"], "lock_days")
    if lock_days < 0:
        _fail("bucket_policy lock_days must be zero or above")
    rows = _rows(_one(pairs, "bucket_rows"), "bucket_rows", 5)
    public_fail = 0
    kms_fail = 0
    lock_fail = 0
    archive = 0
    for row in rows:
        block = _flags(row[1], "block public")
        if row[2] not in ("kms", "sse-s3", "none"):
            _fail("bucket_rows sse must be kms, sse-s3 or none")
        lock = _flags(row[3], "object lock")
        if row[4] not in ("archive", "live"):
            _fail("bucket_rows class must be archive or live")
        if not block:
            public_fail += 1
        if kms_required and row[2] != "kms":
            kms_fail += 1
        if row[4] == "archive":
            archive += 1
            if not lock or lock_days < 90:
                lock_fail += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("buckets", str(len(rows))),
        ("public_fail", str(public_fail)),
        ("kms_fail", str(kms_fail)),
        ("lock_fail", str(lock_fail)),
        ("archive", str(archive)),
        ("verdict", "PASS" if public_fail == 0 and kms_fail == 0 and lock_fail == 0 else "FAIL"),
    ]


# ---------------------------------------------------------------- 17. egress waiver exit


def _solve_egress(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "exit_terms"), "exit_terms")
    if set(params) != {"grace", "waiver", "notice"}:
        _fail("exit_terms needs grace, waiver and notice")
    grace_min = _int(params["grace"], "grace")
    waiver_need = _int(params["waiver"], "waiver")
    notice_min = _int(params["notice"], "notice")
    if min(grace_min, waiver_need, notice_min) < 0 or waiver_need > 100:
        _fail("exit_terms bounds are invalid")
    rows = _rows(_one(pairs, "exit_clauses"), "exit_clauses", 3)
    found = {}
    for row in rows:
        if row[1] not in ("grace", "waiver", "notice"):
            _fail("exit_clauses clause must be grace, waiver or notice")
        if row[1] in found:
            _fail("exit_clauses must not repeat a clause")
        found[row[1]] = row[2]
    missing = sum(1 for key in ("grace", "waiver", "notice") if key not in found)
    grace = _int(found["grace"], "grace") if "grace" in found else 0
    waiver = _int(found["waiver"], "waiver") if "waiver" in found else 0
    notice = _int(found["notice"], "notice") if "notice" in found else 0
    grace_ok = "grace" in found and grace >= grace_min
    waiver_ok = "waiver" in found and waiver >= waiver_need
    notice_ok = "notice" in found and notice >= notice_min
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("clauses", str(len(rows))),
        ("grace", str(grace)),
        ("waiver", str(waiver)),
        ("notice", str(notice)),
        ("grace_ok", "yes" if grace_ok else "no"),
        ("waiver_ok", "yes" if waiver_ok else "no"),
        ("notice_ok", "yes" if notice_ok else "no"),
        ("verdict", "PASS" if missing == 0 and grace_ok and waiver_ok and notice_ok else "FAIL"),
    ]


# ---------------------------------------------------------------- 18. marketplace drawdown


def _solve_offer(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "offer_terms"), "offer_terms")
    if set(params) != {"commit", "months", "over"}:
        _fail("offer_terms needs commit, months and over")
    commit = _int(params["commit"], "commit")
    months = _int(params["months"], "months")
    over = _int(params["over"], "over")
    if commit < 0 or months <= 0 or not 0 <= over <= 100:
        _fail("offer_terms bounds are invalid")
    rows = _rows(_one(pairs, "offer_installments"), "offer_installments", 3)
    installments = []
    for row in rows:
        due = _month(row[1], "installment month")
        amount = _int(row[2], "installment amount")
        if amount < 0:
            _fail("installment amounts must be zero or above")
        installments.append((due, amount))
    installments.sort(key=lambda item: item[0])
    scheduled = sum(amount for _, amount in installments)
    gap = commit - scheduled
    monthly = len(installments) >= 2 and all(
        _add_months(installments[index][0], 1) == installments[index + 1][0]
        for index in range(len(installments) - 1)
    )
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("installments", str(len(rows))),
        ("scheduled", str(scheduled)),
        ("gap", str(gap)),
        ("first_due", installments[0][0].strftime("%Y-%m")),
        ("last_due", installments[-1][0].strftime("%Y-%m")),
        ("monthly", "yes" if monthly else "no"),
        ("verdict", "PASS" if gap == 0 and monthly and len(rows) == months else "FAIL"),
    ]


# ---------------------------------------------------------------- 19. sprs score


def _solve_sprs(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "sprs_scale"), "sprs_scale")
    if set(params) != {"start", "floor"}:
        _fail("sprs_scale needs start and floor")
    start = _int(params["start"], "start")
    floor = _int(params["floor"], "floor")
    if start != 110 or floor > start:
        _fail("sprs_scale must start at 110 with a lower floor")
    rows = _rows(_one(pairs, "sprs_controls"), "sprs_controls", 3)
    deducted = 0
    open_controls = 0
    for row in rows:
        points = _int(row[1], "points")
        if points not in (1, 3, 5):
            _fail("sprs_controls points must be 1, 3 or 5")
        done = _flags(row[2], "implemented")
        if not done:
            deducted += points
            open_controls += 1
    score = start - deducted
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("controls", str(len(rows))),
        ("open", str(open_controls)),
        ("deducted", str(deducted)),
        ("score", str(score)),
        ("floor", str(floor)),
        ("verdict", "PASS" if score >= floor else "FAIL"),
    ]


# ---------------------------------------------------------------- 20. cmp beacon diff


def _solve_cmp(pairs):
    name, day = _entity_date(pairs)
    params = _fields(_one(pairs, "cmp_vendors"), "cmp_vendors")
    if set(params) != {"allow", "consent"}:
        _fail("cmp_vendors needs allow and consent")
    allow = {part.strip().casefold() for part in params["allow"].split(",") if part.strip()}
    if not allow:
        _fail("cmp_vendors allow must list at least one host")
    if params["consent"] != "none":
        _fail("cmp_vendors consent must be none")
    rows = _rows(_one(pairs, "cmp_hosts"), "cmp_hosts", 3)
    before = 0
    undeclared = 0
    for row in rows:
        if row[2] not in ("before", "after"):
            _fail("cmp_hosts state must be before or after")
        if row[2] == "before":
            before += 1
            if row[1].casefold() not in allow:
                undeclared += 1
    return [
        ("entity", name),
        ("date", day),
        ("ids", _ids(rows)),
        ("hosts", str(len(rows))),
        ("before", str(before)),
        ("allowed", str(len(allow))),
        ("undeclared", str(undeclared)),
        ("verdict", "PASS" if undeclared == 0 else "FAIL"),
    ]


SOLVERS = {
    "leg-cftc-swap-reporting-clock": _solve_cftc,
    "leg-charity-990-sched-b-redact": _solve_schedb,
    "leg-charter-share-headroom-qa": _solve_charter,
    "leg-ci-runner-isolation-audit": _solve_runner,
    "leg-circular-definition-graph": _solve_graph,
    "leg-ciria-state-cyber-report": _solve_ciria,
    "leg-cjis-vendor-compliance-chk": _solve_cjis,
    "leg-cla-dco-roster-audit": _solve_cla,
    "leg-class-settlement-waterfall": _solve_waterfall,
    "leg-cle-cpe-license-credits": _solve_cle,
    "leg-clean-room-dpa-prohibit": _solve_dpa,
    "leg-cleanroom-provenance-audit": _solve_provenance,
    "leg-clery-act-crime-geo-audit": _solve_clery,
    "leg-clinical-trial-budget-terms": _solve_cta,
    "leg-clm-erp-billing-parity": _solve_clm,
    "leg-cloud-bucket-public-lock": _solve_bucket,
    "leg-cloud-egress-termination-fee": _solve_egress,
    "leg-cloud-marketplace-offer": _solve_offer,
    "leg-cmmc-sprs-score-calc": _solve_sprs,
    "leg-cmp-beacon-sync-audit": _solve_cmp,
}


TOP_KEYS = {"task_id", "lines", "proof"}

GRADE_FIELDS = {
    "leg-cftc-swap-reporting-clock": (
        "entity", "date", "ids", "swaps", "on_time", "late", "bad_ids", "deadline", "worst_min", "verdict",
    ),
    "leg-charity-990-sched-b-redact": (
        "entity", "date", "ids", "donors", "leaks", "total", "stated", "tie", "verdict",
    ),
    "leg-charter-share-headroom-qa": (
        "entity", "date", "ids", "classes", "exposure", "authorized", "headroom", "over", "util_pct", "verdict",
    ),
    "leg-ci-runner-isolation-audit": (
        "entity", "date", "ids", "runners", "self", "exposed", "prt_secrets", "verdict",
    ),
    "leg-circular-definition-graph": (
        "entity", "date", "ids", "nodes", "edges", "roots", "cycles", "self_loops", "verdict",
    ),
    "leg-ciria-state-cyber-report": (
        "entity", "date", "ids", "incidents", "cyber_n", "ransom_n", "state_n", "late", "first_due", "last_due", "verdict",
    ),
    "leg-cjis-vendor-compliance-chk": (
        "entity", "date", "ids", "staff", "cleared", "aes_fail", "fips_fail", "aa_fail", "fp_fail", "add_fail", "verdict",
    ),
    "leg-cla-dco-roster-audit": (
        "entity", "date", "ids", "contributors", "signed", "unsigned", "corp_n", "ind_n", "dco", "verdict",
    ),
    "leg-class-settlement-waterfall": (
        "entity", "date", "ids", "claims_cents", "net_cents", "paid_cents", "residual", "top_claim", "penny_rows", "verdict",
    ),
    "leg-cle-cpe-license-credits": (
        "entity", "date", "ids", "courses", "in_cycle", "general", "ethics", "bias", "total", "carry", "verdict",
    ),
    "leg-clean-room-dpa-prohibit": (
        "entity", "date", "ids", "clauses", "missing", "reid_ok", "cell_ok", "notice_ok", "verdict",
    ),
    "leg-cleanroom-provenance-audit": (
        "entity", "date", "ids", "events", "commits", "reviews", "tainted", "hits", "verdict",
    ),
    "leg-clery-act-crime-geo-audit": (
        "entity", "date", "ids", "crimes", "on_n", "housing_n", "non_n", "public_n", "unknown", "verdict",
    ),
    "leg-clinical-trial-budget-terms": (
        "entity", "date", "ids", "items", "sponsor", "per_patient", "pub_days", "pub_ok", "owner", "verdict",
    ),
    "leg-clm-erp-billing-parity": (
        "entity", "date", "ids", "fields", "mismatches", "acv_delta", "seat_delta", "renew_ok", "verdict",
    ),
    "leg-cloud-bucket-public-lock": (
        "entity", "date", "ids", "buckets", "public_fail", "kms_fail", "lock_fail", "archive", "verdict",
    ),
    "leg-cloud-egress-termination-fee": (
        "entity", "date", "ids", "clauses", "grace", "waiver", "notice", "grace_ok", "waiver_ok", "notice_ok", "verdict",
    ),
    "leg-cloud-marketplace-offer": (
        "entity", "date", "ids", "installments", "scheduled", "gap", "first_due", "last_due", "monthly", "verdict",
    ),
    "leg-cmmc-sprs-score-calc": (
        "entity", "date", "ids", "controls", "open", "deducted", "score", "floor", "verdict",
    ),
    "leg-cmp-beacon-sync-audit": (
        "entity", "date", "ids", "hosts", "before", "allowed", "undeclared", "verdict",
    ),
}


class _Card:
    __slots__ = ("task_id", "pairs", "text", "lines", "proof")

    def __init__(self, task_id, pairs, text, lines, proof=None):
        self.task_id = task_id
        self.pairs = pairs
        self.text = text
        self.lines = lines
        self.proof = proof


def _label_key(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).casefold()).strip("_")


def _answer_pairs(lines):
    if not isinstance(lines, list):
        _fail("lines must be an array of strings")
    out = []
    for raw in lines:
        if not isinstance(raw, str):
            _fail("every lines entry must be a string")
        for part in raw.replace("\r", "\n").split("\n"):
            entry = _clean(part)
            if not entry:
                continue
            if not entry.isascii():
                _fail("every answer line must be ASCII text")
            if "<" in entry or ">" in entry:
                _fail("copy real data lines from the brief, never angle-bracket placeholders")
            if ":" in entry:
                label, value = entry.split(":", 1)
            elif "=" in entry:
                label, value = entry.split("=", 1)
            else:
                _fail("every answer line must hold a label and a value")
            label = label.strip()
            value = value.strip()
            if not label or not value:
                _fail("every answer line needs a filled label and value")
            out.append((label, value))
    if not out:
        _fail("the card has no answer rows")
    return out


def _parse_candidate(text):
    raw = (text or "").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object with task_id, lines and proof."]
    try:
        data = json.loads(raw)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Output one raw JSON object with task_id, lines and proof."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be one JSON object with task_id, lines and proof."]
    if set(data) != TOP_KEYS:
        return None, ["FIX: Output must have exactly three keys: task_id, lines and proof."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: task_id must be one of the twenty supported task ids."]
    lines = data["lines"]
    if not isinstance(lines, list) or not 2 <= len(lines) <= 16:
        return None, ["FIX: lines must be an array of 2 to 16 strings."]
    if any(not isinstance(line, str) for line in lines):
        return None, ["FIX: every lines entry must be a string."]
    proof = data["proof"]
    if not isinstance(proof, str) or re.fullmatch(r"[0-9a-f]{16}", proof) is None:
        return None, ["FIX: proof must be the sixteen-character digest printed with the rendered card."]
    try:
        pairs = _answer_pairs(lines)
    except CardError as exc:
        return None, ["FIX: " + str(exc)]
    return _Card(task_id, pairs, "\n".join(lines), list(lines), proof), []


def _parse_source(text):
    if not isinstance(text, str) or not text.strip():
        return None, ["FIX: The brief is missing."]
    try:
        data = json.loads(text)
    except ValueError:
        return None, ["FIX: The brief is not valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: The brief must be one JSON object."]
    if set(data) != {"task_id", "lines"}:
        return None, ["FIX: The brief must have exactly task_id and lines."]
    task_id = data["task_id"]
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, ["FIX: The brief task_id is not supported."]
    lines = data["lines"]
    if not isinstance(lines, list) or not 1 <= len(lines) <= 16:
        return None, ["FIX: The brief lines must be an array of strings."]
    try:
        pairs = _brief_pairs(lines, task_id)
        _check_keys(pairs, task_id)
    except CardError as exc:
        return None, ["FIX: The brief is invalid. " + str(exc)]
    return _Card(task_id, pairs, "\n".join(str(line) for line in lines), [str(line) for line in lines]), []


def _diff_rows(want, got):
    if len(got.pairs) != len(want):
        return ["FIX: lines has the wrong row count for this task. Copy one answer row per brief key."]
    fixes = []
    for index, (label, value) in enumerate(want):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append("FIX: lines[" + str(index) + "] must be the " + label + " row.")
        elif got_value != value:
            fixes.append("FIX: lines[" + str(index) + "] has the wrong value for " + label + ".")
    return fixes


def _ground(source, got):
    fixes = []
    for index, (label, value) in enumerate(got.pairs):
        key = _label_key(label)
        if key == "entity":
            if value not in source.text:
                fixes.append("FIX: lines[" + str(index) + "] must copy the entity from the brief verbatim.")
        elif key == "date":
            if value not in source.text:
                fixes.append("FIX: lines[" + str(index) + "] must copy the date from the brief verbatim.")
        elif key == "ids":
            tokens = [token.strip() for token in value.split(",") if token.strip()]
            if not tokens or any(token not in source.text for token in tokens):
                fixes.append("FIX: lines[" + str(index) + "] must copy every brief record id verbatim.")
    return fixes


def check_runtime(input_text, output):
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    source, fixes = _parse_source(input_text)
    if source is None:
        return fixes
    if card.task_id != source.task_id:
        return ["FIX: task_id must equal the brief task id."]
    try:
        name, day = _entity_date(source.pairs)
        params, data = _canon_inputs(source.pairs, source.task_id)
        want = SOLVERS[source.task_id](source.pairs)
    except CardError:
        return ["FIX: The brief rows could not be solved. Copy the brief rows exactly."]
    want_lines = [label + ": " + value for label, value in want]
    if card.proof != proof_of(source.task_id, name, day, params, data, want_lines):
        return ["FIX: proof does not match the rendered card. Output the rendered card unchanged."]
    fixes = _diff_rows(want, card)
    if fixes:
        return fixes
    return _ground(source, card)


def _value(got, label):
    key = _label_key(label)
    for name, value in got.pairs:
        if _label_key(name) == key:
            return value
    return None


def _int_value(got, label):
    value = _value(got, label)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _dec_value(got, label):
    value = _value(got, label)
    if value is None:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _date_value(got, label):
    value = _value(got, label)
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _datetime_value(got, label):
    value = _value(got, label)
    if value is None:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _diff_fields(got, exp):
    fields = GRADE_FIELDS.get(got.task_id, ())
    if len(got.pairs) != len(fields):
        return ["FAIL: lines must hold one row per expected field for this task."]
    fixes = []
    for index, label in enumerate(fields):
        got_label, got_value = got.pairs[index]
        if _label_key(got_label) != _label_key(label):
            fixes.append("FAIL: lines[" + str(index) + "] must be the " + label + " row.")
        elif label in exp and exp[label] != got_value:
            fixes.append("FAIL: " + label + " does not match the expected card.")
    return fixes


def _ints(got, labels):
    values = [_int_value(got, label) for label in labels]
    return None if any(value is None for value in values) else [int(value) for value in values]


def _verdict(got):
    return _value(got, "verdict")


def _grade_cftc(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("swaps", "on_time", "late", "bad_ids", "worst_min"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the swap clock audit needs whole counts zero or above."]
    swaps, on_time, late, bad_ids, worst = values
    if on_time + late != swaps or bad_ids > swaps:
        return ["FAIL: on-time and late swaps must add up to the swap count."]
    deadline = _date_value(got, "deadline")
    base = _date_value(got, "date")
    if deadline is None or base is None or deadline <= base or deadline.weekday() >= 5:
        return ["FAIL: the confirmation deadline must be a business day after the execution date."]
    if (_verdict(got) == "PASS") != (late == 0 and bad_ids == 0):
        return ["FAIL: the clock verdict must follow late submissions and invalid identifiers."]
    return []


def _grade_schedb(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("donors", "leaks", "total", "stated"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the Schedule B card needs donor counts and zero or more dollars."]
    donors, leaks, total, stated = values
    if leaks > donors:
        return ["FAIL: donor leaks must stay inside the donor count."]
    if (_value(got, "tie") == "yes") != (total == stated):
        return ["FAIL: the contribution tie must equal the stated total."]
    if (_verdict(got) == "PASS") != (leaks == 0 and total == stated):
        return ["FAIL: the redaction verdict must follow donor leaks and the contribution tie."]
    return []


def _grade_charter(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("classes", "exposure", "authorized", "headroom", "over"))
    if values is None or values[0] < 1 or min(values[1], values[2], values[4]) < 0 or values[4] > values[0]:
        return ["FAIL: the charter card needs a class count and zero or more shares."]
    classes, exposure, authorized, headroom, over = values
    if headroom != authorized - exposure:
        return ["FAIL: headroom must equal authorized shares minus fully diluted exposure."]
    rate = _dec_value(got, "util_pct")
    if rate is None or authorized <= 0 or rate < ZERO:
        return ["FAIL: utilization must be a zero or higher percentage."]
    if (_verdict(got) == "PASS") != (over == 0):
        return ["FAIL: the charter verdict must follow over-issuance by class."]
    return []


def _grade_runner(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("runners", "self", "exposed", "prt_secrets"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the runner audit needs runner counts zero or above."]
    runners, self_hosted, exposed, prt = values
    if self_hosted > runners or exposed > self_hosted or prt > runners:
        return ["FAIL: self-hosted and exposed runners must stay inside the runner count."]
    if (_verdict(got) == "PASS") != (exposed == 0 and prt == 0):
        return ["FAIL: the isolation verdict must follow fork exposure and target secrets."]
    return []


def _grade_graph(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("nodes", "edges", "roots", "cycles", "self_loops"))
    if values is None or values[0] < 1 or min(values[1:]) < 0:
        return ["FAIL: the definition graph needs nodes and zero or more edges."]
    nodes, edges, roots, cycles, self_loops = values
    if cycles > nodes or self_loops > edges or roots > nodes:
        return ["FAIL: graph cycles and self loops must stay inside the node and edge counts."]
    if (_verdict(got) == "PASS") != (cycles == 0 and self_loops == 0):
        return ["FAIL: the graph verdict must follow cycles and self references."]
    return []


def _grade_ciria(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("incidents", "cyber_n", "ransom_n", "state_n", "late"))
    if values is None or values[0] < 1 or min(values[1:]) < 0:
        return ["FAIL: the incident log needs counts zero or above."]
    incidents, cyber_n, ransom_n, state_n, late = values
    if max(cyber_n, ransom_n, state_n) > incidents:
        return ["FAIL: each reporting duty count must stay inside the incident count."]
    first = _datetime_value(got, "first_due")
    last = _datetime_value(got, "last_due")
    if first is None or last is None or first > last:
        return ["FAIL: the reporting clocks need ordered due times."]
    if (_verdict(got) == "PASS") != (late == 0):
        return ["FAIL: the reporting verdict must follow late submissions."]
    return []


def _grade_cjis(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("staff", "cleared", "aes_fail", "fips_fail", "aa_fail", "fp_fail", "add_fail"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the CJIS card needs staff and failure counts zero or above."]
    staff, cleared, aes_fail, fips_fail, aa_fail, fp_fail, add_fail = values
    if cleared > staff or max(aes_fail, fips_fail, aa_fail, fp_fail, add_fail) > staff:
        return ["FAIL: cleared staff and each failure count must stay inside the staff count."]
    if (_verdict(got) == "PASS") != (cleared == staff):
        return ["FAIL: the CJIS verdict must require every staff member to clear."]
    return []


def _grade_cla(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("contributors", "signed", "unsigned", "corp_n", "ind_n"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the CLA roster needs contributor counts zero or above."]
    contributors, signed, unsigned, corp_n, ind_n = values
    if signed + unsigned != contributors:
        return ["FAIL: signed plus unsigned contributors must equal the roster count."]
    if corp_n + ind_n > contributors:
        return ["FAIL: corporate and individual counts must stay inside the roster."]
    if _value(got, "dco") not in ("yes", "no"):
        return ["FAIL: the DCO flag must be yes or no."]
    if (_verdict(got) == "PASS") != (unsigned == 0):
        return ["FAIL: the roster verdict must follow unsigned contributors."]
    return []


def _grade_waterfall(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("claims_cents", "net_cents", "paid_cents", "residual", "penny_rows"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the waterfall needs positive claims and zero or more cents."]
    claims, net, paid, residual, penny_rows = values
    if paid + residual != net:
        return ["FAIL: paid awards plus the residual must equal the net fund."]
    if penny_rows > claims:
        return ["FAIL: the penny rows must stay inside the claim count."]
    if (_verdict(got) == "PASS") != (paid == net):
        return ["FAIL: the waterfall verdict must require every net cent to be allocated."]
    return []


def _grade_cle(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("courses", "in_cycle"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the credit audit needs courses and in-cycle counts zero or above."]
    courses, in_cycle = values
    if in_cycle > courses:
        return ["FAIL: in-cycle courses must stay inside the course count."]
    parts = [_dec_value(got, label) for label in ("general", "ethics", "bias", "total", "carry")]
    if any(part is None for part in parts):
        return ["FAIL: the credit totals must be decimals."]
    general, ethics, bias, total, carry = parts
    if min(general, ethics, bias, total, carry) < 0:
        return ["FAIL: credit totals must be zero or above."]
    if _q(total, 2) != _q(general + ethics + bias, 2):
        return ["FAIL: the total credits must equal the general, ethics and bias sums."]
    if carry > total:
        return ["FAIL: carry-over credits must stay inside the total."]
    return []


def _grade_dpa(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("clauses", "missing"))
    if values is None or not 1 <= values[0] <= 3 or values[1] < 0:
        return ["FAIL: the clean room card needs one to three clauses."]
    clauses, missing = values
    if missing != 3 - clauses:
        return ["FAIL: every one of the three required clauses must appear once."]
    oks = [_value(got, label) for label in ("reid_ok", "cell_ok", "notice_ok")]
    if any(value not in ("yes", "no") for value in oks):
        return ["FAIL: each clause check must be yes or no."]
    if (_verdict(got) == "PASS") != (missing == 0 and all(value == "yes" for value in oks)):
        return ["FAIL: the clean room verdict must follow all three clause checks."]
    return []


def _grade_provenance(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("events", "commits", "reviews", "tainted", "hits"))
    if values is None or values[0] < 1 or values[3] < 1 or min(values) < 0:
        return ["FAIL: the provenance card needs events and at least one tainted member."]
    events, commits, reviews, tainted, hits = values
    if commits + reviews > events or hits > events:
        return ["FAIL: commit, review and tainted hit counts must stay inside the event count."]
    if (_verdict(got) == "PASS") != (hits == 0):
        return ["FAIL: the provenance verdict must follow tainted author hits."]
    return []


def _grade_clery(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("crimes", "on_n", "housing_n", "non_n", "public_n", "unknown"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the Clery rollup needs crime counts zero or above."]
    crimes, on_n, housing_n, non_n, public_n, unknown = values
    if on_n + housing_n + non_n + public_n > crimes or unknown > crimes:
        return ["FAIL: geography and unknown counts must stay inside the crime count."]
    if unknown > 0 and _verdict(got) == "PASS":
        return ["FAIL: unrecognized geography or crimes cannot pass the Clery audit."]
    return []


def _grade_cta(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("items", "per_patient", "pub_days"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the trial budget needs items and zero or more dollars."]
    items, per_patient, pub_days = values
    if per_patient <= 0:
        return ["FAIL: the per-patient budget must be positive."]
    if pub_days < 0:
        return ["FAIL: the publication delay must be zero days or above."]
    if (_value(got, "pub_ok") == "yes") != (30 <= pub_days <= 90):
        return ["FAIL: the publication check must follow the delay bound."]
    if _value(got, "owner") not in ("sponsor", "site"):
        return ["FAIL: the data owner must be the sponsor or the site."]
    if (_verdict(got) == "PASS") != (_value(got, "pub_ok") == "yes"):
        return ["FAIL: the trial budget verdict must follow the publication delay bound."]
    return []


def _grade_clm(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("fields", "mismatches", "acv_delta", "seat_delta"))
    if values is None or values[0] != 3 or not 0 <= values[1] <= 3:
        return ["FAIL: the billing parity card needs three fields and zero to three mismatches."]
    fields, mismatches, acv_delta, seat_delta = values
    if _value(got, "renew_ok") not in ("yes", "no"):
        return ["FAIL: the renewal check must be yes or no."]
    if (_verdict(got) == "PASS") != (mismatches == 0):
        return ["FAIL: the billing verdict must follow contracted against billed fields."]
    return []


def _grade_bucket(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("buckets", "public_fail", "kms_fail", "lock_fail", "archive"))
    if values is None or values[0] < 1 or min(values) < 0:
        return ["FAIL: the bucket audit needs bucket and failure counts zero or above."]
    buckets, public_fail, kms_fail, lock_fail, archive = values
    if max(public_fail, kms_fail, lock_fail, archive) > buckets:
        return ["FAIL: each bucket failure count must stay inside the bucket count."]
    if lock_fail > archive:
        return ["FAIL: lock failures must stay inside the archive bucket count."]
    if (_verdict(got) == "PASS") != (public_fail == 0 and kms_fail == 0 and lock_fail == 0):
        return ["FAIL: the bucket verdict must follow public, KMS and lock failures."]
    return []


def _grade_egress(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("clauses", "grace", "waiver", "notice"))
    if values is None or not 1 <= values[0] <= 3 or min(values[1:]) < 0 or values[2] > 100:
        return ["FAIL: the exit terms need one to three clauses and bounded values."]
    clauses, grace, waiver, notice = values
    oks = [_value(got, label) for label in ("grace_ok", "waiver_ok", "notice_ok")]
    if any(value not in ("yes", "no") for value in oks):
        return ["FAIL: each exit clause check must be yes or no."]
    if (_verdict(got) == "PASS") != (all(value == "yes" for value in oks)):
        return ["FAIL: the exit verdict must follow the grace, waiver and notice checks."]
    return []


def _grade_offer(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("installments", "scheduled", "gap"))
    if values is None or values[0] < 2 or min(values) < 0:
        return ["FAIL: the drawdown needs at least two installments and zero or more dollars."]
    installments, scheduled, gap = values
    first = _value(got, "first_due")
    last = _value(got, "last_due")
    if first is None or last is None or not re.fullmatch(r"\d{4}-\d{2}", first) or not re.fullmatch(r"\d{4}-\d{2}", last) or first > last:
        return ["FAIL: the installment schedule needs ordered due months."]
    if _value(got, "monthly") not in ("yes", "no"):
        return ["FAIL: the monthly cadence flag must be yes or no."]
    if _verdict(got) == "PASS" and (gap != 0 or _value(got, "monthly") != "yes"):
        return ["FAIL: a passing drawdown needs no gap and a monthly cadence."]
    return []


def _grade_sprs(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("controls", "open", "deducted", "score", "floor"))
    if values is None or values[0] < 1 or min(values[:4]) < 0:
        return ["FAIL: the SPRS card needs control counts and a score."]
    controls, open_controls, deducted, score, floor = values
    if open_controls > controls or deducted < open_controls:
        return ["FAIL: open controls must stay inside the control count and deduct at least one point each."]
    if score != 110 - deducted:
        return ["FAIL: the SPRS score must equal 110 minus the deduction total."]
    if (_verdict(got) == "PASS") != (score >= floor):
        return ["FAIL: the SPRS verdict must follow the score floor."]
    return []


def _grade_cmp(got, exp):
    fixes = _diff_fields(got, exp)
    if fixes:
        return fixes
    values = _ints(got, ("hosts", "before", "allowed", "undeclared"))
    if values is None or values[0] < 1 or values[2] < 1 or min(values) < 0:
        return ["FAIL: the beacon diff needs hosts and at least one allowed domain."]
    hosts, before, allowed, undeclared = values
    if before > hosts or undeclared > before:
        return ["FAIL: before-consent and undeclared hosts must stay inside the host count."]
    if (_verdict(got) == "PASS") != (undeclared == 0):
        return ["FAIL: the CMP verdict must follow undeclared before-consent hosts."]
    return []


GRADERS = {
    "leg-cftc-swap-reporting-clock": _grade_cftc,
    "leg-charity-990-sched-b-redact": _grade_schedb,
    "leg-charter-share-headroom-qa": _grade_charter,
    "leg-ci-runner-isolation-audit": _grade_runner,
    "leg-circular-definition-graph": _grade_graph,
    "leg-ciria-state-cyber-report": _grade_ciria,
    "leg-cjis-vendor-compliance-chk": _grade_cjis,
    "leg-cla-dco-roster-audit": _grade_cla,
    "leg-class-settlement-waterfall": _grade_waterfall,
    "leg-cle-cpe-license-credits": _grade_cle,
    "leg-clean-room-dpa-prohibit": _grade_dpa,
    "leg-cleanroom-provenance-audit": _grade_provenance,
    "leg-clery-act-crime-geo-audit": _grade_clery,
    "leg-clinical-trial-budget-terms": _grade_cta,
    "leg-clm-erp-billing-parity": _grade_clm,
    "leg-cloud-bucket-public-lock": _grade_bucket,
    "leg-cloud-egress-termination-fee": _grade_egress,
    "leg-cloud-marketplace-offer": _grade_offer,
    "leg-cmmc-sprs-score-calc": _grade_sprs,
    "leg-cmp-beacon-sync-audit": _grade_cmp,
}


def _expected_rows(case):
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return None, {}, ["FAIL: the case has no expected card."]
    task_id = expected.get("task_id")
    if not isinstance(task_id, str) or task_id not in SOLVERS:
        return None, {}, ["FAIL: the expected card task_id is not supported."]
    try:
        pairs = _answer_pairs(expected.get("lines"))
    except CardError:
        return None, {}, ["FAIL: the expected card lines are invalid."]
    if len(pairs) != len(GRADE_FIELDS[task_id]):
        return None, {}, ["FAIL: the expected card lines are invalid."]
    return pairs, dict(pairs), []


def check_grade(case, output):
    fixes = check_runtime(str(case.get("input", "")), output)
    if fixes:
        return fixes
    card, fixes = _parse_candidate(output)
    if card is None:
        return fixes
    rows, exp, fixes = _expected_rows(case)
    if rows is None:
        return fixes
    if case["expected"].get("task_id") != card.task_id:
        return ["FAIL: task_id does not match the expected card."]
    return GRADERS[card.task_id](card, exp)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.mode or args.phase
    if phase is None:
        parser.error("give runtime or grade, as the positional phase or with --mode")
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
        output = Path(args.output).read_text(encoding="utf-8")
    except (OSError, ValueError):
        print("FIX: The checker could not read the case or the output file.")
        return 1
    try:
        issues = check_runtime(str(case.get("input", "")), output) if phase == "runtime" else check_grade(case, output)
    except Exception:
        print("FIX: The checker could not evaluate the card.")
        return 1
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
