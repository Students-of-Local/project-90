def answer(facts):
    words = facts["words"]
    corrections = []
    count = 0
    for w in words:
        status = "misspelled" if w["as_written"] != w["correct_spelling"] else "correct"
        if status == "misspelled":
            count += 1
        corrections.append({
            "as_written": w["as_written"],
            "correct_spelling": w["correct_spelling"],
            "status": status,
        })
    return {"corrections": corrections, "misspelled_count": count}
