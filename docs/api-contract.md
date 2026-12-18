# PeakMeter API Contract (Part A — Backend)

Base URL: AWS HTTP API Gateway (`ApiUrl` output from `backend/template.yaml`).
Lambda handler: `peakmeter.handler.lambda_handler` (file: `backend/peakmeter/handler.py`, `CodeUri: .` inside `backend/`).
Note: `backend/.samignore` excludes `peakmeter/tariffs/sample.json`, `peakmeter/fixtures/`, and `peakmeter/test_*.py` from the deployed SAM package.

---

## Endpoints

### 1. `POST /analyze`
Projects end-of-cycle electricity consumption, computes deterministic line-item charges, detects slab/subsidy cliffs, and returns daily appliance cut advice.

#### Request Body (`application/json`)
```json
{
  "utility": "bses_brpl",
  "sanctioned_load_kw": 3,
  "subsidy_opted_in": true,
  "billing_month": "2026-12",
  "ppac_percent": null,
  "manual": {
    "units_so_far": 234,
    "days_elapsed": 18,
    "billing_days": 30
  },
  "appliances": [
    {"name": "heater", "watts": 2000, "hours_per_day": 3},
    {"name": "geyser", "watts": 1500, "hours_per_day": 1}
  ]
}
```

| Field | Type | Required | Default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `utility` | `string` | No | `"sample"` | Use `"bses_brpl"` or `"bses_bypl"` for Delhi. |
| `manual.units_so_far` | `number` | Yes | — | Units consumed so far in the current cycle (`>= 0`). |
| `manual.days_elapsed` | `integer` | Yes | — | Days elapsed (`> 0` and `<= billing_days`). |
| `manual.billing_days` | `integer` | Yes | — | Total days in billing cycle (e.g., `30`). |
| `sanctioned_load_kw` | `number` | No | `1.0` | Sanctioned load in kW (`>= 0`). |
| `subsidy_opted_in` | `boolean` | No | `false` | Must be `true` to apply Delhi Govt subsidy and subsidy cliffs. |
| `billing_month` | `string` | No | Current `YYYY-MM` | Used to check dated PPAC config staleness. |
| `ppac_percent` | `number` | No | `null` | Optional override for PPAC %; otherwise uses dated config. |
| `appliances` | `array` | No | `[]` | List of `{name, watts, hours_per_day}` for cut suggestions. |

#### Response (`200 OK`)
See concrete examples in `docs/examples/`:
- [`below_cliff.json`](examples/below_cliff.json) — 180 projected units (`subsidy_opted_in: true`, ₹0 bill)
- [`just_under_cliff.json`](examples/just_under_cliff.json) — 390 projected units (`subsidy_opted_in: true`, 10 units below 400-unit cliff)
- [`just_over_cliff.json`](examples/just_over_cliff.json) — 410 projected units (`subsidy_opted_in: true`, crossed 400-unit cliff)
- [`subsidy_not_opted_in.json`](examples/subsidy_not_opted_in.json) — 350 projected units (`subsidy_opted_in: false`, no subsidy/cliff)

Key response fields:
- `id`: 12-char hex result ID (saved to DynamoDB if `RESULTS_TABLE` is set).
- `projected_units`, `projected_bill`, `current_slab`, `next_slab_at`, `units_to_cliff`.
- `cliff_penalty_min`, `cliff_penalty_max`, `cliff_is_estimate`: Range across plausible unverified subsidy bases (`cliff_is_estimate: true` when unverified).
- `cliff`: Full cliff detection object.
- `breakdown`: Itemized `energy_charge`, `fixed_charge`, `surcharges`, `ppac` (with `stale` & `warning`), `electricity_tax`, `gross_bill`, `subsidy_discount`, `net_bill`.
- `warnings`: List of human-readable warnings (PPAC staleness, unverified subsidy base, high-consumption tax validation).
- `advice`, `advice_note`, `confidence`, `tariff_source`, `explanation`.

#### Error Responses
- `400 Bad Request`: `{"error": "<message>"}` on missing `manual`, invalid `utility`, or invalid numeric inputs.
- `405 Method Not Allowed`: `{"error": "method not allowed"}` for methods other than `POST`, `GET`, `OPTIONS`.

---

### 2. `GET /result/{id}`
Fetches a previously saved analysis result from DynamoDB (`RESULTS_TABLE`).
- `200 OK`: Saved JSON payload from `POST /analyze`.
- `404 Not Found`: `{"error": "not found"}` if `id` does not exist.
