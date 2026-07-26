from fastapi import FastAPI
from app.api import profile_router

app = FastAPI(title="wp02-file-router")

app.include_router(profile_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
