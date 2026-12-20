# PeakMeter Live Demo Numbers Reference

All numbers below are copied verbatim from live `peakmeter.analyze.analyze()` output in this clone (`utility: "bses_brpl"`, `sanctioned_load_kw: 3`, `subsidy_opted_in: true`, `billing_date: "2026-12-18"`, `days_elapsed: 18`, `billing_days: 30`, `appliances: [{name: "heater", watts: 2000, hours_per_day: 3}, {name: "geyser", watts: 1500, hours_per_day: 1}]`, no `ppac_percent` override).

Every row cites the exact JSON field path from the live response.

---

## 1. Case 1 — Baseline (`units_so_far: 246`, projects `410` units)

| Metric | Value | JSON field path |
|---|---:|---|
| Projected units | `410` | `projected_units` |
| Projected bill (single number) | `2423.3` | `projected_bill` / `breakdown.net_bill` |
| Gross bill | `2423.3` | `breakdown.gross_bill` |
| Current slab | `"401-800"` | `current_slab` |
| Next cliff ahead | `800` | `next_slab_at` / `cliff.next_cliff_at` |
| Units to next cliff | `390` | `units_to_cliff` / `cliff.units_to_cliff` |
| Lower cliff boundary | `400` | `cliff.lower_cliff` |
| Cliff type (at 800) | `"slab_boundary"` | `cliff.cliff_type` |
| Cliff penalty min | `9.93` | `cliff_penalty_min` / `cliff.cliff_penalty_min` |
| Cliff penalty max | `9.93` | `cliff_penalty_max` / `cliff.cliff_penalty_max` |
| Cliff is estimate | `false` | `cliff_is_estimate` / `cliff.cliff_is_estimate` |
| Energy charge | `1565.0` | `breakdown.energy_charge` |
| Fixed charge | `150.0` | `breakdown.fixed_charge` |
| Deficit recovery surcharge | `137.2` | `breakdown.surcharges.deficit_recovery` |
| Pension trust surcharge | `120.05` | `breakdown.surcharges.pension_trust` |
| Surcharges total | `257.25` | `breakdown.surcharges_total` |
| PPAC amount | `350.55` | `breakdown.ppac.amount` |
| PPAC on energy | `319.89` | `breakdown.ppac.fppas_energy` |
| PPAC on fixed | `30.66` | `breakdown.ppac.fppas_fixed` |
| PPAC percent | `20.44` | `breakdown.ppac.percent` |
| PPAC stale | `false` | `breakdown.ppac.stale` |
| Electricity tax | `100.5` | `breakdown.electricity_tax` |
| Subsidy applied | `false` | `breakdown.subsidy_applied` |
| Subsidy discount | `0.0` | `breakdown.subsidy_discount` |
| Subsidy status | `"unverified"` | `breakdown.subsidy_status` |
| Heater cut (min/day) | `20` | `advice[0].cut_minutes_per_day` |
| Heater saves (single number, min base) | `673.77` | `advice[0].saves` |
| Geyser cut (min/day) | `7` | `advice[1].cut_minutes_per_day` |
| Geyser saves (single number, min base) | `168.44` | `advice[1].saves` |
| Advice note | `"Cutting this much lands you at 400 units, one slab lower."` | `advice_note` |
| Confidence | `"high"` | `confidence` |

---

## 2. Case 2 — `what_if` Heater to 2 h/day (`units_so_far: 246`, `what_if: {"appliance_hours": {"heater": 2}}`)

The top-level response keeps the Case 1 baseline (`projected_units: 410`, `projected_bill: 2423.3`). The simulation values live under `what_if`:

| Metric | Value | JSON field path |
|---|---:|---|
| Override hours | `{"heater": 2}` | `what_if.appliance_hours` |
| New projected units | `386` | `what_if.projected_units` |
| Delta units | `-24` | `what_if.delta_units` |
| New projected bill (single number) | `1523.21` | `what_if.projected_bill` / `what_if.breakdown.net_bill` |
| Bill savings vs baseline (single number) | `900.09` | `what_if.bill_savings` |
| Gross bill | `2241.71` | `what_if.breakdown.gross_bill` |
| Current slab | `"201-400"` | `what_if.current_slab` |
| Next cliff ahead | `400` | `what_if.next_slab_at` / `what_if.cliff.next_cliff_at` |
| Units to cliff | `14` | `what_if.units_to_cliff` / `what_if.cliff.units_to_cliff` |
| Lower cliff boundary | `200` | `what_if.cliff.lower_cliff` |
| Cliff type (at 400) | `"both"` | `what_if.cliff.cliff_type` |
| Cliff penalty min | `759.22` | `what_if.cliff_penalty_min` / `what_if.cliff.cliff_penalty_min` |
| Cliff penalty max | `809.22` | `what_if.cliff_penalty_max` / `what_if.cliff.cliff_penalty_max` |
| Cliff is estimate | `true` | `what_if.cliff_is_estimate` / `what_if.cliff.cliff_is_estimate` |
| Energy charge | `1437.0` | `what_if.breakdown.energy_charge` |
| Fixed charge | `150.0` | `what_if.breakdown.fixed_charge` |
| Deficit recovery surcharge | `126.96` | `what_if.breakdown.surcharges.deficit_recovery` |
| Pension trust surcharge | `111.09` | `what_if.breakdown.surcharges.pension_trust` |
| Surcharges total | `238.05` | `what_if.breakdown.surcharges_total` |
| PPAC amount | `324.38` | `what_if.breakdown.ppac.amount` |
| PPAC on energy | `293.72` | `what_if.breakdown.ppac.fppas_energy` |
| PPAC on fixed | `30.66` | `what_if.breakdown.ppac.fppas_fixed` |
| PPAC percent | `20.44` | `what_if.breakdown.ppac.percent` |
| Electricity tax | `92.28` | `what_if.breakdown.electricity_tax` |
| Subsidy applied | `true` | `what_if.breakdown.subsidy_applied` |
| Subsidy discount (single number, unverified) | `718.5` | `what_if.breakdown.subsidy_discount` |
| Subsidy status | `"unverified"` | `what_if.breakdown.subsidy_status` |

---

## 3. Case 3 — Below the Cliff (`units_so_far: 234`, projects `390` units)

| Metric | Value | JSON field path |
|---|---:|---|
| Projected units | `390` | `projected_units` |
| Projected bill (single number) | `1539.75` | `projected_bill` / `breakdown.net_bill` |
| Gross bill | `2267.25` | `breakdown.gross_bill` |
| Current slab | `"201-400"` | `current_slab` |
| Next cliff ahead | `400` | `next_slab_at` / `cliff.next_cliff_at` |
| Units to cliff | `10` | `units_to_cliff` / `cliff.units_to_cliff` |
| Lower cliff boundary | `200` | `cliff.lower_cliff` |
| Cliff type (at 400) | `"both"` | `cliff.cliff_type` |
| Cliff penalty min | `759.22` | `cliff_penalty_min` / `cliff.cliff_penalty_min` |
| Cliff penalty max | `809.22` | `cliff_penalty_max` / `cliff.cliff_penalty_max` |
| Cliff is estimate | `true` | `cliff_is_estimate` / `cliff.cliff_is_estimate` |
| Energy charge | `1455.0` | `breakdown.energy_charge` |
| Fixed charge | `150.0` | `breakdown.fixed_charge` |
| Deficit recovery surcharge | `128.4` | `breakdown.surcharges.deficit_recovery` |
| Pension trust surcharge | `112.35` | `breakdown.surcharges.pension_trust` |
| Surcharges total | `240.75` | `breakdown.surcharges_total` |
| PPAC amount | `328.06` | `breakdown.ppac.amount` |
| PPAC on energy | `297.4` | `breakdown.ppac.fppas_energy` |
| PPAC on fixed | `30.66` | `breakdown.ppac.fppas_fixed` |
| PPAC percent | `20.44` | `breakdown.ppac.percent` |
| Electricity tax | `93.44` | `breakdown.electricity_tax` |
| Subsidy applied | `true` | `breakdown.subsidy_applied` |
| Subsidy discount (single number, unverified) | `727.5` | `breakdown.subsidy_discount` |
| Subsidy status | `"unverified"` | `breakdown.subsidy_status` |
| Advice | `[]` | `advice` |
| Advice note | `"Even switching your listed appliances off for the rest of the month would not bring you down to 200 units."` | `advice_note` |
| Confidence | `"high"` | `confidence` |
