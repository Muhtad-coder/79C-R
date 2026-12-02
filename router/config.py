"""Configuration, loaded from .env beside the project root."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(filename=".env"):
    path = ROOT / filename
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


load_env()

GMAIL_ADDRESS      = os.environ.get("GMAIL_ADDRESS", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")
IMAP_HOST          = os.environ.get("IMAP_HOST", "imap.gmail.com")
SMTP_HOST          = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT          = int(os.environ.get("SMTP_PORT", "587"))

CLASSIFIER = os.environ.get("CLASSIFIER", "classical")
MODEL_PATH = ROOT / os.environ.get("MODEL_PATH", "models/classical.joblib")
BERT_PATH  = ROOT / os.environ.get("BERT_PATH", "models/bert")
DB_PATH    = ROOT / os.environ.get("DB_PATH", "router.db")

CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", "0.70"))

DEPARTMENTS = ["Human Resources", "Finance", "Sales", "Technical Support", "Legal"]

def _env_key(dept):
    return "DEPT_" + dept.upper().replace(" ", "_")

ROUTES = {d: os.environ.get(_env_key(d), "") for d in DEPARTMENTS}
