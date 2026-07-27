# wp02-file-router

This service profiles file references already stored on disk, inspecting their byte headers, PDF structure, and language heuristics to evaluate routing rules defined in `rules/routing_rules.yaml`. Instead of accepting raw file uploads, `POST /profile` looks up a pre-registered `reference_id`, sniffs the actual file content on disk, matches it against declarative rules, persists the routing decision to SQLite (`decisions.db`), and returns the assigned route along with extracted metadata and warnings.

Known Limitation: The repository depends on an upstream service to register file references in `FileReferenceRepository`. Because that upstream component is not included in this repository, `FileReferenceRepository` uses an in-memory dictionary (`default_repository` in `app/core/repository.py`) that starts empty. There is currently no HTTP API endpoint to register file references over curl, so sending `POST /profile` to a fresh standalone server will return `404 Not Found` unless references are seeded directly in Python code or tests.

## Running Locally

### Option 1: Docker Compose

Start the application container and Apache Tika Server dependency together:

```bash
docker-compose up --build -d
```

The FastAPI application will run at `http://localhost:8000` and Tika Server at `http://localhost:9998`.

### Option 2: Local Python Environment

1. Start Apache Tika in Docker:
```bash
docker run -d -p 9998:9998 --name tika-server apache/tika:latest
```

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application with Uvicorn:
```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `TIKA_URL` | `http://tika:9998` (Docker) / `http://localhost:9998` (Local) | Endpoint URL for Apache Tika Server |
| `HOST` | `0.0.0.0` | Binding address for the server |
| `PORT` | `8000` | Port for the FastAPI application |

## Trying It Out

### Health Check

```bash
curl -s http://127.0.0.1:8000/health
```

Output:
```json
{"status":"ok"}
```

### Registering a Reference & Testing POST /profile

Because no HTTP endpoint exists for file reference registration, you must seed a `FileReference` into `default_repository` using Python before calling `POST /profile`. You can do this via an interactive Python script or `TestClient`:

```python
from fastapi.testclient import TestClient
from app.main import app
from app.core.repository import default_repository
from app.models.file_reference import FileReference

# Seed a file reference in memory
default_repository.save(
    FileReference(
        reference_id="sample-doc-001",
        storage_path="README.md",
        declared_mime_type="text/markdown",
        declared_extension="md"
    )
)

client = TestClient(app)
response = client.post("/profile", json={"reference_id": "sample-doc-001"})
print(response.json())
```

Response format from `POST /profile`:
```json
{
  "reference_id": "sample-doc-001",
  "route": "UNSUPPORTED",
  "confidence": 0.0,
  "matched_rule": "no_match",
  "route_version": "1.0.0",
  "warnings": [
    "No matching routing rule found for detected MIME type 'text/plain'."
  ],
  "profile": {
    "reference_id": "sample-doc-001",
    "detected_mime_type": "text/plain",
    "declared_mime_type": "text/markdown",
    "declared_extension": "md",
    "mismatch": false,
    "page_count": null,
    "encrypted": false,
    "corrupt": false,
    "language_candidates": ["en", "de"],
    "native_text_ratio": null,
    "image_only_page_ratio": null
  }
}
```

### Retrieving Persisted Decisions

```bash
curl -s http://127.0.0.1:8000/decisions/sample-doc-001
```

Returns the latest decision stored in SQLite (`decisions.db`).

## Supported Routes

| Route | Description |
| :--- | :--- |
| `DOCX_NATIVE` | Word OpenXML document (.docx) |
| `DOC_LEGACY` | Word binary OLE document (.doc) |
| `XLSX_NATIVE` | Excel OpenXML spreadsheet (.xlsx) |
| `XLS_LEGACY` | Excel binary OLE spreadsheet (.xls) |
| `PPTX_NATIVE` | PowerPoint OpenXML presentation (.pptx) |
| `PPT_LEGACY` | PowerPoint binary OLE presentation (.ppt) |
| `PDF_NATIVE` | PDF with high native text ratio |
| `PDF_SCANNED` | PDF with high image page ratio |
| `PDF_MIXED` | PDF containing mixed text and images |
| `IMAGE_DOCUMENT` | Multi-page image document (.tiff) |
| `IMAGE_GENERAL` | Raster image (.png, .jpeg) |
| `UNSUPPORTED` | MIME type or format not matched by rules |
| `QUARANTINE` | Corrupt, encrypted, or extension/MIME mismatch file |

## Running Tests

Run the test suite with pytest from the repository root:

```bash
python -m pytest -v
```

Current test status: 61 passed across `tests/test_acceptance.py`, `tests/test_health.py`, `tests/test_profile.py`, and `tests/test_rules.py`.

## Adding a Routing Rule

Rules are loaded from `rules/routing_rules.yaml` and evaluated in order. To add a rule, append an item under `rules:`. Here is an example from `rules/routing_rules.yaml`:

```yaml
  - id: pdf-native-high-text
    route: PDF_NATIVE
    confidence: 0.95
    conditions:
      mime_type: "application/pdf"
      native_text_ratio_min: 0.7
```

Condition fields support `mime_type`, `mime_types`, `extensions`, `corrupt`, `encrypted`, `mismatch`, `native_text_ratio_min`, `native_text_ratio_max`, `image_only_page_ratio_min`, and `image_only_page_ratio_max`.
