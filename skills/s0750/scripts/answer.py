def answer(facts):
    corrections = []
    for c in facts["corrections"]:
        corrections.append({
            "line": c["line"],
            "found": c["found"],
            "correct": c["correct"],
        })
    return {
        "transcript_id": facts["transcript_id"],
        "correction_count": len(corrections),
        "corrections": corrections,
    }
