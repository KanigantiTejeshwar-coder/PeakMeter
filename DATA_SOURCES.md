# Data Sources & Licenses

Every external data source and library used in PeakMeter is recorded below.

## Official Regulatory & Utility Tariff Sources
1. **Delhi Electricity Regulatory Commission (DERC)** — [https://www.derc.gov.in](https://www.derc.gov.in)
   - Tariff Orders for FY 2021-22 (Petition No. 01/2021 for BRPL, Petition No. 02/2021 for BYPL), dated 2021-09-30: Domestic energy slabs, load-based fixed charges, 7% Pension Trust surcharge.
   - DERC FPPAS / PPAC Orders (Order dated 2026-12-10 for October 2026): Monthly FPPAS ceiling (12.5% relaxed cap vs. 35.77% BRPL / 26.54% BYPL admissible) and base rule (Energy Charges + Fixed Charges).
   - Public regulatory orders (Government of NCT of Delhi / Statutory Regulatory Commission).

2. **BSES Delhi (BRPL & BYPL)** — [https://www.bsesdelhi.com](https://www.bsesdelhi.com)
   - Published domestic tariff schedule, 8% deficit recovery surcharge, 5% electricity tax, and PPAC disclosures.

3. **Government of NCT of Delhi — Department of Power** — [https://www.delhi.gov.in](https://www.delhi.gov.in)
   - Voluntary Domestic Electricity Subsidy Scheme (0–200 units 100% waiver, 201–400 units 50% capped at ₹800/month, opt-in with Aadhaar). Exact bill line-item mechanics marked `verified: false` pending redacted bill confirmation.

## Libraries (Backend)
- Python 3.12 Standard Library (`json`, `math`, `os`, `pathlib`, `uuid`) — PSF License.
- `boto3` (optional AWS Lambda DynamoDB persistence) — Apache License 2.0.
- `strands-agents` (optional Bedrock explanation wrapper) — Apache License 2.0.

