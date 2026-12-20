# Running PeakMeter Locally (Windows PowerShell)

No AWS account, AWS credentials, or DynamoDB table are required to run PeakMeter locally.

## 1. Start the local HTTP server

From the repository root:

```powershell
python scripts/local_server.py
```

The server listens on `http://127.0.0.1:8000` with:
- `GET /health`
- `POST /analyze`
- `OPTIONS` (CORS preflight for localhost browser frontends on any port)
- `PEAKMETER_MOCK=0` (real deterministic tariff engine)
- `RESULTS_TABLE` unset (DynamoDB persistence is a no-op)

## 1b. Start the frontend (in a second terminal)

From the repository root, while the local backend server above stays running:

```powershell
python -m http.server 5500 --directory Frontend/live
```

Then open `http://localhost:5500` (or `http://127.0.0.1:5500`) in your browser. Both origins are allowed by CORS on `scripts/local_server.py`.

Leave both terminals open while using the app:
- **Terminal 1 (backend):** `python scripts/local_server.py` (serves `http://127.0.0.1:8000`)
- **Terminal 2 (frontend):** `python -m http.server 5500 --directory Frontend/live` (serves `http://localhost:5500`)

The page in `Frontend/live/index.html` calls `POST http://127.0.0.1:8000/analyze` directly on load and opens on the **Overview** screen. If Terminal 1 is stopped or unreachable, the page clears forecast numbers and displays an error message instead of fallback numbers.

> **Python on Windows:** If `python` opens the Microsoft Store instead of running Python, use the full path to your Python executable (for example, your Anaconda `python.exe`).

## 2. Run the local smoke test (in a separate PowerShell window)

From the repository root:

```powershell
python scripts/smoke_test_local.py
```

This verifies:
- `GET /health` returns `200` (`{"status": "ok", "service": "PeakMeter API"}`) with CORS headers
- `OPTIONS /analyze` returns `204` with CORS headers
- `POST /analyze` with the golden scenario (`bses_brpl`, `3 kW`, `subsidy_opted_in: true`, `units_so_far: 246`, `days_elapsed: 18`, `billing_days: 30`, no `ppac_percent` override) returns `projected_units: 410`, `projected_bill: 2423.3`, and advice (`heater`: `20 min/day`, `geyser`: `7 min/day`)
- `POST /analyze` at the `400`-unit subsidy cliff edge (`units_so_far: 240`) returns `cliff_penalty_min: 759.22`, `cliff_penalty_max: 809.22`, and `cliff_is_estimate: true`
- Malformed JSON returns `400` with `INVALID_JSON`
- Unknown route returns `404`

For a deployed API with DynamoDB persistence, use `scripts/smoke_test.py` (see [docs/DEPLOY.md](DEPLOY.md)).

## 3. Run all test suites

From the `backend` folder:

```powershell
cd backend
python peakmeter/test_core.py
python peakmeter/test_delhi.py
python peakmeter/test_handler.py
python peakmeter/test_local_server.py
```

## 4. Validate and build with AWS SAM CLI (no AWS account required)

From the `backend` folder:

```powershell
cd backend
sam validate --template-file template.yaml --lint
sam build --template-file template.yaml
```

> **Python version note:** `backend/template.yaml` specifies `Runtime: python3.12`. If your local environment runs **Python 3.13**, `sam build` may fail or warn when matching the `python3.12` runtime. Do **not** edit `template.yaml` for a local mismatch — instead install Python 3.12 locally or run `sam build --use-container` (with Docker Desktop) to build inside the exact Lambda Python 3.12 environment.

Do not commit `.aws-sam/` (it is already listed in `.gitignore`).
