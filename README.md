# wp02-file-router

A high-performance Python + FastAPI service for file reference ingestion, content-based MIME detection, PDF page sampling, file-spoofing defense, declarative YAML rule engine routing, and decision persistence.

---

## Features

- **Reference Ingestion**: Ingests registered file references via `FileReference` model rather than accepting raw file uploads.
- **Content-Based MIME Detection**: Uses `libmagic` (`python-magic`) to sniff actual file bytes on disk for spoofing defense.
- **Metadata & PDF Sampling**: Uses `pypdf` to sample PDF pages, estimating `native_text_ratio` and `image_only_page_ratio`, page counts, encryption, and corruption flags.
- **Language Candidate Detection**: Zero-dependency stop-word heuristic identifying text sample languages.
- **Declarative YAML Rule Engine**: Evaluates configurable rules in [`rules/routing_rules.yaml`](file:///d:/WP-02/rules/routing_rules.yaml) to output one of 13 approved routes (`DOCX_NATIVE`, `DOC_LEGACY`, `XLSX_NATIVE`, `XLS_LEGACY`, `PPTX_NATIVE`, `PPT_LEGACY`, `PDF_NATIVE`, `PDF_SCANNED`, `PDF_MIXED`, `IMAGE_DOCUMENT`, `IMAGE_GENERAL`, `UNSUPPORTED`, `QUARANTINE`).
- **SQLite Decision Persistence**: Records decision history, version markers, confidence scores, and warnings for lookup and auditability.

---

## Real API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health check returning `{"status": "ok"}`. |
| `POST` | `/profile` | Accepts JSON `{"reference_id": "..."}`, sniffs content, evaluates routing rules, persists decision, and returns full profiling response. |
| `GET` | `/decisions/{reference_id}` | Retrieves the most recent persisted routing decision for a given `reference_id`. |

---

## Environment Variables

| Variable | Description | Default |
| :--- | :--- | :--- |
| `TIKA_URL` | Apache Tika Server endpoint URL | `http://tika:9998` (Docker) / `http://localhost:9998` (Local) |
| `HOST` | Server host binding address | `0.0.0.0` |
| `PORT` | Server port binding | `8000` |

---

## Running Locally

### Option 1: Docker Compose (Recommended)

Start the app container and the official Apache Tika Server dependency together:

```bash
docker-compose up --build
```

The service will be accessible at `http://localhost:8000` and Tika Server at `http://localhost:9998`.

### Option 2: Local Python Environment

1. **Install Dependencies**:
   - Linux: `sudo apt-get install libmagic1 && pip install -r requirements.txt`
   - Windows: `pip install -r requirements.txt python-magic-bin`

2. **Start Apache Tika Server**:
   ```bash
   docker run -d -p 9998:9998 --name tika-server apache/tika:latest
   ```

3. **Start FastAPI Application**:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

---

## Running Tests

Run the full pytest suite across all phases:

```bash
pytest -v
```

All 61 test cases (including unit, integration, and the 46-case acceptance corpus) run automatically.

---

## Declarative Routing Rules & Adding New Rules

Routing rules are stored in [`rules/routing_rules.yaml`](file:///d:/WP-02/rules/routing_rules.yaml).

### Adding a New Rule (Configuration-Only)

To add a new routing rule without changing Python code, append a rule object under `rules:` in [`rules/routing_rules.yaml`](file:///d:/WP-02/rules/routing_rules.yaml):

```yaml
  - id: markdown-custom-rule
    route: DOCX_NATIVE
    confidence: 0.9
    conditions:
      extensions:
        - "md"
      mime_type: "text/markdown"
```

The engine reloads the YAML definition dynamically on startup or demand.

---

## Local Persistence Note

Decision persistence uses **SQLite** (`decisions.db` in workspace root) for local development and test execution. Table schemas are created automatically on startup.
