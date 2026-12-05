def answer(facts):
    r = round(facts["va_right_logmar"] * 100)
    l = round(facts["va_left_logmar"] * 100)
    if abs(r - l) >= 20:
        acuity = "interocular_difference"
    elif max(r, l) <= 10:
        acuity = "normal"
    else:
        acuity = "reduced_both"
    dd, nd = facts["distance_direction"], facts["near_direction"]
    d = 0 if dd == "none" else facts["distance_pd"]
    n = 0 if nd == "none" else facts["near_pd"]
    pattern = "none"
    if max(d, n) <= 4:
        alignment = "aligned"
    else:
        dom = dd if d >= n else nd
        tropia = facts["control"] == "manifest"
        alignment = ("es" if dom == "eso" else "ex") + ("otropia" if tropia else "ophoria")
        dd2 = d if dd == dom else 0
        nn2 = n if nd == dom else 0
        if dom == "exo":
            if nn2 - dd2 >= 10:
                pattern = "convergence_insufficiency_type"
            elif dd2 - nn2 >= 10:
                pattern = "divergence_excess_type"
        else:
            if nn2 - dd2 >= 10:
                pattern = "convergence_excess_type"
            elif dd2 - nn2 >= 10:
                pattern = "divergence_insufficiency_type"
    npc_cm = facts["npc_cm"]
    npc = "normal" if npc_cm <= 10 else ("borderline" if npc_cm <= 15 else "remote")
    s = facts["stereo_arcsec"]
    stereo = "normal" if s <= 60 else ("reduced" if s <= 200 else "poor")
    if facts["onset"] == "recent" and alignment in ("esotropia", "exotropia"):
        plan = "urgent_referral"
    elif (acuity == "normal" and alignment == "aligned" and npc == "normal"
          and stereo == "normal"):
        plan = "routine_recall"
    else:
        plan = "treatment_review"
    return {"patient_ref": facts["patient_ref"], "acuity": acuity, "alignment": alignment,
            "pattern": pattern, "npc": npc, "stereo": stereo, "plan": plan}
