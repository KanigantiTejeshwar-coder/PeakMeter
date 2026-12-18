import copy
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

# 2. Subsidy opted out: full bill, no subsidy, no cliff penalty marked as subsidy estimate
b_out_200 = bill_breakdown(200, brpl, sanctioned_load_kw=2, subsidy_opted_in=False, billing_month="2026-10")
assert b_out_200["subsidy_applied"] is False
assert b_out_200["subsidy_discount"] == 0.0
assert b_out_200["net_bill"] == b_out_200["gross_bill"]
assert b_out_200["ppac"]["stale"] is False

# 3. Subsidy opted in: 200 vs 201 and 400 vs 401 cliffs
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
assert b_in_401["net_bill"] > b_in_400["net_bill"] + 500  # 400-unit cliff jump

# 4. Automatic cliff detection & estimate label when subsidy.verified == False
c_350 = detect_cliffs(350, brpl, sanctioned_load_kw=2, subsidy_opted_in=True, billing_month="2026-10")
assert c_350["next_cliff_at"] == 400
assert c_350["units_to_cliff"] == 50
assert c_350["is_estimate"] is True
assert c_350["cliff_penalty_estimate"] > 500

# 5. PPAC staleness warning when billing_month > effective_month (2026-10)
r_stale = analyze({
    "utility": "bses_brpl",
    "sanctioned_load_kw": 2,
    "subsidy_opted_in": True,
    "billing_month": "2026-12",
    "manual": {"units_so_far": 220, "days_elapsed": 18, "billing_days": 30},
    "appliances": [{"name": "heater", "watts": 2000, "hours_per_day": 3}],
})
assert r_stale["breakdown"]["ppac"]["stale"] is True
assert any("PPAC config is from 2026-10" in w for w in r_stale["warnings"])
assert any("estimates" in w for w in r_stale["warnings"])
assert "(estimate)" in r_stale["explanation"]

# 6. Config-driven flexibility: changing JSON config only alters tax/subsidy math
brpl_alt = copy.deepcopy(brpl)
brpl_alt["electricity_tax"]["base"] = "energy_plus_ppac"
b_default = bill_breakdown(300, brpl, sanctioned_load_kw=2, subsidy_opted_in=False, billing_month="2026-10")
b_alt = bill_breakdown(300, brpl_alt, sanctioned_load_kw=2, subsidy_opted_in=False, billing_month="2026-10")
assert b_alt["electricity_tax"] > b_default["electricity_tax"]

# 7. BYPL loads cleanly too
assert bill(300, bypl, sanctioned_load_kw=2, subsidy_opted_in=False, billing_month="2026-10") > 0

print("all delhi tests passed")
