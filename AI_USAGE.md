# AI Usage Log

This file records all AI tools used during the development of PeakMeter for the WeMakeDevs x AWS Winter Hacks hackathon.

| Date | Tool / Model | Purpose | Notes |
| :--- | :--- | :--- | :--- |
| 2026-12-18 | Antigravity (Gemini 4 Hydrogen) | Generalized data-driven tariff engine (`tariff.py`), cliff detection, line-item breakdown, PPAC validity-window staleness (20.44% BRPL / 19.93% BYPL), `subsidy_opted_in` flag, `what_if` simulation, structured `ValidationError`, `docs/api-contract.md`, golden `DEMO_SCENARIO`, and edge tests (`test_delhi.py`) | Deterministic arithmetic only; uncertain tax/subsidy flags remain configurable in JSON and labeled as estimates when unverified. |

