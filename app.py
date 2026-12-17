"""PDF report generator - FlyRank BE-08 (W4 A8)."""
from fastapi import FastAPI

app = FastAPI(title="Bookstore PDF reports", version="1.0")


@app.get("/health")
def health():
    return {"status": "ok"}
