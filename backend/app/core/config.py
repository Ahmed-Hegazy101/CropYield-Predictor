from pathlib import Path
import os

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Load .env from the project root when running locally. Real environment
# variables (Docker --env-file, hosting platform settings) take priority
# because load_dotenv does not override variables that are already set.
load_dotenv(PROJECT_ROOT / ".env")

MODEL_PATH = PROJECT_ROOT / "notebooks" / "artifacts" / "crop_yield_model.joblib"
REGION_DEFAULTS_PATH = PROJECT_ROOT / "notebooks" / "artifacts" / "region_defaults.csv"
HISTORY_LOOKUP_PATH = PROJECT_ROOT / "notebooks" / "artifacts" / "history_lookup.csv"
YIELD_BENCHMARK_LOOKUP_PATH = PROJECT_ROOT / "notebooks" / "artifacts" / "yield_benchmark_lookup.csv"

MODEL_METRICS_PATH = PROJECT_ROOT / "notebooks" / "artifacts" / "model_metrics.json"
DATASET_PATH = PROJECT_ROOT / "notebooks" / "data" / "crop_yield_dataset.csv"
FRONTEND_PATH = PROJECT_ROOT / "frontend"

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
DATABASE_PATH = Path(
    os.getenv("CROPYIELD_DATABASE_PATH", PROJECT_ROOT / "backend" / "crop_yield.sqlite3")
)

SESSION_TTL_HOURS = int(os.getenv("SESSION_TTL_HOURS", "168"))
VERIFICATION_TTL_MINUTES = int(os.getenv("VERIFICATION_TTL_MINUTES", "15"))
VERIFICATION_RESEND_SECONDS = int(os.getenv("VERIFICATION_RESEND_SECONDS", "60"))
VERIFICATION_MAX_ATTEMPTS = int(os.getenv("VERIFICATION_MAX_ATTEMPTS", "5"))

APP_SECRET = os.getenv(
    "APP_SECRET",
    "development-only-secret-change-before-deployment"
)

SESSION_COOKIE_NAME = "crop_session"

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
SMTP_SENDER = os.getenv("SMTP_SENDER")
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "false").lower() == "true"