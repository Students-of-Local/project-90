from __future__ import annotations


def answer(facts):
    batch = facts["batch"]
    loss = facts["loss"]
    target = float(batch["target_output_kg"])
    loss_frac = float(loss["process_loss_percent"]) / 100.0
    if loss["basis"] == "charged":
        charged = target / (1.0 - loss_frac)
    else:
        charged = target * (1.0 + loss_frac)
    ingredients = []
    for ing in facts["ingredients"]:
        share = float(ing["percent_of_batch"]) / 100.0
        ingredients.append({"name": ing["name"], "required_kg": round(charged * share, 4)})
    return {
        "product": batch["name"],
        "charged_kg": round(charged, 4),
        "ingredients": ingredients,
    }
