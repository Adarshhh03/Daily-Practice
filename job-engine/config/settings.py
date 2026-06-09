import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Database
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR}/database/job_engine.db")
POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://jobengine:jobengine@localhost:5432/jobengine")

# Redis
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Security
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-in-production-use-long-random-string")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")

# Email
EMAIL_HOST = os.getenv("EMAIL_HOST", "imap.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "993"))
EMAIL_USER = os.getenv("EMAIL_USER", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "true").lower() == "true"

# Scheduler
JOB_SEARCH_INTERVAL_MINUTES = int(os.getenv("JOB_SEARCH_INTERVAL_MINUTES", "30"))
EMAIL_CHECK_INTERVAL_MINUTES = int(os.getenv("EMAIL_CHECK_INTERVAL_MINUTES", "15"))

# Scoring thresholds
MIN_MATCH_SCORE = float(os.getenv("MIN_MATCH_SCORE", "0.60"))
MIN_SKILL_COVERAGE = float(os.getenv("MIN_SKILL_COVERAGE", "0.50"))
AUTO_APPLY_MIN_SCORE = float(os.getenv("AUTO_APPLY_MIN_SCORE", "0.80"))

# Scoring weights
SKILL_WEIGHT = float(os.getenv("SKILL_WEIGHT", "0.40"))
EXPERIENCE_WEIGHT = float(os.getenv("EXPERIENCE_WEIGHT", "0.30"))
PROJECT_WEIGHT = float(os.getenv("PROJECT_WEIGHT", "0.20"))
LOCATION_WEIGHT = float(os.getenv("LOCATION_WEIGHT", "0.10"))

# Job search
MAX_JOBS_PER_SOURCE = int(os.getenv("MAX_JOBS_PER_SOURCE", "50"))
JOB_STALENESS_DAYS = int(os.getenv("JOB_STALENESS_DAYS", "30"))

# Paths
RESUME_DIR = BASE_DIR / "data" / "resumes"
GENERATED_RESUME_DIR = BASE_DIR / "data" / "generated_resumes"
COVER_LETTER_DIR = BASE_DIR / "data" / "cover_letters"
LOGS_DIR = BASE_DIR / "logs"

# Automation
HEADLESS_BROWSER = os.getenv("HEADLESS_BROWSER", "true").lower() == "true"
BROWSER_TIMEOUT_MS = int(os.getenv("BROWSER_TIMEOUT_MS", "30000"))
MAX_APPLICATION_ATTEMPTS = int(os.getenv("MAX_APPLICATION_ATTEMPTS", "3"))

# NLP model
SPACY_MODEL = os.getenv("SPACY_MODEL", "en_core_web_sm")
SENTENCE_TRANSFORMER_MODEL = os.getenv("SENTENCE_TRANSFORMER_MODEL", "all-MiniLM-L6-v2")

# API
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")

# Create directories
for d in [RESUME_DIR, GENERATED_RESUME_DIR, COVER_LETTER_DIR, LOGS_DIR]:
    d.mkdir(parents=True, exist_ok=True)
