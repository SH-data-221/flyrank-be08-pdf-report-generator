"""PDF report generator API - FlyRank BE-08 (W4 A8).

POST /reports            -> runs query -> render -> store inside the request, returns the file link
GET  /reports/{id}       -> the report record (JSON, never the bytes)
GET  /reports/{id}/file  -> the PDF itself, served from disk
Run:  python seed.py  &&  uvicorn app:app --port 8000
"""
import threading
from datetime import date, datetime
from typing import Optional
from pathlib import Path

from fastapi import Body, FastAPI
from fastapi.responses import FileResponse, JSONResponse

from report import render_pdf
from seed import connect

REPORTS_DIR = Path(__file__).parent / "reports"

# One generation at a time: a double-click that arrives mid-render waits, then reuses the same report.
GENERATE_LOCK = threading.Lock()

app = FastAPI(title="Bookstore PDF reports", version="1.0")


def as_json(row) -> dict:
    return {"id": row["id"], "path": row["path"], "created_at": row["created_at"], "file": f"/reports/{row['id']}/file"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reports", status_code=201)
def create_report(body: Optional[dict] = Body(default=None)):
    """Idempotent per day: a second request today returns today's report (200) instead of a new file.
    Send {"force": true} to generate a fresh one anyway."""
    force = bool((body or {}).get("force"))
    with GENERATE_LOCK:
        return _create_report(force)


def _create_report(force: bool):
    with connect() as conn:
        if not force:
            existing = conn.execute(
                "SELECT * FROM reports WHERE path != '' AND created_at LIKE ? ORDER BY id DESC LIMIT 1",
                (f"{date.today().isoformat()}%",),
            ).fetchone()
            if existing:
                return JSONResponse(status_code=200, content={"id": existing["id"], "file": f"/reports/{existing['id']}/file", "reused": True})
        cur = conn.execute("INSERT INTO reports (path, created_at) VALUES ('', ?)", (datetime.now().isoformat(timespec="seconds"),))
        report_id = cur.lastrowid
    path = REPORTS_DIR / f"{report_id}.pdf"
    render_pdf(path)  # the slow part: a few seconds inside the request
    with connect() as conn:
        conn.execute("UPDATE reports SET path = ? WHERE id = ?", (str(path.relative_to(REPORTS_DIR.parent)), report_id))
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    return {"id": row["id"], "file": f"/reports/{row['id']}/file"}


@app.get("/reports/{report_id}")
def get_report(report_id: int):
    with connect() as conn:
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        return JSONResponse(status_code=404, content={"error": f"Report {report_id} not found"})
    return as_json(row)


@app.get("/reports/{report_id}/file")
def get_report_file(report_id: int):
    with connect() as conn:
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if row is None or not row["path"] or not (REPORTS_DIR.parent / row["path"]).exists():
        return JSONResponse(status_code=404, content={"error": f"Report {report_id} not found"})
    return FileResponse(REPORTS_DIR.parent / row["path"], media_type="application/pdf", filename=f"bookstore-report-{report_id}.pdf")
