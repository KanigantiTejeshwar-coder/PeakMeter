import copy
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from peakmeter.analyze import analyze
from peakmeter.tariff import bill, bill_breakdown, detect_cliffs, fixed_charge, load_tariff

brpl = load_tariff("bses_brpl")
bypl = load_tariff("bses_bypl")

# 1. Fixed charges by sanctioned load slab
assert fixed_charge(2, brpl) == 40.0     # <=2 kW: 20/kW
assert fixed_charge(3, brpl) == 150.0    # >2-5 kW: 50/kW
assert fixed_charge(6, brpl) == 600.0    # >5-15 kW: 100/kW

# 2. Invented round-number fixtures following verified real-bill formulas
fixtures = json.loads(
    (pathlib.Path(__file__).parent / "fixtures" / "delhi_round_fixtures.json").read_text(encoding="utf-8")
)
for case in fixtures["cases"]:
    t = load_tariff(case["utility"])
    b = bill_breakdown(
        case["units"], t,
        sanctioned_load_kw=case["sanctioned_load_kw"],
        subsidy_opted_in=case["subsidy_opted_in"],
        ppac_override=fixtures["ppac_percent"],
        billing_month=fixtures["billing_month"],
    )
    exp = case["expected"]
    assert b["energy_charge"] == exp["energy_charge"], (case["name"], b)
    assert b["fixed_charge"] == exp["fixed_charge"], (case["name"], b)
    assert b["ppac"]["amount"] == exp["ppac_amount"], (case["name"], b)
    assert b["surcharges"]["deficit_recovery"] == exp["deficit_recovery"], (case["name"], b)
    assert b["surcharges"]["pension_trust"] == exp["pension_trust"], (case["name"], b)
    assert b["electricity_tax"] == exp["electricity_tax"], (case["name"], b)
    assert b["subsidy_discount"] == exp["subsidy_discount"], (case["name"], b)
    assert b["net_bill"] == exp["net_bill"], (case["name"], b)

# 3. Subsidy opted in: 200 vs 201 and 400 vs 401 cliff edges
b_in_200 = bill_breakdown(200, brpl, sanctioned_load_kw=2, subsidy_opted_in=True, billing_month="2026-10")
assert b_in_200["subsidy_applied"] is True
assert b_in_200["net_bill"] == 0.0

b_in_201 = bill_breakdown(201, brpl, sanctioned_load_kw=2, subsidy_opted_in=True, billing_month="2026-10")
assert b_in_201["subsidy_applied"] is True
assert b_in_201["subsidy_discount"] > 0

b_in_400 = bill_breakdown(400, brpl, sanctioned_load_kw=2, subsidy_opted_in=True, billing_month="2026-10")
b_in_401 = bill_breakdown(401, brpl, sanctioned_load_kw=2, subsidy_opted_in=True, billing_month="2026-10")
assert b_in_400["subsidy_applied"] is True
assert b_in_401["subsidy_applied"] is False
assert b_in_401["net_bill"] > b_in_400["net_bill"] + 500

# 4. Slab cliff edges at 800->801 and 1200->1201
c_790 = detect_cliffs(790, brpl, sanctioned_load_kw=3, subsidy_opted_in=False, billing_month="2026-10")
assert c_790["next_cliff_at"] == 800
assert c_790["cliff_is_estimate"] is False
c_1190 = detect_cliffs(1190, brpl, sanctioned_load_kw=3, subsidy_opted_in=False, billing_month="2026-10")
assert c_1190["next_cliff_at"] == 1200

# 5. Unverified 201-400 subsidy returns cliff_penalty_min <= cliff_penalty_max and cliff_is_estimate: True
c_350 = detect_cliffs(350, brpl, sanctioned_load_kw=3, subsidy_opted_in=True, billing_month="2026-10")
assert c_350["next_cliff_at"] == 400
assert c_350["units_to_cliff"] == 50
assert c_350["cliff_is_estimate"] is True
assert c_350["cliff_penalty_min"] < c_350["cliff_penalty_max"]

# 6. PPAC staleness warning when billing_month > effective_month (2026-10)
r_stale = analyze({
    "utility": "bses_brpl",
    "sanctioned_load_kw": 3,
    "subsidy_opted_in": True,
    "billing_month": "2026-12",
    "manual": {"units_so_far": 220, "days_elapsed": 18, "billing_days": 30},
    "appliances": [{"name": "heater", "watts": 2000, "hours_per_day": 3}],
})
assert r_stale["breakdown"]["ppac"]["stale"] is True
assert r_stale["cliff_is_estimate"] is True
assert r_stale["cliff_penalty_min"] < r_stale["cliff_penalty_max"]
assert any("PPAC config is from 2026-10" in w for w in r_stale["warnings"])
assert any("estimates" in w for w in r_stale["warnings"])
assert "(estimate)" in r_stale["explanation"]

# 7. BYPL loads cleanly too
assert bill(300, bypl, sanctioned_load_kw=2, subsidy_opted_in=False, billing_month="2026-10") > 0

print("all delhi tests passed")
