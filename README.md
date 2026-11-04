# DataBridge: AI-Assisted Customer Data Onboarding

DataBridge is a local portfolio demo for onboarding shipment data from multiple logistics depots. It accepts CSV and Excel workbooks, uses AI to suggest how incoming columns map to shipment fields, lets a person confirm the mapping, validates each row, and saves accepted shipments and upload reports in PostgreSQL.

> All sample data is synthetic. This project is a local demo, not a deployed customer system.

## What this demonstrates

- Translating an operations data-quality problem into a usable onboarding workflow.
- Combining AI-assisted suggestions with mandatory human confirmation.
- Building a small full-stack system with a Python API, dashboard, and relational database.
- Reporting data-quality issues clearly instead of silently discarding bad records.

## Customer problem

Northstar Logistics receives shipment exports with inconsistent column names, date formats, duplicate IDs, and missing values. Operations staff need a repeatable way to inspect incoming files, identify bad rows, and store clean shipment records for reporting.

## Users and assumptions

**Users:** operations analysts and depot managers. The customer's IT contact would help confirm file formats and deployment requirements.

Current assumptions:

- A shipment ID is required and must be unique within one upload.
- A ship date is required.
- A delivery date can be blank while a shipment is in transit.
- Rows that fail validation are reported and excluded from accepted shipments.
- Excel workbooks use the first worksheet.
- Text dates are accepted as `YYYY-MM-DD`, `DD/MM/YYYY`, or `DD-MM-YYYY` and stored as `YYYY-MM-DD`. Excel-native date cells are read as dates and normalized too.

Questions to confirm with a real customer include which fields are mandatory, whether shipment IDs are globally unique across depots, which time zones and date formats are used, and how duplicate shipments should be handled.

## Features

- Upload `.csv` and `.xlsx` files through a Streamlit dashboard.
- Suggest column mappings using known header-name aliases, or optionally use a local Ollama model to suggest mappings from header names only; a person reviews and confirms every mapping.
- Validate required shipment IDs and ship dates, flag duplicate IDs, and normalize supported date formats.
- Show accepted rows, rejected rows, error descriptions, and row counts.
- Store accepted shipments, mapping choices, and upload summaries in PostgreSQL.
- List recent uploads and expose API endpoints through FastAPI.

## Technology stack

| Layer | Tools |
| --- | --- |
| Dashboard | Streamlit |
| API | FastAPI and Pydantic |
| Data storage | PostgreSQL and SQLAlchemy |
| File processing | Python `csv` module and OpenPyXL |
| Local AI mapping | Ollama with Qwen 2.5 |
| Local infrastructure | Docker Compose |

## Architecture

```mermaid
flowchart LR
  User --> Dashboard[Streamlit dashboard]
  Dashboard --> API[FastAPI service]
  API --> Ingest[Read, map, and validate CSV or Excel]
  Ingest --> DB[(PostgreSQL)]
  API --> Dashboard
```

## Run locally on Windows

Prerequisites: Python 3.12 or compatible, Docker Desktop, and VS Code (or another terminal/editor).

Open a PowerShell terminal in this project folder. Start PostgreSQL:

```powershell
docker compose up -d db
```

Install the Python packages into the project's virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For free, local AI suggestions, install Ollama, download the configured model with `ollama pull qwen2.5:1.5b`, and keep Ollama running. The project defaults to the local Ollama provider; no API key is needed. If Ollama is unavailable, the dashboard falls back to header-name rules. An optional OpenAI provider can be enabled in `.env` with `AI_PROVIDER=openai` and an `OPENAI_API_KEY`; that option may incur API usage charges billed separately from ChatGPT.

Open two additional terminals in the same project folder. In the first, start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --reload
```

In the second, start the dashboard:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

Open the dashboard at <http://localhost:8501>. The API health check is at <http://127.0.0.1:8000/health>, and interactive API documentation is at <http://127.0.0.1:8000/docs>.

To stop the API or dashboard, press `Ctrl+C` in its terminal. To stop the database container while preserving its stored volume, run `docker compose stop db`. Start it again later with `docker compose up -d db`.

## API overview

- `GET /health` — health check.
- `POST /datasets/suggest-mapping` — suggest a mapping from header names using local Ollama by default, with header-name rules as a fallback. OpenAI is optional when explicitly configured.
- `POST /datasets/upload` — upload a CSV or `.xlsx` file and optional confirmed column mapping.
- `GET /datasets` — list recent uploads.
- `GET /datasets/{dataset_id}` — get an upload summary and rejected-row report.
- `GET /datasets/{dataset_id}/shipments` — list accepted shipment rows.

## Two-minute demo flow

1. Start PostgreSQL, the FastAPI service, and the Streamlit dashboard.
2. Upload `shipments.csv`, which deliberately contains one duplicate ID and one missing ID.
3. Click **Ask AI for mapping suggestions**. Only the column names are shared with the local model; spreadsheet rows are not sent to an external service.
4. Review the suggested mapping and click **Confirm mapping and load data**.
5. Show the result: four received rows, two accepted records, and two rejected rows with their reasons.
6. Refresh the page or use `GET /datasets` in API docs to show the saved upload history.

## Current limits and next improvements

- Header-name rules remain available as a fallback. AI suggestions are optional and must be confirmed by a person. Local model quality and speed depend on the computer's hardware.
- Only the first worksheet of an Excel workbook is read. Legacy `.xls` workbooks are not supported.
- There is no sign-in or customer-specific access control.
- The database password in `docker-compose.yml` is for local development only and must not be reused in a deployed system.
- Upload size is limited to 10 MB by the API.

Possible future work includes stronger evaluation of mapping quality, authentication and authorization, customer-specific deployment configuration, and a deployment and operations guide.
