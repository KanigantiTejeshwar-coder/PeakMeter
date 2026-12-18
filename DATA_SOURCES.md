# Data Sources & Licenses

Every external data source and library used in PeakMeter is recorded below.

## Official Regulatory & Utility Tariff Sources
1. **Official DERC Tariff Schedule for FY 2021-22** — [https://www.derc.gov.in](https://www.derc.gov.in)
   - Tariff Orders for FY 2021-22 (Petition No. 01/2021 for BRPL, Petition No. 02/2021 for BYPL), dated 2021-09-30 (Pages 5–8 of 14): Domestic energy slabs, load-based fixed charges, 8% deficit recovery surcharge, 7% Pension Trust surcharge, and statutory tax exclusion.
   - DERC FPPAS / PPAC Order dated 2026-12-10 (for October 2026): Normative 10% cap (Regulation 134(d)) relaxed to 12.5% ceiling (Regulation 172) for October 2026 billing cycles; prudence-checked admissible rates were 35.77% (BRPL) and 26.54% (BYPL), charged on Energy Charges + Fixed Charges. Config stores the 12.5% charged ceiling.
   - Public regulatory orders (Delhi Electricity Regulatory Commission).

2. **Private Real BRPL Bill (High-Consumption Reference)**
   - Used strictly in-memory to verify the calculator formulas for slabs, FPPAS, 8% deficit recovery surcharge, 7% pension trust surcharge, and 5% electricity tax (`5%` on `Energy Charges + FPPAS on Energy Charges + 8% Surcharge on Energy Charges`).
   - The calculator reproduced the private real BRPL bill to the paisa. No personal data, account numbers, or bill figures from it are stored in the repository.

3. **Synthetic Demo PNG (Non-Ground-Truth)**
   - The synthetic bill image in the local private folder is only a demo/Textract sample and is **not** used as ground truth for any tariff or tax rule.

4. **Government of NCT of Delhi — Department of Power** — [https://www.delhi.gov.in](https://www.delhi.gov.in)
   - GoNCTD Order No. `F.6/85/Power/2024/447-459` dated 2024-03-14 (quoted on official BRPL bill footer): 100% subsidy for `<=200` units/month (`documented_in_official_text`), up to ₹800/month for `201–400` units/month (`unverified` base), no subsidy `>400` units/month.

## Libraries (Backend)
- Python 3.12 Standard Library (`datetime`, `json`, `math`, `os`, `pathlib`, `uuid`) — PSF License.
- `boto3` (optional AWS Lambda DynamoDB persistence) — Apache License 2.0.
- `strands-agents` (optional Bedrock explanation wrapper) — Apache License 2.0.
