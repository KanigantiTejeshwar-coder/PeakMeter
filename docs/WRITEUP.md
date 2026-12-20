# PeakMeter: catch winter electricity bill shocks before they hit

Team innovatrix, WeMakeDevs x AWS Winter Hacks.

## The problem
In Delhi, running a heater and a geyser through December can push a household past 400 units in a month. Above 400 units the government subsidy disappears for the whole month, so a few extra units can add hundreds of rupees to the bill. Most people only find out when the bill arrives. PeakMeter is for students in rented rooms and families who run room heaters in winter.

## What it does
The user enters their meter readings, billing days, sanctioned load, whether they receive the subsidy, and their heater and geyser usage. PeakMeter:
- forecasts the month-end bill using the BSES (BRPL and BYPL) domestic tariff, itemised into energy, fixed charge, surcharges, PPAC, electricity tax and subsidy;
- shows where the next bill cliff is and what crossing it costs;
- tells the user how many minutes a day to cut each appliance to get back under the line;
- recalculates when the user changes appliance hours ("what if").

Example (demo household, invented numbers): 3 kW load, 246 units in 18 days of a 30-day cycle, a 2 kW heater for 3 hours a day and a 1.5 kW geyser for 1 hour a day. PeakMeter projects about 410 units and a bill of about Rs 2,423.30, and suggests about 20 fewer heater minutes and 7 fewer geyser minutes a day to return to 400 units. Cutting the heater from 3 to 2 hours a day gives about 386 units and a bill of about Rs 1,523 (an estimate).

## How it is built
- All bill maths is deterministic Python. No language model calculates or explains numbers; explanations are template text built from the calculator's output.
- The tariff is data, not code. Every rule carries a status: verified on a real bill, documented in official text, or unverified.
- The 201 to 400 unit subsidy rule is not publicly specified in enough detail, so subsidy-dependent numbers are shown as an estimate range and labelled as an estimate.
- PPAC is a dated setting with its own validity window, and the app warns if it may be outdated.
- The web page in Frontend/live is a single-file HTML, CSS and vanilla JavaScript app built to match the layout and styling of the earlier compiled prototype (Frontend/PEAKMETER.html). It calls the backend's POST /analyze endpoint directly and displays the result, breakdown, advice and caveats from the backend. If the backend is unreachable it shows an error and clears all forecast numbers (no hardcoded rates or fallback bill figures).
- Tests: engine, Delhi tariff, handler and local-server test suites all pass.

## Where AWS fits
- The backend is defined as an AWS SAM template (backend/template.yaml): an AWS Lambda function (Python 3.12) behind an Amazon API Gateway HTTP API, saving results in an Amazon DynamoDB table with automatic expiry.
- We validate and build it with the open-source AWS SAM CLI (sam validate --lint, sam build).
- The same Lambda handler code runs locally behind a small local server, so the whole product works on a laptop without an AWS account.
- It is not deployed to an AWS account for this submission. The template is ready to deploy.

## Data sources and credits
- DERC domestic tariff schedule for FY 2021-22 (slabs, fixed charges, surcharges).
- DERC PPAC order dated 10 December 2026 (BRPL 20.44%, BYPL 19.93%, valid until about 10 January 2027).
- The Delhi government subsidy order as quoted on BSES bills.
- A real BRPL bill was used privately to check the formulas. It is not in the repository, and no personal data is.
- All demo numbers are invented.
- Frontend/live/index.html is plain HTML, CSS and vanilla JavaScript with Google Fonts (Bricolage Grotesque and Figtree) and inline SVG icons/charts. The earlier compiled demo page in Frontend/PEAKMETER.html (not connected to the backend) was built with React, Tailwind CSS, Recharts and Framer Motion (all MIT licensed).

## AI tools used
Claude (Anthropic) for planning, research and review; an AI coding agent (Antigravity) for writing and testing code; AI help for drafting the narration and this writeup. All final numbers were checked by hand against the tariff rules.

## Limits
- Delhi BRPL and BYPL domestic tariffs only.
- One subsidy rule is unverified, so subsidy figures are ranges.
- The forecast assumes usage continues at the current pace.
- Advice currently targets a cliff the user has already crossed.
- Not an official bill. Not affiliated with BSES or DERC.

## Run it
See docs/LOCAL_RUN.md. Run python scripts/local_server.py, then in a second terminal run python -m http.server 5500 --directory Frontend/live and open http://localhost:5500.
