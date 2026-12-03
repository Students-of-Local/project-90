def answer(facts):
    return {
        "patient_name": facts["patient_name"],
        "record_number": facts["record_number"],
        "encounter_date": facts["encounter_date"],
        "physician_name": facts["physician_name"],
        "report_type": facts["report_type"],
        "report_text": facts["report_text"],
        "delivery_channel": facts["delivery_channel"],
        "status": "pending_signature",
    }
