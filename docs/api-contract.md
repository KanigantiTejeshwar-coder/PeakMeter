# PeakMeter API Contract (Part A — Backend)

> **Contract changed on 2026-12-18:** Added optional `what_if` simulation, `billing_date` for PPAC validity-window checks, and the structured `error` response shape (`code`, `message`, `field`). No existing fields were changed.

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
  "billing_date": "2026-12-18",
  "ppac_percent": null,
  "manual": {
    "units_so_far": 246,
    "days_elapsed": 18,
    "billing_days": 30
  },
  "appliances": [
    {"name": "heater", "watts": 2000, "hours_per_day": 3},
    {"name": "geyser", "watts": 1500, "hours_per_day": 1}
  ],
  "what_if": {
    "appliance_hours": {
      "heater": 1.0
    }
  }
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
| `billing_date` | `string` | No | Today `YYYY-MM-DD` | Checked against PPAC order `valid_from`..`valid_until` (`2026-12-10`..`2027-01-10`). |
| `billing_month` | `string` | No | Current `YYYY-MM` | Fallback date check if `billing_date` is omitted. |
| `ppac_percent` | `number` | No | `null` | Optional override for PPAC % (`0..200`); otherwise uses dated config. |
| `appliances` | `array` | No | `[]` | List of `{name, watts >= 0, hours_per_day 0..24}` for cut suggestions. |
| `what_if` | `object` | No | `null` | Optional `{"appliance_hours": {"<name>": <hours 0..24>}}` to simulate changed daily hours over remaining days. |

#### Response (`200 OK`)
See concrete examples in `docs/examples/`:
- [`below_cliff.json`](examples/below_cliff.json) — 180 projected units (`subsidy_opted_in: true`, ₹0 bill)
- [`just_under_cliff.json`](examples/just_under_cliff.json) — 390 projected units (`subsidy_opted_in: true`, 10 units below 400-unit cliff)
- [`just_over_cliff.json`](examples/just_over_cliff.json) — 410 projected units (`subsidy_opted_in: true`, crossed 400-unit cliff)
- [`subsidy_not_opted_in.json`](examples/subsidy_not_opted_in.json) — 350 projected units (`subsidy_opted_in: false`, no subsidy/cliff)
- [`what_if.json`](examples/what_if.json) — 410 projected units with `what_if` cutting `heater` from `3` to `1` hr/day

Key response fields:
- `id`: 12-char hex result ID (saved to DynamoDB if `RESULTS_TABLE` is set).
- `projected_units`, `projected_bill`, `current_slab`, `next_slab_at`, `units_to_cliff`.
- `cliff_penalty_min`, `cliff_penalty_max`, `cliff_is_estimate`: Range across plausible unverified subsidy bases (`cliff_is_estimate: true` when unverified).
- `cliff`: Full cliff detection object.
- `breakdown`: Itemized `energy_charge`, `fixed_charge`, `surcharges`, `ppac` (with `valid_from`, `valid_until`, `stale`, `warning`), `electricity_tax`, `gross_bill`, `subsidy_discount`, `net_bill`.
- `warnings`: List of human-readable warnings (PPAC validity-window staleness, unverified subsidy base, high-consumption tax validation).
- `what_if` *(present only when `what_if` is sent)*: `appliance_hours`, `projected_units`, `delta_units`, `projected_bill`, `bill_savings`, `current_slab`, `next_slab_at`, `units_to_cliff`, `cliff_penalty_min`, `cliff_penalty_max`, `cliff_is_estimate`, `cliff`, `breakdown`.
- `advice`, `advice_note`, `confidence`, `tariff_source`, `explanation`.

#### Before & After `what_if` Example
- **Before (`just_over_cliff.json`, heater 3 hrs/day):** `projected_units: 410`, `projected_bill: 2423.30`, `current_slab: "401-800"`, `subsidy_applied: false`.
- **After (`what_if.json`, `what_if: {"appliance_hours": {"heater": 1.0}}`):** `what_if.projected_units: 362` (`delta_units: -48`), `what_if.projected_bill: 1424.01`, `what_if.bill_savings: 999.29`, `what_if.current_slab: "201-400"`, `what_if.next_slab_at: 400`, `what_if.units_to_cliff: 38`.

#### Error Responses
Consistent structured error shape (`400 Bad Request` / `404 Not Found` / `405 Method Not Allowed`):
```json
{
  "error": {
    "code": "OUT_OF_RANGE",
    "message": "sanctioned_load_kw cannot be negative",
    "field": "sanctioned_load_kw"
  }
}
```
Codes: `INVALID_JSON` (`body`), `MISSING_FIELD`, `INVALID_TYPE`, `INVALID_FORMAT`, `OUT_OF_RANGE`, `UNKNOWN_UTILITY` (`utility`), `NOT_FOUND`, `METHOD_NOT_ALLOWED`.

---

### 2. `GET /result/{id}`
Fetches a previously saved analysis result from DynamoDB (`RESULTS_TABLE`).
- `200 OK`: Saved JSON payload from `POST /analyze`.
- `404 Not Found`: `{"error": "not found"}` if `id` does not exist.
