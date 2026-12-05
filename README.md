# DataBridge: local AI-assisted shipment onboarding

DataBridge turns inconsistent depot shipment exports into validated shipment records. It uses alias-based and local-LLM column mapping, then requires a human to confirm the mapping before any data is loaded.

> All included data is synthetic. This is a local portfolio demo, not a customer-facing deployment.

## Demo

![DataBridge upload result](docs/demo/databridge-dashboard.png)

Add a real demo-video URL here after recording. A link is not invented when no recording exists.

## What it does

- Accepts CSV and `.xlsx` shipment files.
- Suggests mappings from known header aliases and, when available, a local Ollama model.
- Sends only column names to the local model; rows are not sent to an external AI service.
- Requires human confirmation of every mapping.
- Validates required shipment IDs and ship dates, normalizes supported date formats, and rejects duplicate or incomplete rows.
- Stores accepted shipments and upload summaries in PostgreSQL through SQLAlchemy.
- Writes structured application logs for mapping and upload events.

## Stack

FastAPI, Streamlit, PostgreSQL, SQLAlchemy, OpenPyXL, Ollama, Docker Compose, and pytest.

## Project layout

```
app/          FastAPI service, database models, Streamlit dashboard
scripts/      data generation and evaluation tools
sample_data/  sample files and generated depot exports
tests/        pytest tests
docs/demo/    demo media
```

## One-command local setup

With Docker Desktop running:

```powershell
docker compose up --build
```

Open the dashboard at <http://localhost:8501> and the API docs at <http://localhost:8000/docs>.

For local AI mapping, install Ollama and pull the configured model:

```powershell
ollama pull qwen2.5:1.5b
ollama serve
```

If Ollama is unavailable, DataBridge continues with alias rules and clearly reports that fallback.

### Development setup

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.api:app --reload
.\.venv\Scripts\python.exe -m streamlit run app/dashboard.py
```

## API endpoints

- `GET /health`
- `POST /datasets/suggest-mapping`
- `POST /datasets/upload`
- `GET /datasets`
- `GET /datasets/{dataset_id}`
- `GET /datasets/{dataset_id}/shipments`

## Mapping evaluation

Evaluation run: **2026-12-06**.

`scripts/evaluate_mapping.py` compares alias rules with local Ollama mapping across 40 synthetic header variants: 28 alias-style sets and 12 held-out sets that are not included in the alias list. The alias rules scored **70.00% overall**: **100.00%** on alias-style headers and **0.00%** on held-out headers. Local Ollama scored **100.00% overall**, including **100.00%** on the held-out set.

This is a small synthetic evaluation, not a production benchmark. The held-out result shows that header-name rules depend on aliases already defined by the application; every AI suggestion still requires human confirmation.

```powershell
.\.venv\Scripts\python.exe scripts/generate_messy_data.py
.\.venv\Scripts\python.exe scripts/evaluate_mapping.py --provider both
.\.venv\Scripts\python.exe -m pytest
```

The generator writes four 1,000-row synthetic depot exports with different headers, date formats, duplicates, and missing IDs.

## Current limits

- The first worksheet is used for Excel uploads; legacy `.xls` files are unsupported.
- This local demo has no sign-in or customer-specific access controls.
- The Compose database password is for local development only.
