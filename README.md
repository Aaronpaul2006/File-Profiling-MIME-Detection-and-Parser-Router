# wp02-file-router

A Python + FastAPI service for content detection, profiling, and rule-based file routing.

## Running Locally

To start the service and its dependencies (including Apache Tika) locally using Docker Compose:

```bash
docker-compose up --build
```

The service will be accessible at `http://localhost:8000`.

## Running Tests

To run the test suite:

```bash
pytest
```
