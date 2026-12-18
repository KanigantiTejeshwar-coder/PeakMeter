import math
from .tariff import bill, detect_cliffs


def build_advice(projected_units, tariff, appliances, days_remaining,
                 sanctioned_load_kw=1.0, subsidy_opted_in=False,
                 ppac_override=None, billing_month=None, billing_date=None):
    """Cut every appliance by the same % so the projection lands on the
    top of the previous cliff/slab. Returns (advice_list, note)."""
    cliff = detect_cliffs(
        projected_units, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )
    lower = cliff["lower_cliff"]
    if lower == 0:
        return [], "Already in the lowest slab."
    if days_remaining <= 0:
        return [], "Billing period is over, nothing left to cut."
    if not appliances:
        return [], "Add your appliances to get cut suggestions."

    need = projected_units - lower
    kwh_day = [a["watts"] / 1000 * a["hours_per_day"] for a in appliances]
    capacity = sum(kwh_day) * days_remaining
    if capacity <= 0 or need > capacity:
        return [], (f"Even switching your listed appliances off for the rest of the "
                    f"month would not bring you down to {lower} units.")

    fraction = need / capacity
    bill_now = bill(
        projected_units, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )
    bill_target = bill(
        lower, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )
    total_saving = round(max(0.0, bill_now - bill_target), 2)
    advice = []
    for a, k in zip(appliances, kwh_day):
        if k <= 0:
            continue
        advice.append({
            "appliance": a["name"],
            "cut_minutes_per_day": math.ceil(a["hours_per_day"] * 60 * fraction),
            "saves": round(total_saving * k / sum(kwh_day), 2),
        })
    return advice, f"Cutting this much lands you at {lower} units, one slab lower."
