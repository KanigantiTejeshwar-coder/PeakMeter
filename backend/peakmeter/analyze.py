import uuid
from .tariff import load_tariff, bill_breakdown, slab_info, detect_cliffs
from .projection import project_units, confidence
from .advice import build_advice
from .agent import explain


def analyze(payload: dict) -> dict:
    manual = payload.get("manual")
    if not manual:
        raise ValueError("manual {units_so_far, days_elapsed, billing_days} is required "
                         "(bill upload parsing comes later)")
    tariff = load_tariff(payload.get("utility", "sample"))
    sanctioned_load_kw = float(payload.get("sanctioned_load_kw", 1.0))
    subsidy_opted_in = bool(payload.get("subsidy_opted_in", False))
    ppac_override = payload.get("ppac_percent")
    if ppac_override is not None:
        ppac_override = float(ppac_override)
    billing_month = payload.get("billing_month")

    projected = project_units(manual["units_so_far"], manual["days_elapsed"],
                              manual["billing_days"])
    info = slab_info(projected, tariff)
    breakdown = bill_breakdown(
        projected, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
    )
    cliff = detect_cliffs(
        projected, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
    )
    advice, note = build_advice(
        projected, tariff, payload.get("appliances", []),
        manual["billing_days"] - manual["days_elapsed"],
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
    )

    warnings = []
    if breakdown["ppac"]["warning"]:
        warnings.append(breakdown["ppac"]["warning"])
    if subsidy_opted_in and breakdown["subsidy_status"] == "unverified":
        warnings.append(
            "201-400 unit subsidy base is unverified; cliff_penalty_min/max and subsidy are estimates."
        )
    if breakdown["electricity_tax_status"] == "validated_on_real_bill_high_consumption":
        warnings.append(
            "Electricity tax base was validated on a high-consumption real bill; a small-load domestic bill has not been seen."
        )

    result = {
        "id": uuid.uuid4().hex[:12],
        "projected_units": projected,
        "projected_bill": breakdown["net_bill"],
        "current_slab": info["label"],
        "next_slab_at": cliff["next_cliff_at"],
        "units_to_cliff": cliff["units_to_cliff"],
        "cliff_penalty_min": cliff["cliff_penalty_min"],
        "cliff_penalty_max": cliff["cliff_penalty_max"],
        "cliff_is_estimate": cliff["cliff_is_estimate"],
        "subsidy_opted_in": subsidy_opted_in,
        "cliff": cliff,
        "breakdown": breakdown,
        "warnings": warnings,
        "advice": advice,
        "advice_note": note,
        "confidence": confidence(manual["days_elapsed"]),
        "tariff_source": tariff.get("source"),
    }
    result["explanation"] = explain(result, payload)
    return result
