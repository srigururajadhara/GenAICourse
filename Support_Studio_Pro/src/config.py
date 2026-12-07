import os
from pathlib import Path

# Set telemetry & LiteLLM env flags BEFORE crewai is imported anywhere
# Prevents CrewAI 1.6.1 OpenTelemetry/signal stalls in Streamlit worker threads
os.environ.setdefault("CREWAI_TELEMETRY_OPT_OUT", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("DO_NOT_TRACK", "1")
os.environ.setdefault("LITELLM_LOG", "ERROR")

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*args, **kwargs):
        return False

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

DATA_DIR = PROJECT_ROOT / "data"
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
if OPENAI_API_KEY:
    os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "openai/gpt-4o-mini").strip() or "openai/gpt-4o-mini"

PROMO_CODES = {
    "WELCOME10": {"discount_pct": 10.0, "min_subtotal": 0.0, "label": "10% off any order"},
    "STUDIO15": {"discount_pct": 15.0, "min_subtotal": 2000.0, "label": "15% off orders ₹2,000+"},
}


def has_live_openai_key() -> bool:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        return False
    placeholders = {"your_openai_api_key", "sk-placeholder", "changeme", "none"}
    return key.lower() not in placeholders and len(key) >= 12


def get_smtp_config() -> dict:
    return {
        "host": os.getenv("SMTP_HOST", "smtp.gmail.com").strip(),
        "port": int(os.getenv("SMTP_PORT", "587").strip() or 587),
        "username": os.getenv("SMTP_USERNAME", "").strip(),
        "password": os.getenv("SMTP_PASSWORD", "").strip(),
        "support_email": os.getenv("SUPPORT_EMAIL", "").strip(),
    }


def has_smtp_config() -> bool:
    cfg = get_smtp_config()
    placeholders = {"your_support_email@gmail.com", "your_google_app_password", "your_support_team_email@gmail.com"}
    return all(cfg[k] and cfg[k] not in placeholders for k in ("host", "username", "password", "support_email"))
