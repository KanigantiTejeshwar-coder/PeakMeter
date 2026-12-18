import copy
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from peakmeter.analyze import analyze
from peakmeter.errors import ValidationError
from peakmeter.tariff import bill, bill_breakdown, detect_cliffs, fixed_charge, load_tariff

brpl = load_tariff("bses_brpl")
bypl = load_tariff("bses_bypl")

# 1. Fixed charges by sanctioned load slab
assert fixed_charge(2, brpl) == 40.0     # <=2 kW: 20/kW
assert fixed_charge(3, brpl) == 150.0    # >2-5 kW: 50/kW
assert fixed_charge(6, brpl) == 600.0    # >5-15 kW: 100/kW

# 2. Invented round-number fixtures following verified real-bill formulas.
# Hand-verified calculation for 300_units_3kw_opted_out_oct2026_ppac (BSES BRPL, 20.44% PPAC):
#   Energy Charge  = 200 * 3.00 + 100 * 4.50 = 600.00 + 450.00 = 1050.00
#   Fixed Charge   = 3.0 kW * 50.00/kW                         =  150.00
#   PPAC @ 20.44%  = (1050.00 + 150.00) * 20.44%               =  245.28  (energy PPAC: 214.62, fixed PPAC: 30.66)
#   8% Deficit     = (1050.00 + 150.00) * 8%                   =   96.00  (8% on energy: 84.00)
#   7% Pension     = (1050.00 + 150.00) * 7%                   =   84.00
#   5% Elec. Tax   = (1050.00 + 214.62 + 84.00) * 5%           =   67.43  (1348.62 * 0.05 = 67.431)
#   Net Bill       = 1050.00 + 150.00 + 245.28 + 96.00 + 84.00 + 67.43 = 1692.71
fixtures = json.loads(
    (pathlib.Path(__file__).parent / "fixtures" / "delhi_round_fixtures.json").read_text(encoding="utf-8")
)
for case in fixtures["cases"]:
    t = load_tariff(case["utility"])
    b = bill_breakdown(
        case["units"], t,
        sanctioned_load_kw=case["sanctioned_load_kw"],
        subsidy_opted_in=case["subsidy_opted_in"],
        billing_date=fixtures["billing_date"],
    )
    exp = case["expected"]
    assert b["ppac"]["percent"] == fixtures["ppac_percent"], b["ppac"]
    assert b["ppac"]["stale"] is False, b["ppac"]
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

# 6. PPAC validity-window staleness: inside window (2026-12-18) -> not stale; outside (2027-01-15) -> stale
r_fresh = analyze({
    "utility": "bses_brpl",
    "sanctioned_load_kw": 3,
    "subsidy_opted_in": True,
    "billing_date": "2026-12-18",
    "manual": {"units_so_far": 220, "days_elapsed": 18, "billing_days": 30},
    "appliances": [{"name": "heater", "watts": 2000, "hours_per_day": 3}],
})
assert r_fresh["breakdown"]["ppac"]["stale"] is False
assert r_fresh["breakdown"]["ppac"]["percent"] == 20.44
assert not any("PPAC order" in w for w in r_fresh["warnings"])

r_stale = analyze({
    "utility": "bses_brpl",
    "sanctioned_load_kw": 3,
    "subsidy_opted_in": True,
    "billing_date": "2027-01-15",
    "manual": {"units_so_far": 220, "days_elapsed": 18, "billing_days": 30},
    "appliances": [{"name": "heater", "watts": 2000, "hours_per_day": 3}],
})
assert r_stale["breakdown"]["ppac"]["stale"] is True
assert r_stale["cliff_is_estimate"] is True
assert r_stale["cliff_penalty_min"] < r_stale["cliff_penalty_max"]
assert any("PPAC order (2026-12-10)" in w for w in r_stale["warnings"])
assert any("estimates" in w for w in r_stale["warnings"])
assert "(estimate)" in r_stale["explanation"]

# 7. BYPL loads cleanly with 19.93% PPAC
b_bypl = bill_breakdown(300, bypl, sanctioned_load_kw=2, subsidy_opted_in=False, billing_date="2026-12-18")
assert b_bypl["ppac"]["percent"] == 19.93
assert b_bypl["net_bill"] > 0

# 8. What-if simulation: cutting heater from 3h to 1h over remaining 12 days drops 410 -> 362 units
r_wi = analyze({
    "utility": "bses_brpl",
    "sanctioned_load_kw": 3,
    "subsidy_opted_in": True,
    "billing_month": "2026-12",
    "manual": {"units_so_far": 246, "days_elapsed": 18, "billing_days": 30},
    "appliances": [
        {"name": "heater", "watts": 2000, "hours_per_day": 3},
        {"name": "geyser", "watts": 1500, "hours_per_day": 1},
    ],
    "what_if": {"appliance_hours": {"heater": 1.0}},
})
assert r_wi["projected_units"] == 410
assert r_wi["what_if"]["projected_units"] == 362
assert r_wi["what_if"]["delta_units"] == -48
assert r_wi["what_if"]["bill_savings"] > 500
assert r_wi["what_if"]["next_slab_at"] == 400
assert r_wi["what_if"]["cliff_is_estimate"] is True

# 9. Consistent structured ValidationError shape (code, message, field)
def _expect_err(payload, expected_code, expected_field):
    try:
        analyze(payload)
        raise AssertionError(f"Expected ValidationError for {expected_code}")
    except ValidationError as exc:
        d = exc.to_dict()
        assert d["error"]["code"] == expected_code, d
        assert d["error"]["field"] == expected_field, d
        assert isinstance(d["error"]["message"], str) and d["error"]["message"], d

_expect_err({}, "MISSING_FIELD", "manual")
_expect_err({"manual": {"days_elapsed": 10, "billing_days": 30}}, "MISSING_FIELD", "manual.units_so_far")
_expect_err({"utility": "nope", "manual": {"units_so_far": 100, "days_elapsed": 10, "billing_days": 30}}, "UNKNOWN_UTILITY", "utility")
_expect_err({"utility": "bses_brpl", "sanctioned_load_kw": -1, "manual": {"units_so_far": 100, "days_elapsed": 10, "billing_days": 30}}, "OUT_OF_RANGE", "sanctioned_load_kw")
_expect_err({"utility": "bses_brpl", "billing_month": "2026-13", "manual": {"units_so_far": 100, "days_elapsed": 10, "billing_days": 30}}, "INVALID_FORMAT", "billing_month")
_expect_err({"utility": "bses_brpl", "manual": {"units_so_far": 100, "days_elapsed": 0, "billing_days": 30}}, "OUT_OF_RANGE", "manual.days_elapsed")
_expect_err({
    "utility": "bses_brpl",
    "manual": {"units_so_far": 100, "days_elapsed": 10, "billing_days": 30},
    "appliances": [{"name": "heater", "watts": 2000, "hours_per_day": 25}],
}, "OUT_OF_RANGE", "appliances[0].hours_per_day")

print("all delhi tests passed")
