import uuid
from .tariff import load_tariff, bill, slab_info
from .projection import project_units, confidence
from .advice import build_advice
from .agent import explain


def analyze(payload: dict) -> dict:
    manual = payload.get("manual")
    if not manual:
        raise ValueError("manual {units_so_far, days_elapsed, billing_days} is required "
                         "(bill upload parsing comes later)")
    tariff = load_tariff(payload.get("utility", "sample"))
    projected = project_units(manual["units_so_far"], manual["days_elapsed"],
                              manual["billing_days"])
    info = slab_info(projected, tariff)
    advice, note = build_advice(projected, tariff, payload.get("appliances", []),
                                manual["billing_days"] - manual["days_elapsed"])
    result = {
        "id": uuid.uuid4().hex[:12],
        "projected_units": projected,
        "projected_bill": bill(projected, tariff),
        "current_slab": info["label"],
        "next_slab_at": info["upper"],
        "units_to_cliff": info["units_to_cliff"],
        "advice": advice,
        "advice_note": note,
        "confidence": confidence(manual["days_elapsed"]),
        "tariff_source": tariff.get("source"),
    }
    result["explanation"] = explain(result, payload)
    return result
