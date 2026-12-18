"""Deterministic tariff maths. No LLM touches these numbers.

mode "cliff":      the WHOLE consumption is billed at the rate of the slab it lands in.
mode "telescopic": each slab's units are billed at that slab's rate (normal progressive).
"""
import json
from pathlib import Path

TARIFF_DIR = Path(__file__).parent / "tariffs"


def load_tariff(utility: str) -> dict:
    safe = "".join(c for c in utility if c.isalnum() or c in "-_").lower()
    path = TARIFF_DIR / f"{safe}.json"
    if not safe or not path.exists():
        raise ValueError(f"Unknown utility '{utility}'")
    return json.loads(path.read_text())


def _slab_index(units: float, slabs: list) -> int:
    for i, s in enumerate(slabs):
        if s["upto"] is None or units <= s["upto"]:
            return i
    return len(slabs) - 1


def energy_charge(units: float, tariff: dict) -> float:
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


def bill(units: float, tariff: dict) -> float:
    subtotal = energy_charge(units, tariff) + tariff.get("fixed_charge", 0)
    return round(subtotal * (1 + tariff.get("duty_percent", 0) / 100), 2)


def slab_info(units: float, tariff: dict) -> dict:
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
