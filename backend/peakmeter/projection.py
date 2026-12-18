from .errors import ValidationError


def project_units(units_so_far: float, days_elapsed: int, billing_days: int) -> int:
    if days_elapsed <= 0 or billing_days < days_elapsed:
        raise ValidationError(
            "OUT_OF_RANGE",
            "days_elapsed must be > 0 and <= billing_days",
            "manual.days_elapsed",
        )
    if units_so_far < 0:
        raise ValidationError(
            "OUT_OF_RANGE",
            "units_so_far cannot be negative",
            "manual.units_so_far",
        )
    return round(units_so_far / days_elapsed * billing_days)


def confidence(days_elapsed: int) -> str:
    if days_elapsed < 7:
        return "low"
    return "medium" if days_elapsed < 15 else "high"
