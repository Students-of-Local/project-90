import argparse
import hashlib
import json
import sys
from typing import Any, Dict, List


def derive_bytes(seed: str, n: int, length: int = 32) -> bytes:
    """Derive deterministic bytes from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}".encode())
    return h.digest()[:length]


def derive_int(seed: str, n: int, lo: int, hi: int) -> int:
    """Derive deterministic integer in [lo, hi]."""
    b = derive_bytes(seed, n, 8)
    val = int.from_bytes(b, 'big')
    return lo + (val % (hi - lo + 1))


def derive_choice(seed: str, n: int, choices: List[Any]) -> Any:
    """Derive deterministic choice from list."""
    b = derive_bytes(seed, n, 4)
    val = int.from_bytes(b, 'big')
    return choices[val % len(choices)]


def derive_bool(seed: str, n: int) -> bool:
    """Derive deterministic boolean."""
    b = derive_bytes(seed, n, 1)
    return bool(b[0] & 1)


def format_percent(val: float) -> str:
    """Format a percent value as a string with % sign."""
    # Sometimes use 'percent' word, sometimes % symbol
    if val == int(val):
        s = str(int(val))
    else:
        s = f"{val:.1f}".rstrip('0').rstrip('.')
    return f"{s}%" if derive_bool("fmt", hash(s)) else f"{s} percent"


def generate_course_code(seed: str, n: int) -> str:
    """Generate a realistic course code."""
    prefixes = ["COMM", "COM", "SPCH", "MEDIA", "JRNL", "PUBR", "BRDC", "COMMST", "SPCOM", "MCOM"]
    prefix = derive_choice(seed, n * 100, prefixes)
    num = derive_int(seed, n * 100 + 1, 100, 499)
    suffixes = ["", "A", "B", "H", "L", "W", "X", "Y", "Z"]
    suffix = derive_choice(seed, n * 100 + 2, suffixes)
    return f"{prefix}-{num}{suffix}"


def generate_student_id(seed: str, n: int, idx: int) -> str:
    """Generate a realistic student ID."""
    patterns = [
        lambda: f"S{derive_int(seed, n*1000+idx, 100000, 999999)}",
        lambda: f"STU-{derive_int(seed, n*1000+idx, 10000, 99999)}",
        lambda: f"{derive_int(seed, n*1000+idx, 1000000, 9999999)}",
        lambda: f"ID{derive_int(seed, n*1000+idx, 10000, 99999):05d}",
        lambda: f"{derive_choice(seed, n*1000+idx, ['A','B','C','D','E','F','G','H'])}{derive_int(seed, n*1000+idx, 100000, 999999)}",
    ]
    return derive_choice(seed, n*1000+idx+10, patterns)()


def generate_document_style1(course_code: str, records: List[Dict]) -> str:
    """LMS Gradebook Export (CSV-style)."""
    lines = [
        f"Course: {course_code}",
        f"Term: Fall 2024",
        f"Instructor: Dr. {derive_choice('inst', hash(course_code), ['Anderson', 'Bennett', 'Carter', 'Diaz', 'Evans', 'Foster', 'Grant', 'Hayes'])}",
        "",
        "Student ID,Student Name,Sessions Held,Sessions Attended,Final Score",
    ]
    for r in records:
        name = derive_choice('name', hash(r['student_id']), [
            "Alex Morgan", "Jordan Lee", "Taylor Kim", "Casey Wong",
            "Riley Patel", "Avery Singh", "Quinn Nguyen", "Morgan Chen"
        ])
        lines.append(f"{r['student_id']},{name},{r['sessions_held']},{r['sessions_attended']},{format_percent(r['score_percent'])}")
    return "\n".join(lines)


def generate_document_style2(course_code: str, records: List[Dict]) -> str:
    """Attendance Roster with Grade Summary."""
    lines = [
        f"ATTENDANCE ROSTER & GRADE REPORT",
        f"Course Code: {course_code}",
        f"Section: {derive_int('sec', hash(course_code), 1, 12):02d}",
        f"Total Sessions: {records[0]['sessions_held']}",
        "",
        "-------------------------------------------------------------------",
        "| Student ID    | Attended | Missed | Attendance % | Final Grade |",
        "-------------------------------------------------------------------",
    ]
    for r in records:
        missed = r['sessions_held'] - r['sessions_attended']
        att_pct = (r['sessions_attended'] / r['sessions_held']) * 100
        lines.append(f"| {r['student_id']:<13} | {r['sessions_attended']:>8} | {missed:>6} | {att_pct:>11.1f}% | {format_percent(r['score_percent']):>11} |")
    lines.append("-------------------------------------------------------------------")
    return "\n".join(lines)


def generate_document_style3(course_code: str, records: List[Dict]) -> str:
    """Individual Student Record Cards (text format)."""
    lines = [
        f"=== STUDENT RECORDS FOR {course_code} ===",
        f"Semester: Spring 2025",
        f"Classes Held: {records[0]['sessions_held']}",
        "",
    ]
    for i, r in enumerate(records):
        lines.append(f"--- Student {i+1} ---")
        lines.append(f"ID: {r['student_id']}")
        lines.append(f"Sessions Attended: {r['sessions_attended']} out of {r['sessions_held']}")
        lines.append(f"Final Weighted Score: {format_percent(r['score_percent'])}")
        lines.append("")
    return "\n".join(lines)


def generate_document_style4(course_code: str, records: List[Dict]) -> str:
    """Database dump / JSON-like export."""
    lines = [
        f"# Course Record Export",
        f"# Generated: 2024-12-15",
        f"course_code: {course_code}",
        f"total_sessions: {records[0]['sessions_held']}",
        f"students:",
    ]
    for r in records:
        lines.append(f"  - student_id: {r['student_id']}")
        lines.append(f"    sessions_held: {r['sessions_held']}")
        lines.append(f"    sessions_attended: {r['sessions_attended']}")
        lines.append(f"    score_percent: {r['score_percent']}")
    return "\n".join(lines)


def generate_document_style5(course_code: str, records: List[Dict]) -> str:
    """Gradebook spreadsheet printout (tab-separated)."""
    header = "Student_ID\tSessions_Held\tSessions_Attended\tFinal_Score_%"
    lines = [
        f"Course: {course_code}",
        f"Instructor: Prof. {derive_choice('inst2', hash(course_code), ['Williams', 'Johnson', 'Brown', 'Davis', 'Miller', 'Wilson', 'Moore', 'Taylor'])}",
        f"Total Class Sessions: {records[0]['sessions_held']}",
        header,
    ]
    for r in records:
        lines.append(f"{r['student_id']}\t{r['sessions_held']}\t{r['sessions_attended']}\t{format_percent(r['score_percent'])}")
    return "\n".join(lines)


def generate_document_style6(course_code: str, records: List[Dict]) -> str:
    """Narrative summary report."""
    lines = [
        f"COURSE PERFORMANCE SUMMARY",
        f"Course: {course_code}",
        f"Reporting Period: Full Semester",
        f"Total Sessions Conducted: {records[0]['sessions_held']}",
        "",
        "Student Performance Details:",
    ]
    for r in records:
        missed = r['sessions_held'] - r['sessions_attended']
        lines.append(
            f"  Student {r['student_id']} attended {r['sessions_attended']} of {r['sessions_held']} sessions "
            f"({missed} absence{'s' if missed != 1 else ''}). "
            f"Final grade: {format_percent(r['score_percent'])}."
        )
    return "\n".join(lines)


def generate_document_style7(course_code: str, records: List[Dict]) -> str:
    """Manual ledger style (fixed width columns)."""
    lines = [
        f"  {course_code} - GRADE & ATTENDANCE LEDGER",
        f"  {'STU ID':<12} {'HELD':>4} {'ATTND':>5} {'MISS':>4} {'SCORE':>8}",
        f"  {'-'*12} {'-'*4} {'-'*5} {'-'*4} {'-'*8}",
    ]
    for r in records:
        missed = r['sessions_held'] - r['sessions_attended']
        lines.append(f"  {r['student_id']:<12} {r['sessions_held']:>4} {r['sessions_attended']:>5} {missed:>4} {format_percent(r['score_percent']):>8}")
    lines.append(f"  {'-'*12} {'-'*4} {'-'*5} {'-'*4} {'-'*8}")
    return "\n".join(lines)


def generate_document_style8(course_code: str, records: List[Dict]) -> str:
    """Student transcript excerpt."""
    lines = [
        f"UNIVERSITY TRANSCRIPT EXCERPT",
        f"Course: {course_code}",
        f"Credits: 3",
        f"Term Sessions: {records[0]['sessions_held']}",
        "",
        "ENROLLMENT & PERFORMANCE:",
    ]
    for r in records:
        lines.append(f"  {r['student_id']}: Attendance {r['sessions_attended']}/{r['sessions_held']} | Grade {format_percent(r['score_percent'])}")
    return "\n".join(lines)


def generate_document_style9(course_code: str, records: List[Dict]) -> str:
    """LMS Analytics Dashboard text export."""
    lines = [
        f"ANALYTICS REPORT: {course_code}",
        f"Metric: Attendance & Final Scores",
        f"Sessions in Period: {records[0]['sessions_held']}",
        "",
        "Student-level Data:",
    ]
    for r in records:
        att_rate = r['sessions_attended'] / r['sessions_held'] * 100
        lines.append(
            f"  uid={r['student_id']} held={r['sessions_held']} attended={r['sessions_attended']} "
            f"rate={att_rate:.1f}% score={format_percent(r['score_percent'])}"
        )
    return "\n".join(lines)


def generate_document_style10(course_code: str, records: List[Dict]) -> str:
    """Faculty grade submission form (text version)."""
    lines = [
        f"FINAL GRADE SUBMISSION FORM",
        f"Course Code: {course_code}",
        f"Total Sessions Held: {records[0]['sessions_held']}",
        f"Submitted by: {derive_choice('fac', hash(course_code), ['Dr. A. Robinson', 'Prof. B. Clark', 'Dr. C. Rodriguez', 'Prof. D. Lewis', 'Dr. E. Walker', 'Prof. F. Hall'])}",
        "",
        "Student Records:",
    ]
    for r in records:
        lines.append(
            f"  ID: {r['student_id']} | Attended: {r['sessions_attended']}/{r['sessions_held']} | "
            f"Final Score: {format_percent(r['score_percent'])}"
        )
    lines.append("")
    lines.append("End of Submission")
    return "\n".join(lines)


def generate_records(seed: str, n: int, base_idx: int) -> List[Dict]:
    """Generate student records for a course."""
    num_students = derive_int(seed, base_idx, 3, 8)
    sessions_held = derive_int(seed, base_idx + 1, 12, 30)
    
    records = []
    for i in range(num_students):
        student_id = generate_student_id(seed, n, base_idx * 100 + i)
        # Vary attendance patterns
        pattern = derive_int(seed, base_idx * 100 + i + 10, 0, 4)
        if pattern == 0:
            # Perfect attendance
            sessions_attended = sessions_held
        elif pattern == 1:
            # Near perfect (miss 1-2)
            sessions_attended = sessions_held - derive_int(seed, base_idx * 100 + i + 20, 1, 2)
        elif pattern == 2:
            # Good attendance (miss 10-25%)
            max_miss = max(1, sessions_held // 4)
            sessions_attended = sessions_held - derive_int(seed, base_idx * 100 + i + 30, 1, max_miss)
        elif pattern == 3:
            # Poor attendance (miss 25-50%)
            max_miss = max(1, sessions_held // 2)
            min_miss = max(1, sessions_held // 4)
            sessions_attended = sessions_held - derive_int(seed, base_idx * 100 + i + 40, min_miss, max_miss)
        else:
            # Random
            sessions_attended = derive_int(seed, base_idx * 100 + i + 50, 0, sessions_held)
        
        # Score: correlate somewhat with attendance but not perfectly
        base_score = 50 + (sessions_attended / sessions_held) * 40
        noise = derive_int(seed, base_idx * 100 + i + 60, -15, 15)
        score = max(0, min(100, base_score + noise))
        # Round to 1 decimal sometimes, integer sometimes
        if derive_bool(seed, base_idx * 100 + i + 70):
            score = round(score, 1)
        else:
            score = round(score)
        
        records.append({
            "student_id": student_id,
            "sessions_held": sessions_held,
            "sessions_attended": sessions_attended,
            "score_percent": score
        })
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    # Only one task: sample_no 668
    sample_no = 668
    
    styles = [
        generate_document_style1,
        generate_document_style2,
        generate_document_style3,
        generate_document_style4,
        generate_document_style5,
        generate_document_style6,
        generate_document_style7,
        generate_document_style8,
        generate_document_style9,
        generate_document_style10,
    ]
    
    for i in range(per_task):
        # Generate unique course code and records
        course_code = generate_course_code(seed, i)
        records = generate_records(seed, i, i * 1000)
        
        # Choose document style (cycle through with some variation)
        style_idx = (i * 7 + derive_int(seed, i + 1000, 0, 3)) % len(styles)
        style_fn = styles[style_idx]
        
        input_text = style_fn(course_code, records)
        
        facts = {
            "course_code": course_code,
            "records": records
        }
        
        # Generate unique ID
        id_suffix = f"t{sample_no}-{i:02d}"
        row_id = f"v-{id_suffix}"
        
        row = {
            "id": row_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
