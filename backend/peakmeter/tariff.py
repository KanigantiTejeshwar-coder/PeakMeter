"""Deterministic tariff maths. No LLM touches these numbers.

mode "cliff":      the WHOLE consumption is billed at the rate of the slab it lands in.
mode "telescopic": each slab's units are billed at that slab's rate (normal progressive).

All surcharges, PPAC, electricity tax, fixed charges, and subsidy rules are
data-driven from JSON configs under tariffs/.
"""
import copy
from datetime import date
import json
import os
from pathlib import Path
from .errors import ValidationError

TARIFF_DIR = Path(__file__).parent / "tariffs"


def load_tariff(utility: str) -> dict:
    """Load a utility tariff JSON by safe name."""
    if not isinstance(utility, str) or not utility.strip():
        raise ValidationError("MISSING_FIELD", "utility must be a non-empty string", "utility")
    safe = "".join(c for c in utility if c.isalnum() or c in "-_").lower()
    if safe == "sample" and os.getenv("PEAKMETER_ALLOW_SAMPLE") != "1":
        raise ValidationError("UNKNOWN_UTILITY", f"Unknown utility '{utility}'", "utility")
    path = TARIFF_DIR / f"{safe}.json"
    if not safe or not path.exists():
        raise ValidationError("UNKNOWN_UTILITY", f"Unknown utility '{utility}'", "utility")
    return json.loads(path.read_text(encoding="utf-8"))


def load_ppac(tariff: dict) -> dict | None:
    """Load the separate dated PPAC config referenced by a tariff, if any."""
    ppac_name = tariff.get("ppac_config")
    if not ppac_name:
        return None
    safe = "".join(c for c in ppac_name if c.isalnum() or c in "-_").lower()
    path = TARIFF_DIR / f"{safe}.json"
    if not safe or not path.exists():
        raise ValueError(f"Missing PPAC config '{ppac_name}'")
    return json.loads(path.read_text(encoding="utf-8"))


def _slab_index(units: float, slabs: list) -> int:
    for i, s in enumerate(slabs):
        if s["upto"] is None or units <= s["upto"]:
            return i
    return len(slabs) - 1


def energy_charge(units: float, tariff: dict) -> float:
    """Calculate base energy charges according to tariff mode and slabs."""
    slabs = tariff["slabs"]
    if tariff["mode"] == "cliff":
        return units * slabs[_slab_index(units, slabs)]["rate"]
    total, prev = 0.0, 0
    for s in slabs:
        top = s["upto"] if s["upto"] is not None else units
        if units > prev:
            total += (min(units, top) - prev) * s["rate"]
        prev = top
        if units <= top:
            break
    return total


def fixed_charge(sanctioned_load_kw: float, tariff: dict) -> float:
    """Calculate monthly fixed charges from load slabs or flat fixed_charge."""
    if sanctioned_load_kw < 0:
        raise ValidationError("OUT_OF_RANGE", "sanctioned_load_kw cannot be negative", "sanctioned_load_kw")
    load_slabs = tariff.get("fixed_charges_per_kw")
    if not load_slabs:
        return float(tariff.get("fixed_charge", 0.0))
    for tier in load_slabs:
        if tier["upto_kw"] is None or sanctioned_load_kw <= tier["upto_kw"]:
            return round(sanctioned_load_kw * tier["rate"], 2)
    return round(sanctioned_load_kw * load_slabs[-1]["rate"], 2)


def _compute_base(base_name: str, energy: float, fixed: float,
                  ppac: float = 0.0, surcharges: float = 0.0, tax: float = 0.0,
                  fppas_energy: float = 0.0, deficit8_energy: float = 0.0) -> float:
    bases = {
        "energy_charges": energy,
        "fixed_charges": fixed,
        "energy_plus_fixed": energy + fixed,
        "energy_plus_ppac": energy + ppac,
        "energy_plus_fixed_plus_ppac": energy + fixed + ppac,
        "energy_plus_fixed_plus_surcharges": energy + fixed + surcharges,
        "energy_plus_fppas_energy_plus_deficit8_energy": energy + fppas_energy + deficit8_energy,
        "pre_tax_total": energy + fixed + surcharges + ppac,
        "total_bill": energy + fixed + surcharges + ppac + tax,
    }
    if base_name not in bases:
        raise ValueError(f"Unsupported charge base '{base_name}'")
    return bases[base_name]


def ppac_info(tariff: dict, ppac_override: float | None = None,
              billing_month: str | None = None, billing_date: str | None = None) -> dict:
    """Return PPAC rate metadata and staleness warning outside validity window."""
    cfg = load_ppac(tariff)
    if not cfg and ppac_override is None:
        return {
            "percent": 0.0,
            "base": "energy_plus_fixed",
            "effective_month": None,
            "order_date": None,
            "valid_from": None,
            "valid_until": None,
            "source_url": None,
            "stale": False,
            "warning": None,
            "overridden": False,
        }

    today_str = date.today().isoformat()
    if billing_date:
        check_date = billing_date
    elif billing_month:
        check_date = today_str if billing_month == date.today().strftime("%Y-%m") else f"{billing_month}-01"
    else:
        check_date = today_str

    effective_month = cfg.get("effective_month") if cfg else None
    order_date = cfg.get("order_date") if cfg else None
    valid_from = cfg.get("valid_from") if cfg else None
    valid_until = cfg.get("valid_until") if cfg else None
    source_url = cfg.get("source_url") if cfg else None
    base = cfg.get("base", "energy_plus_fixed") if cfg else "energy_plus_fixed"

    if ppac_override is not None:
        return {
            "percent": float(ppac_override),
            "base": base,
            "effective_month": effective_month,
            "order_date": order_date,
            "valid_from": valid_from,
            "valid_until": valid_until,
            "source_url": source_url,
            "stale": False,
            "warning": None,
            "overridden": True,
        }

    if valid_from and valid_until:
        stale = not (valid_from <= check_date <= valid_until)
        warning = (
            f"PPAC order ({order_date}) is valid from {valid_from} to {valid_until}; "
            f"check date {check_date} is outside this window, so PPAC may be outdated."
        ) if stale else None
    else:
        current_month = billing_month or date.today().strftime("%Y-%m")
        stale = bool(effective_month and effective_month < current_month)
        warning = (
            f"PPAC config is from {effective_month} (order {order_date}); "
            f"current billing month is {current_month}, so PPAC may be outdated."
        ) if stale else None

    pct = float(cfg.get("total_percent", cfg.get("percent", 0.0)))
    return {
        "percent": pct,
        "base": base,
        "effective_month": effective_month,
        "order_date": order_date,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "source_url": source_url,
        "stale": stale,
        "warning": warning,
        "overridden": False,
    }


def _apply_subsidy(units: float, energy: float, fixed: float,
                   surcharges_total: float, ppac_amt: float, tax_amt: float,
                   subsidy_cfg: dict, subsidy_opted_in: bool) -> tuple[float, bool]:
    """Return (subsidy_discount, subsidy_applied) from data-driven tier rules."""
    if not subsidy_cfg:
        return 0.0, False
    if subsidy_cfg.get("requires_opt_in", False) and not subsidy_opted_in:
        return 0.0, False

    tiers = subsidy_cfg.get("tiers", [])
    tier = None
    for t in tiers:
        if t["upto"] is None or units <= t["upto"]:
            tier = t
            break
    if not tier or tier.get("type") == "none":
        return 0.0, False

    if tier["type"] == "full_waiver":
        pct = tier.get("percent", 100.0) / 100.0
        discount = energy * pct
        if tier.get("waive_fixed_charges", False):
            discount += fixed * pct
        if tier.get("waive_surcharges", False):
            discount += surcharges_total * pct
        if tier.get("waive_ppac", False):
            discount += ppac_amt * pct
        if tier.get("waive_tax", False):
            discount += tax_amt * pct
        return round(discount, 2), True

    if tier["type"] == "percent_capped":
        base_val = _compute_base(
            tier.get("applies_to", "energy_plus_fixed"),
            energy, fixed, ppac_amt, surcharges_total, tax_amt,
        )
        discount = base_val * (tier.get("percent", 0.0) / 100.0)
        if tier.get("waive_fixed_charges", False):
            discount += fixed
        if tier.get("waive_surcharges", False):
            discount += surcharges_total
        if tier.get("waive_ppac", False):
            discount += ppac_amt
        if tier.get("waive_tax", False):
            discount += tax_amt
        cap = tier.get("cap_rs")
        if cap is not None:
            discount = min(discount, float(cap))
        return round(discount, 2), True

    raise ValueError(f"Unsupported subsidy tier type '{tier.get('type')}'")


def bill_breakdown(units: float, tariff: dict, sanctioned_load_kw: float = 1.0,
                   subsidy_opted_in: bool = False, ppac_override: float | None = None,
                   billing_month: str | None = None, billing_date: str | None = None) -> dict:
    """Compute full deterministic line-item bill breakdown."""
    energy = round(energy_charge(units, tariff), 2)
    fixed = round(fixed_charge(sanctioned_load_kw, tariff), 2)

    ppac_meta = ppac_info(
        tariff, ppac_override=ppac_override,
        billing_month=billing_month, billing_date=billing_date,
    )
    ppac_pct = ppac_meta["percent"]
    fppas_energy = round(energy * ppac_pct / 100.0, 2)
    fppas_fixed = round(fixed * ppac_pct / 100.0, 2) if ppac_meta["base"] == "energy_plus_fixed" else 0.0
    ppac_amt = round(
        _compute_base(ppac_meta["base"], energy, fixed) * ppac_pct / 100.0, 2
    )

    surcharges_cfg = tariff.get("surcharges", {})
    surcharges_detail = {}
    for name, cfg in surcharges_cfg.items():
        base_val = _compute_base(cfg.get("base", "energy_plus_fixed"), energy, fixed, ppac_amt)
        surcharges_detail[name] = round(base_val * cfg["percent"] / 100.0, 2)
    surcharges_total = round(sum(surcharges_detail.values()), 2)

    deficit_pct = float(surcharges_cfg.get("deficit_recovery", {}).get("percent", 0.0))
    deficit8_energy = round(energy * deficit_pct / 100.0, 2)

    tax_cfg = tariff.get("electricity_tax")
    if tax_cfg:
        tax_base = _compute_base(
            tax_cfg.get("base", "energy_charges"),
            energy, fixed, ppac_amt, surcharges_total,
            fppas_energy=fppas_energy, deficit8_energy=deficit8_energy,
        )
        tax_amt = round(tax_base * tax_cfg["percent"] / 100.0, 2)
        tax_status = tax_cfg.get("status", "verified_on_bill")
    else:
        duty_pct = float(tariff.get("duty_percent", 0.0))
        tax_amt = round((energy + fixed) * duty_pct / 100.0, 2)
        tax_status = "documented_in_official_text"

    gross_bill = round(energy + fixed + surcharges_total + ppac_amt + tax_amt, 2)

    subsidy_cfg = tariff.get("subsidy", {})
    discount, subsidy_applied = _apply_subsidy(
        units, energy, fixed, surcharges_total, ppac_amt, tax_amt,
        subsidy_cfg, subsidy_opted_in,
    )

    if subsidy_applied and not subsidy_cfg.get("surcharges_before_subsidy", True):
        post_energy_fixed = max(0.0, energy + fixed - discount)
        surcharges_detail = {
            name: round(post_energy_fixed * cfg["percent"] / 100.0, 2)
            for name, cfg in surcharges_cfg.items()
        }
        surcharges_total = round(sum(surcharges_detail.values()), 2)
        gross_bill = round(energy + fixed + surcharges_total + ppac_amt + tax_amt, 2)

    net_bill = round(max(0.0, gross_bill - discount), 2)
    subsidy_status = subsidy_cfg.get("status", "documented_in_official_text") if subsidy_cfg else "documented_in_official_text"

    return {
        "units": units,
        "sanctioned_load_kw": sanctioned_load_kw,
        "energy_charge": energy,
        "fixed_charge": fixed,
        "surcharges": surcharges_detail,
        "surcharges_total": surcharges_total,
        "ppac": {
            "amount": ppac_amt,
            "fppas_energy": fppas_energy,
            "fppas_fixed": fppas_fixed,
            "percent": ppac_pct,
            "effective_month": ppac_meta["effective_month"],
            "order_date": ppac_meta["order_date"],
            "valid_from": ppac_meta["valid_from"],
            "valid_until": ppac_meta["valid_until"],
            "source_url": ppac_meta["source_url"],
            "stale": ppac_meta["stale"],
            "warning": ppac_meta["warning"],
            "overridden": ppac_meta["overridden"],
        },
        "electricity_tax": tax_amt,
        "electricity_tax_status": tax_status,
        "gross_bill": gross_bill,
        "subsidy_opted_in": subsidy_opted_in,
        "subsidy_applied": subsidy_applied,
        "subsidy_discount": discount,
        "subsidy_status": subsidy_status,
        "net_bill": net_bill,
    }


def bill(units: float, tariff: dict, sanctioned_load_kw: float = 1.0,
         subsidy_opted_in: bool = False, ppac_override: float | None = None,
         billing_month: str | None = None, billing_date: str | None = None) -> float:
    """Return final net payable bill (rounded to 2 decimals)."""
    return bill_breakdown(
        units, tariff,
        sanctioned_load_kw=sanctioned_load_kw,
        subsidy_opted_in=subsidy_opted_in,
        ppac_override=ppac_override,
        billing_month=billing_month,
        billing_date=billing_date,
    )["net_bill"]


def slab_info(units: float, tariff: dict) -> dict:
    """Return energy slab metadata for a given unit count."""
    slabs = tariff["slabs"]
    i = _slab_index(units, slabs)
    lower = slabs[i - 1]["upto"] if i > 0 else 0
    upper = slabs[i]["upto"]
    label = f"{lower + 1}-{upper}" if upper is not None else f"{lower + 1}+"
    return {
        "label": label,
        "lower": lower,
        "upper": upper,
        "rate": slabs[i]["rate"],
        "next_rate": slabs[i + 1]["rate"] if upper is not None else None,
        "units_to_cliff": (upper - units) if upper is not None else None,
    }


def detect_cliffs(units: float, tariff: dict, sanctioned_load_kw: float = 1.0,
                  subsidy_opted_in: bool = False, ppac_override: float | None = None,
                  billing_month: str | None = None, billing_date: str | None = None) -> dict:
    """Automatically detect slab and subsidy cliff boundaries around `units`.

    When an active subsidy tier is unverified and lists `plausible_bases`,
    computes cliff penalties under every plausible interpretation and returns
    `cliff_penalty_min`, `cliff_penalty_max`, and `cliff_is_estimate: True`.
    """
    slab_bounds = {s["upto"] for s in tariff["slabs"] if s["upto"] is not None}
    subsidy_cfg = tariff.get("subsidy", {})
    subsidy_active = bool(subsidy_cfg) and (
        not subsidy_cfg.get("requires_opt_in", False) or subsidy_opted_in
    )
    subsidy_tiers = subsidy_cfg.get("tiers", [])
    subsidy_bounds = (
        {t["upto"] for t in subsidy_tiers if t["upto"] is not None}
        if subsidy_active else set()
    )

    all_bounds = sorted(slab_bounds | subsidy_bounds)
    lower = 0
    next_cliff = None
    for b in all_bounds:
        if units <= b:
            next_cliff = b
            break
        lower = b

    if next_cliff is None:
        return {
            "lower_cliff": lower,
            "next_cliff_at": None,
            "units_to_cliff": None,
            "cliff_type": None,
            "cliff_penalty_min": None,
            "cliff_penalty_max": None,
            "cliff_is_estimate": False,
        }

    in_slab = next_cliff in slab_bounds
    in_sub = next_cliff in subsidy_bounds
    cliff_type = "both" if (in_slab and in_sub) else ("subsidy_cliff" if in_sub else "slab_boundary")

    # Check if any unverified subsidy tier with plausible_bases participates at next_cliff
    unverified_tier = None
    if in_sub:
        for t in subsidy_tiers:
            if t.get("status") == "unverified" and t.get("plausible_bases"):
                unverified_tier = t
                break

    if unverified_tier:
        penalties = []
        for base in unverified_tier["plausible_bases"]:
            alt = copy.deepcopy(tariff)
            for t in alt["subsidy"]["tiers"]:
                if t.get("upto") == unverified_tier.get("upto"):
                    t["applies_to"] = base
            b_at = bill(
                next_cliff, alt, sanctioned_load_kw=sanctioned_load_kw,
                subsidy_opted_in=subsidy_opted_in, ppac_override=ppac_override,
                billing_month=billing_month, billing_date=billing_date,
            )
            b_after = bill(
                next_cliff + 1, alt, sanctioned_load_kw=sanctioned_load_kw,
                subsidy_opted_in=subsidy_opted_in, ppac_override=ppac_override,
                billing_month=billing_month, billing_date=billing_date,
            )
            penalties.append(round(b_after - b_at, 2))
        penalty_min = min(penalties)
        penalty_max = max(penalties)
        is_estimate = True
    else:
        b_at = bill(
            next_cliff, tariff, sanctioned_load_kw=sanctioned_load_kw,
            subsidy_opted_in=subsidy_opted_in, ppac_override=ppac_override,
            billing_month=billing_month, billing_date=billing_date,
        )
        b_after = bill(
            next_cliff + 1, tariff, sanctioned_load_kw=sanctioned_load_kw,
            subsidy_opted_in=subsidy_opted_in, ppac_override=ppac_override,
            billing_month=billing_month, billing_date=billing_date,
        )
        penalty_min = penalty_max = round(b_after - b_at, 2)
        is_estimate = bool(in_sub and subsidy_cfg.get("status") == "unverified")

    return {
        "lower_cliff": lower,
        "next_cliff_at": next_cliff,
        "units_to_cliff": next_cliff - units,
        "cliff_type": cliff_type,
        "cliff_penalty_min": penalty_min,
        "cliff_penalty_max": penalty_max,
        "cliff_is_estimate": is_estimate,
    }
