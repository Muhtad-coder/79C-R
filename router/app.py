"""FastAPI: a JSON API plus the static React dashboard.

The interface is a record of routing decisions and a means of collecting
corrections. It is deliberately minimal; the research is the experiments.
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, db
from .pipeline import run_once

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"

app = FastAPI(title="Mail router")


@app.on_event("startup")
def _startup():
    db.init()


# ---------------------------------------------------------------- API

@app.get("/api/state")
def state(status: str = ""):
    """Everything the dashboard needs in one request."""
    return {
        "rows": db.recent(status=status or None),
        "stats": db.stats(),
        "departments": config.DEPARTMENTS,
        "threshold": config.CONFIDENCE_THRESHOLD,
        "classifier": config.CLASSIFIER,
    }


@app.post("/api/check")
def check():
    """Poll the mailbox once and route whatever is unread."""
    try:
        return {"ok": True, **run_once()}
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


class Trial(BaseModel):
    subject: str = ""
    body: str = ""


@app.post("/api/classify")
def classify_text(t: Trial):
    """Classify pasted text without touching the mailbox.

    Useful before Gmail is configured, and faster than sending real mail when
    demonstrating the system.
    """
    from .classifier import classify as _classify

    text = f"{t.subject}\n\n{t.body}".strip()
    if not text:
        return {"ok": False, "error": "Paste a message first."}
    department, confidence = _classify(text)
    above = confidence >= config.CONFIDENCE_THRESHOLD
    return {
        "ok": True,
        "department": department,
        "confidence": confidence,
        "routed": above,
        "target": config.ROUTES.get(department, "") if above else "",
    }


class Correction(BaseModel):
    message_id: int
    department: str


@app.post("/api/correct")
def correct(c: Correction):
    db.correct(c.message_id, c.department)
    return {"ok": True}


# ---------------------------------------------------------------- static

app.mount("/assets", StaticFiles(directory=str(STATIC)), name="assets")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
