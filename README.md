# PeakMeter
Catch winter electricity bill shocks before they hit. Upload meter photo + bill -> get exact slab warnings and daily heater limits.

## Backend API
Deterministic Python analysis + AWS Lambda / HTTP API Gateway + optional DynamoDB result persistence (7-day TTL).

- `GET /health` — service health check (`{"status": "ok", "service": "PeakMeter API"}`).
- `POST /analyze` — project month-end units, compute line-item bill breakdown, detect slab/subsidy cliffs, and return appliance cut advice (supports `what_if` and `PEAKMETER_MOCK=1`).
- `GET /result/{id}` — retrieve a saved analysis when `RESULTS_TABLE` is configured.
- `OPTIONS` — CORS preflight.

See [docs/api-contract.md](docs/api-contract.md) for full request/response schemas and [docs/DEMO_SCENARIO.md](docs/DEMO_SCENARIO.md) for the golden demo scenario.

## Local Tests
From the `backend` directory (no AWS account required):

```bash
python peakmeter/test_core.py
python peakmeter/test_delhi.py
python peakmeter/test_handler.py
```

Without `RESULTS_TABLE`, analyses are returned without persisting to DynamoDB.

## Run it locally
Run the real deterministic handler over HTTP at `http://127.0.0.1:8000` (no AWS account or DynamoDB required):

```powershell
python scripts/local_server.py
python scripts/smoke_test_local.py
```

See [docs/LOCAL_RUN.md](docs/LOCAL_RUN.md) for full Windows PowerShell instructions, including `sam validate --lint` and `sam build`.
