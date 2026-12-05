# DataBridge Placement Notes

These notes explain the project in simple language. Read the short answers first, then use the detailed sections before interviews.

---

## 1. Project in one sentence

**DataBridge is an AI-assisted customer data onboarding platform that accepts shipment CSV or Excel files, suggests how their columns should map to a standard format, lets a person confirm the mapping, validates the rows, and stores the clean data in PostgreSQL.**

## 2. The problem it solves

Real customers often send spreadsheets with different column names and poor-quality data.

For example, one depot might send:

```text
Tracking Number, Origin, Destination, Ship Date
```

Another might send:

```text
Load ID, From, To, Shipment Date
```

Before DataBridge, an operations person would manually inspect every file and fix errors. DataBridge makes that process repeatable:

1. Upload a file.
2. Suggest which input columns mean shipment ID, origin, destination, and so on.
3. Let a human review the suggestion.
4. Reject invalid rows with a clear reason.
5. Save valid rows and the upload report.

## 3. Fictional customer and users

The fictional customer is **Northstar Logistics**.

Main users:

- **Operations analyst:** uploads depot shipment files and reviews errors.
- **Depot manager:** checks how many shipment rows were accepted or rejected.
- **Customer IT contact:** helps confirm expected file formats and deployment needs.

All data used in the project is synthetic. Never say that it is real customer data.

## 4. Main features

- Uploads `.csv` and `.xlsx` files.
- Reads headers from the first worksheet for Excel files.
- Suggests column mappings using both header rules and a local AI model.
- Requires human confirmation before importing the data.
- Accepts multiple input date formats and converts them to `YYYY-MM-DD`.
- Detects a missing shipment ID.
- Detects duplicate shipment IDs within one upload.
- Shows accepted rows, rejected rows, and the reason for each rejection.
- Stores upload history and accepted shipment records in PostgreSQL.
- Includes FastAPI documentation at `/docs`.

## 5. Technology stack and why it was chosen

| Technology | What it does in this project | Why it was chosen |
| --- | --- | --- |
| Python | Main programming language | Fast to build data workflows and APIs. |
| FastAPI | Backend REST API | Clear endpoint definitions, validation, and automatic API documentation. |
| Streamlit | Web dashboard | Lets us build a usable internal operations interface quickly. |
| PostgreSQL | Database | Reliable relational storage for datasets, shipments, and error reports. |
| SQLAlchemy | Database ORM | Lets Python work with database tables using models and queries. |
| Docker Compose | Runs PostgreSQL locally | Makes the database setup repeatable on another machine. |
| OpenPyXL | Reads Excel `.xlsx` files | Supports spreadsheet workbooks without Microsoft Excel being required at runtime. |
| Ollama + Qwen 2.5 | Local AI mapping suggestions | Free, private, and does not require paid API credits. |
| Git and GitHub | Version control and portfolio hosting | Tracks changes and lets recruiters view the project. |

## 6. Architecture

```text
User
  │ uploads CSV/XLSX
  ▼
Streamlit dashboard (dashboard.py)
  │ HTTP requests
  ▼
FastAPI backend (api.py)
  ├── reads file headers and rows
  ├── asks Ollama for mapping suggestions when requested
  ├── validates and normalizes rows
  ▼
PostgreSQL database (Docker container)
  ├── dataset upload summaries
  ├── accepted shipments
  └── rejected-row error reports
```

### How to explain this in an interview

> The Streamlit app is the user interface. It sends the file and confirmed mapping to a FastAPI backend. The backend owns validation and data processing, so the business logic is not only in the UI. PostgreSQL stores the upload record, accepted shipment records, and validation errors. Ollama runs locally and only receives column names for mapping suggestions.

## 7. Project files

| File | Purpose |
| --- | --- |
| `dashboard.py` | Streamlit UI for upload, mapping review, results, and upload history. |
| `api.py` | FastAPI routes, AI suggestion logic, CSV/Excel reading, validation, and database calls. |
| `database.py` | SQLAlchemy models and database connection/setup functions. |
| `docker-compose.yml` | Local PostgreSQL container configuration. |
| `requirements.txt` | Python packages needed to run the project. |
| `.env` | Local configuration/secrets. It is ignored by Git and must never be uploaded. |
| `.env.example` | Safe example configuration without secrets. |
| `shipments.csv` | Synthetic test file with valid and invalid rows. |
| `README.md` | GitHub-facing project explanation and setup guide. |

## 8. CSV and Excel ingestion

### CSV

The backend uses Python's built-in `csv` module. It reads the header row first, then processes each data row.

### Excel

The backend uses OpenPyXL. It opens the `.xlsx` workbook and reads the first worksheet.

### Why only the first worksheet?

It is a deliberate MVP decision. It keeps the first version simple. In a real production rollout, the user should select a worksheet and preview it before import.

## 9. Schema detection and column mapping

The application has a **standard internal schema**:

```text
shipment_id
origin
destination
ship_date
delivered_at
status
```

Incoming files can use different header names. For example:

```text
Tracking Number → shipment_id
Ship Date       → ship_date
Delivered At    → delivered_at
```

### Rule-based suggestions

The app first uses aliases. For example, `Tracking Number`, `Load ID`, and `Shipment ID` can all represent `shipment_id`.

This is fast, predictable, and works without AI.

### AI-assisted suggestions

When the user clicks **Ask AI for mapping suggestions**, the app sends only the column names to the local Ollama model. It does not send spreadsheet rows.

The model suggests a mapping and gives a confidence level and reason. The user still checks dropdowns and confirms the mapping.

### Why human confirmation is important

AI can make mistakes. A wrong mapping could put data in the wrong field. Human review makes this a safer **human-in-the-loop** workflow.

### Good interview answer

> I used AI as an assistant, not as an automatic decision maker. The model suggests mappings from headers, but a user must confirm every mapping before the file is loaded. This gives speed without losing operational control.

## 10. Local AI with Ollama

Ollama runs the model on the user's own computer.

This project uses:

```text
qwen2.5:1.5b
```

The model is used only for column-name mapping suggestions. It is useful because it can understand uncommon labels better than a fixed alias list.

### Why local AI instead of a paid cloud API?

- No API credits are needed.
- The demo works without sending headers to an external AI provider.
- It is easier to show in a portfolio project.

### Limitation

Small local models may be slower or less accurate than larger cloud models. That is why rule-based fallback and human confirmation are still included.

## 11. Validation and data cleaning

Validation means checking whether data follows required rules before storage.

Current rules:

| Rule | Example problem | Result |
| --- | --- | --- |
| Shipment ID is required | Blank `shipment_id` | Row rejected. |
| Shipment ID must be unique in one upload | Same ID appears twice | Later duplicate row rejected. |
| Ship date is required | Blank ship date | Row rejected. |
| Date must be recognized | Unsupported date text | Row rejected. |
| Date normalization | `20/10/2026` | Stored as `2026-10-20`. |

The system does not silently delete bad rows. It reports the row number and reason, such as:

```text
Row 4: Duplicate shipment ID: SHP-1002
Row 5: Missing shipment ID
```

### Why this matters

This creates trust. Operations staff can fix source files instead of wondering why some records disappeared.

## 12. Database design

PostgreSQL stores the data after validation.

Important stored information:

- Dataset ID and filename.
- Number of rows received, accepted, and rejected.
- Confirmed column mapping.
- Accepted shipment records.
- Rejected row numbers and error messages.
- Time when the dataset was created.

### Why use a database instead of keeping data in memory?

Data in memory disappears when the program stops. PostgreSQL preserves the upload history and lets the dashboard show earlier imports.

## 13. API endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Confirms that the backend is running. |
| `POST /datasets/suggest-mapping` | Gets AI or rule-based mapping suggestions from header names. |
| `POST /datasets/upload` | Uploads and processes a CSV/XLSX file with the confirmed mapping. |
| `GET /datasets` | Returns recent upload summaries. |
| `GET /datasets/{dataset_id}` | Returns one dataset's summary and rejected-row report. |
| `GET /datasets/{dataset_id}/shipments` | Returns accepted shipment records for one dataset. |

FastAPI automatically provides interactive documentation at:

```text
http://127.0.0.1:8000/docs
```

## 14. Docker and local setup

Docker Compose runs PostgreSQL in a container. This avoids asking every developer to install and configure PostgreSQL manually.

Start the database:

```powershell
docker compose up -d db
```

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --reload
```

Start the dashboard in another terminal:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard.py
```

Open:

```text
Dashboard: http://localhost:8501
API health: http://127.0.0.1:8000/health
API docs:  http://127.0.0.1:8000/docs
```

## 15. Git and GitHub

Git tracks the project history. GitHub hosts the repository online.

Your repository:

```text
https://github.com/sandyilan/databridge-ai-onboarding
```

When you make future code changes:

```powershell
git add .
git commit -m "Describe the change"
git push
```

Do not upload `.env`. It may contain an API key or other secret configuration. The `.gitignore` file protects it.

## 16. Trade-offs and current limitations

Every project has limits. Explaining them honestly is a good interview skill.

| Current decision | Benefit | Limitation / future improvement |
| --- | --- | --- |
| Streamlit UI | Fast to build for an internal tool | A React frontend would provide more control in production. |
| First Excel worksheet only | Simple MVP | Let the user choose a worksheet and preview data. |
| Mapping by headers | Keeps AI scope small and private | Add sample-value analysis and mapping evaluations. |
| Local Ollama model | Free and private | Larger models may provide stronger mapping accuracy. |
| No authentication | Faster local demonstration | Add sign-in, roles, and tenant isolation. |
| Local Docker database | Easy development setup | Use managed database, backups, monitoring, and secrets management in production. |
| Duplicate check per upload | Clear first MVP rule | Add global deduplication across historical uploads if the customer requires it. |

## 17. What I would build next

1. File preview and editable mapping before import.
2. Worksheet selection for Excel files.
3. Authentication, user roles, and customer-specific access.
4. Better evaluation tests for mapping accuracy.
5. Background processing for very large files.
6. Audit log of who uploaded and confirmed each mapping.
7. Deployment guide, monitoring, backups, and CI/CD pipeline.

## 18. Two-minute demo script

Use this when showing the project to a recruiter or interviewer.

> This is DataBridge, an AI-assisted data onboarding platform for logistics teams. Operations teams receive shipment spreadsheets from different depots, but the column names and data quality are inconsistent. I upload a CSV or Excel file here. The system uses header rules and optional local AI to suggest which columns represent the standard shipment fields. The important safety point is that a person must review and confirm the mapping. After confirmation, the FastAPI backend validates every row. In this sample, two rows are accepted, while one duplicate shipment ID and one missing shipment ID are rejected with clear reasons. The clean data, mapping, and import report are stored in PostgreSQL, and I can view the upload history through the dashboard or API. I built the system with FastAPI, Streamlit, PostgreSQL, Docker, and Ollama.

## 19. Common interview questions and answers

### Q: Why did you choose FastAPI?

**Answer:** FastAPI is good for building typed Python APIs quickly. It validates request data, generates interactive documentation automatically, and works well for a data-processing backend.

### Q: Why did you use Streamlit instead of React?

**Answer:** The goal was a working internal operations MVP. Streamlit let me build file upload, data tables, and feedback quickly. For a production customer interface, I would consider React for more UI control.

### Q: How did you make AI safe in this project?

**Answer:** AI only suggests mappings from column names. It does not make the final import decision. The user reviews and confirms the mapping, and backend validation still checks every data row.

### Q: What data is sent to AI?

**Answer:** Only column names are sent to the local Ollama model. Spreadsheet rows are not sent for mapping suggestions.

### Q: What happens when Ollama is unavailable?

**Answer:** The app uses its header-name alias rules as a fallback, so the basic import workflow still works.

### Q: How do you handle invalid data?

**Answer:** I validate each row, save valid rows, and store rejected-row information with the row number and error message. The user can correct the source data and upload again.

### Q: Why is human confirmation needed?

**Answer:** Mapping mistakes can put information into the wrong field. Human confirmation provides accountability and avoids trusting AI output blindly.

### Q: How would you productionize this?

**Answer:** I would add authentication, tenant isolation, secure secret management, monitoring, automated tests, background jobs for large uploads, audit logs, backups, and a managed cloud database.

## 20. Keywords to know

| Term | Simple meaning |
| --- | --- |
| API | A way for two software systems to communicate. |
| Backend | Server-side code that contains processing and business logic. |
| Frontend / UI | What the user sees and interacts with. |
| REST API | A web API that uses URLs and HTTP methods such as GET and POST. |
| Endpoint | One URL/action in an API, for example `GET /health`. |
| Database | Persistent organized storage for data. |
| PostgreSQL | A relational SQL database. |
| ORM | A tool that maps Python objects to database tables; SQLAlchemy is an ORM. |
| Schema | The expected structure of data, including field names and types. |
| Column mapping | Connecting a source column to a standard internal field. |
| Validation | Checking that data follows rules before it is accepted. |
| Normalization | Converting data to one consistent format. |
| Human in the loop | A person reviews or approves an AI-assisted decision. |
| Container | A lightweight package that runs an application consistently; Docker runs containers. |
| Docker Compose | A tool for running multiple related containers from one configuration file. |
| Local model | An AI model running on the user's own computer. |
| Git | Version-control software that tracks code changes. |
| GitHub | Online hosting for Git repositories. |

---

## Final revision checklist

Before an interview, make sure you can explain:

- The customer problem in your own words.
- The complete file-to-database data flow.
- Why AI suggestions require human confirmation.
- What validation rules you implemented.
- Why you chose each major technology.
- Two limitations and two realistic future improvements.
- How to start the project locally and demonstrate it.
