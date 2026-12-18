import re
import uuid
from .advice import build_advice
from .agent import explain
from .errors import ValidationError
from .projection import confidence, project_units
from .tariff import bill_breakdown, detect_cliffs, load_tariff, slab_info

_BILLING_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_BILLING_DATE_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")


def _validate_manual(manual: dict) -> tuple[float, int, int]:
    if not isinstance(manual, dict) or not manual:
        raise ValidationError(
            "MISSING_FIELD",
            "manual {units_so_far, days_elapsed, billing_days} is required (bill upload parsing comes later)",
            "manual",
        )
    for key in ("units_so_far", "days_elapsed", "billing_days"):
        if key not in manual or manual[key] is None:
            raise ValidationError("MISSING_FIELD", f"manual.{key} is required", f"manual.{key}")
    try:
        units_so_far = float(manual["units_so_far"])
        days_elapsed = int(manual["days_elapsed"])
        billing_days = int(manual["billing_days"])
    except (TypeError, ValueError) as exc:
        raise ValidationError("INVALID_TYPE", f"Invalid numeric value in manual: {exc}", "manual") from exc
    return units_so_far, days_elapsed, billing_days


def _validate_appliances(appliances: list) -> list[dict]:
    if not isinstance(appliances, list):
        raise ValidationError("INVALID_TYPE", "appliances must be a list", "appliances")
    for idx, a in enumerate(appliances):
        if not isinstance(a, dict) or not a.get("name"):
            raise ValidationError("MISSING_FIELD", f"appliances[{idx}].name is required", f"appliances[{idx}].name")
        try:
            watts = float(a["watts"])
            hours = float(a["hours_per_day"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationError("INVALID_TYPE", f"appliances[{idx}] requires numeric watts and hours_per_day", f"appliances[{idx}]") from exc
        if watts < 0:
            raise ValidationError("OUT_OF_RANGE", "appliance watts cannot be negative", f"appliances[{idx}].watts")
        if not 0 <= hours <= 24:
            raise ValidationError("OUT_OF_RANGE", "hours_per_day must be between 0 and 24", f"appliances[{idx}].hours_per_day")
    return appliances


def _compute_what_if(what_if: dict, appliances: list[dict], projected: int,
                     days_remaining: int, tariff: dict, sanctioned_load_kw: float,
                     subsidy_opted_in: bool, ppac_override: float | None,
                     billing_month: str | None, billing_date: str | None,
                     baseline_bill: float) -> dict:
    if not isinstance(what_if, dict):
        raise ValidationError("INVALID_TYPE", "what_if must be an object", "what_if")
    overrides = what_if.get("appliance_hours", what_if)
    if not isinstance(overrides, dict):
        raise ValidationError("INVALID_TYPE", "what_if.appliance_hours must be an object mapping appliance name to hours_per_day", "what_if.appliance_hours")

    delta_units = 0.0
    if days_remaining > 0:
        for a in appliances:
            name = a["name"]
            if name in overrides:
                try:
                    new_hours = float(overrides[name])
                except (TypeError, ValueError) as exc:
                    raise ValidationError("INVALID_TYPE", f"what_if hours for '{name}' must be numeric", f"what_if.appliance_hours.{name}") from exc
                if not 0 <= new_hours <= 24:
                    raise ValidationError("OUT_OF_RANGE", f"what_if hours for '{name}' must be between 0 and 24", f"what_if.appliance_hours.{name}")
                delta_units += (new_hours - float(a["hours_per_day"])) * (float(a["watts"]) / 1000.0) * days_remaining

    wi_units = max(0, round(projected + delta_units))
    wi_slab = slab_info(wi_units, tariff)
    wi_breakdown = bill_breakdown(
        wi_units, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )
    wi_cliff = detect_cliffs(
        wi_units, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )
    return {
        "appliance_hours": overrides,
        "projected_units": wi_units,
        "delta_units": wi_units - projected,
        "projected_bill": wi_breakdown["net_bill"],
        "bill_savings": round(baseline_bill - wi_breakdown["net_bill"], 2),
        "current_slab": wi_slab["label"],
        "next_slab_at": wi_cliff["next_cliff_at"],
        "units_to_cliff": wi_cliff["units_to_cliff"],
        "cliff_penalty_min": wi_cliff["cliff_penalty_min"],
        "cliff_penalty_max": wi_cliff["cliff_penalty_max"],
        "cliff_is_estimate": wi_cliff["cliff_is_estimate"],
        "cliff": wi_cliff,
        "breakdown": wi_breakdown,
    }


def analyze(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError("INVALID_TYPE", "Request payload must be a JSON object", "body")

    units_so_far, days_elapsed, billing_days = _validate_manual(payload.get("manual"))
    tariff = load_tariff(payload.get("utility", "sample"))

    try:
        sanctioned_load_kw = float(payload.get("sanctioned_load_kw", 1.0))
    except (TypeError, ValueError) as exc:
        raise ValidationError("INVALID_TYPE", "sanctioned_load_kw must be numeric", "sanctioned_load_kw") from exc
    if sanctioned_load_kw < 0:
        raise ValidationError("OUT_OF_RANGE", "sanctioned_load_kw cannot be negative", "sanctioned_load_kw")

    subsidy_opted_in = bool(payload.get("subsidy_opted_in", False))

    ppac_override = payload.get("ppac_percent")
    if ppac_override is not None:
        try:
            ppac_override = float(ppac_override)
        except (TypeError, ValueError) as exc:
            raise ValidationError("INVALID_TYPE", "ppac_percent must be numeric", "ppac_percent") from exc
        if ppac_override < 0 or ppac_override > 200:
            raise ValidationError("OUT_OF_RANGE", "ppac_percent must be between 0 and 200", "ppac_percent")

    billing_month = payload.get("billing_month")
    if billing_month is not None and not _BILLING_MONTH_RE.match(str(billing_month)):
        raise ValidationError("INVALID_FORMAT", "billing_month must be in YYYY-MM format", "billing_month")

    billing_date = payload.get("billing_date")
    if billing_date is not None and not _BILLING_DATE_RE.match(str(billing_date)):
        raise ValidationError("INVALID_FORMAT", "billing_date must be in YYYY-MM-DD format", "billing_date")

    appliances = _validate_appliances(payload.get("appliances", []))
    days_remaining = billing_days - days_elapsed

    projected = project_units(units_so_far, days_elapsed, billing_days)
    info = slab_info(projected, tariff)
    breakdown = bill_breakdown(
        projected, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )
    cliff = detect_cliffs(
        projected, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )
    advice, note = build_advice(
        projected, tariff, appliances, days_remaining,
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
        "confidence": confidence(days_elapsed),
        "tariff_source": tariff.get("source"),
    }

    if payload.get("what_if") is not None:
        result["what_if"] = _compute_what_if(
            payload["what_if"], appliances, projected, days_remaining, tariff,
            sanctioned_load_kw, subsidy_opted_in, ppac_override, billing_month,
            billing_date, breakdown["net_bill"],
        )

    result["explanation"] = explain(result, payload)
    return result
