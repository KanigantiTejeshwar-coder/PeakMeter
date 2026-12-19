import os, sys, pathlib
os.environ["PEAKMETER_ALLOW_SAMPLE"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from peakmeter.tariff import load_tariff, bill, slab_info
from peakmeter.projection import project_units
from peakmeter.analyze import analyze
import handler, json

t = load_tariff("sample")

# cliff: 300 units -> 300*5, 301 units -> 301*6.5  (the whole bill jumps)
assert bill(300, t) == 1500.0
assert bill(301, t) == 1956.5
assert slab_info(301, t)["lower"] == 300

# telescopic mode sanity (100*3 + 100*5 + 50*6.5)
tt = dict(t, mode="telescopic")
assert bill(250, tt) == 100 * 3 + 150 * 5

# projection
assert project_units(180, 18, 30) == 300

# end-to-end: 212 units in 18 days -> ~353 projected, slab 301-400
payload = {"utility": "sample", "manual": {"units_so_far": 212, "days_elapsed": 18, "billing_days": 30},
           "appliances": [{"name": "heater", "watts": 2000, "hours_per_day": 3},
                          {"name": "geyser", "watts": 1500, "hours_per_day": 1}]}
r = analyze(payload)
assert r["projected_units"] == 353 and r["current_slab"] == "301-400"
assert r["advice"], r
# applying the advice must actually land us at or below 300 units
cut_units = sum(a["cut_minutes_per_day"] / 60 * w["watts"] / 1000 * 12
                for a, w in zip(r["advice"], payload["appliances"]))
assert r["projected_units"] - cut_units <= 300, cut_units

# handler returns 400 on bad input
out = handler.lambda_handler({"httpMethod": "POST", "body": json.dumps({"utility": "nope", "manual": {}})}, None)
assert out["statusCode"] == 400
print("all good")
print(json.dumps(r, indent=2))
