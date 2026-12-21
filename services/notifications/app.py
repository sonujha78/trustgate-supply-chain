import os

from fastapi import FastAPI

NAME = os.getenv("SERVICE_NAME", "unknown")
app = FastAPI(title=NAME)


@app.get("/health")
def health():
    return {"service": NAME, "status": "ok"}
