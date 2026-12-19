# PeakMeter Golden Demo Scenario (Video Script Reference)

All numbers below are generated deterministically from [`docs/examples/demo_scenario.json`](examples/demo_scenario.json).

## 1. Scenario Inputs
- **Utility:** `bses_brpl` (BSES Rajdhani Power Ltd., Delhi Domestic)
- **Sanctioned Load:** `3 kW` (Fixed Charge: `3 × ₹50 = ₹150.00/month`)
- **Subsidy Opted In:** `true`
- **Billing Date:** `2026-12-18` (inside Oct 2026 DERC PPAC order window `2026-12-10` to `2027-01-10`; PPAC = `20.44%`, `stale: false`)
- **Meter So Far:** `246 units` in `18 days` of a `30-day` cycle (`12 days` remaining)
- **Appliances:** `heater` (`2000 W`, `3 hrs/day`) and `geyser` (`1500 W`, `1 hr/day`)

---

## 2. Baseline Projection (Just Over the 400-Unit Cliff)
- **Projected Month-End Units:** **`410 units`** (`10 units` over the `400`-unit subsidy cliff)
- **Projected Bill:** **`₹2,423.30`**
  - Energy Charge (`200×3.00 + 200×4.50 + 10×6.50`): `₹1,565.00`
  - Fixed Charge (`3 kW × ₹50`): `₹150.00`
  - PPAC (`20.44%` on Energy + Fixed): `₹350.55`
  - Deficit Recovery Surcharge (`8%` on Energy + Fixed): `₹137.20`
  - Pension Trust Surcharge (`7%` on Energy + Fixed): `₹120.05`
  - Electricity Tax (`5%` on Energy + Energy PPAC + 8% Energy Surcharge): `₹100.50`
  - Delhi Govt. Subsidy (`>400` units): `₹0.00`

---

## 3. 400-Unit Cliff Penalty Range (`cliff_is_estimate: true`)
Crossing from `400` to `401` units triggers the following estimated jump across the three plausible 201–400 subsidy bases:
- **Minimum Penalty (`energy_charges` 50% base):** **`₹759.22`**
- **Maximum Penalty (`energy_plus_fixed` / `total_bill` 50% capped at ₹800):** **`₹809.22`**

---

## 4. Advice & Math Verification (`410` -> `≤ 400` Units)
PeakMeter recommends cutting both appliances proportionally over the remaining `12 days`:
- **Cut `heater` by `20 min/day`** (`20/60 × 2.0 kW × 12 days = 8.00 units`)
- **Cut `geyser` by `7 min/day`** (`7/60 × 1.5 kW × 12 days = 2.10 units`)
- **Total Cut:** `10.10 units` -> **`399.90 units`** (safely `≤ 400` units)
- **Verified Saving Range (`410` down to `400` units):**
  - **Minimum Estimate (`energy_charges` base):** **`₹842.21`** saved (bill drops from `₹2,423.30` to `₹1,581.09`)
  - **Maximum Estimate (`energy_plus_fixed` / `total_bill` capped at ₹800):** **`₹892.21`** saved (bill drops from `₹2,423.30` to `₹1,531.09`)

---

## 5. `what_if` Simulation (Cut Heater from 3 hrs/day to 2 hrs/day)
- **New Projected Units:** **`386 units`** (`-24 units`)
- **New Projected Bill:** **`₹1,523.21`** (**`₹900.09` saved**)
- **Cliff Position:** `14 units` below `400` (`cliff_penalty_min: ₹759.22`, `cliff_penalty_max: ₹809.22`, `cliff_is_estimate: true`)

---

## 6. `subsidy_opted_in: false` Comparison
- **Projected Units & Bill at 410 units:** **`410 units`**, **`₹2,423.30`** (same as opted-in above 400 units, since subsidy is ₹0 above 400).
- **Difference:** `next_slab_at` is `800` (`390 units` away, `cliff_is_estimate: false`) — cutting back to `400` units does **not** unlock the `₹759.22–₹809.22` subsidy cliff.

