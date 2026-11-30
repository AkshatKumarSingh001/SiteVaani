"""FastAPI entrypoint serving SiteVaani REST API and static mobile-first frontend."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import database as db
from app.models import EditEntryRequest, EditWorkerRequest, VoiceRequest, VoiceResponse
from app.parser import get_engine_info, process_voice_command

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema and pre-seed demo data on startup."""
    db.init_db()
    yield


app = FastAPI(title="SiteVaani", version="1.0.0", lifespan=lifespan)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    """Serve the mobile-first web app from root."""
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found")
    return FileResponse(str(index_file))


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    """Health endpoint for container readiness checks."""
    return {"status": "ok", **get_engine_info()}


@app.get("/api/bootstrap")
def bootstrap_state(site_id: Optional[int] = Query(default=None)) -> dict[str, Any]:
    """Return initial sites, active site data, engine mode, Today feed, Workers, and Stock."""
    db.init_db()
    sites = db.get_sites()
    active_site = db.get_site_by_id(site_id)
    sid = active_site["id"]
    return {
        "engine": get_engine_info(),
        "sites": sites,
        "active_site": active_site,
        "today": db.get_today_entries(sid),
        "workers_summary": db.get_weekly_workers_summary(sid),
        "stock": db.get_stock_summary(sid),
    }


@app.get("/api/sites")
def list_sites() -> list[dict[str, Any]]:
    db.init_db()
    return db.get_sites()


@app.get("/api/today")
def get_today(site_id: Optional[int] = Query(default=None)) -> dict[str, Any]:
    db.init_db()
    active_site = db.get_site_by_id(site_id)
    return db.get_today_entries(active_site["id"])


@app.get("/api/workers")
def get_workers_summary(site_id: Optional[int] = Query(default=None)) -> dict[str, Any]:
    db.init_db()
    active_site = db.get_site_by_id(site_id)
    return db.get_weekly_workers_summary(active_site["id"])


@app.get("/api/stock")
def get_stock(site_id: Optional[int] = Query(default=None)) -> dict[str, Any]:
    db.init_db()
    active_site = db.get_site_by_id(site_id)
    return db.get_stock_summary(active_site["id"])


@app.post("/api/voice", response_model=VoiceResponse)
def handle_voice(req: VoiceRequest) -> VoiceResponse:
    """Process a Hinglish transcript through the stateful NLU engine and persist updates."""
    result = process_voice_command(
        transcript=req.transcript,
        active_site_id=req.active_site_id,
        session_id=req.session_id,
    )
    return VoiceResponse(**result)


@app.patch("/api/entries/{entry_type}/{entry_id}")
def edit_single_entry(entry_type: str, entry_id: int, req: EditEntryRequest) -> dict[str, Any]:
    """Edit an individual Today feed card (attendance, kharchi, or materials)."""
    if entry_type not in {"attendance", "kharchi", "materials"}:
        raise HTTPException(status_code=400, detail="Invalid entry type")
    updated = db.update_entry(
        entry_type,
        entry_id,
        days=req.days,
        headcount=req.headcount,
        daily_rate=req.daily_rate,
        amount=req.amount,
        quantity=req.quantity,
        unit=req.unit,
        material_name=req.material_name,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Entry not found or already undone")
    return {"status": "updated", "entry_type": entry_type, "entry": updated}


@app.patch("/api/workers/{worker_id}")
def edit_worker_rate(worker_id: int, req: EditWorkerRequest) -> dict[str, Any]:
    """Edit a worker's daily wage rate."""
    updated = db.update_worker_rate(worker_id, req.daily_rate)
    if not updated:
        raise HTTPException(status_code=404, detail="Worker not found")
    return {"status": "updated", "worker": updated}


@app.post("/api/undo/{entry_type}/{entry_id}")
def undo_single_entry(entry_type: str, entry_id: int) -> dict[str, Any]:
    """One-tap undo for an individual Today feed card."""
    if entry_type not in {"attendance", "kharchi", "materials"}:
        raise HTTPException(status_code=400, detail="Invalid entry type")
    ok = db.undo_entry(entry_type, entry_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Entry not found or already undone")
    return {"status": "undone", "entry_type": entry_type, "entry_id": entry_id}
