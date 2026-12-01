from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", override=False)

class Settings:
    app_name = "SupportAI"
    environment = os.getenv("APP_ENV", "development")
    database_url = os.getenv("DATABASE_URL", "postgresql+psycopg://supportai:supportai@localhost:5432/supportai")
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    embedding_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    ai_provider = os.getenv("AI_PROVIDER", "openai" if os.getenv("OPENAI_API_KEY") else "mock")
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333").rstrip("/")
    qdrant_collection = os.getenv("QDRANT_COLLECTION", "supportai_knowledge")
    qdrant_api_key = os.getenv("QDRANT_API_KEY", "")
    confidence_threshold = float(os.getenv("AI_CONFIDENCE_THRESHOLD", "0.70"))
    max_agent_iterations = int(os.getenv("MAX_AGENT_ITERATIONS", "5"))
    default_top_k = int(os.getenv("DEFAULT_TOP_K", "5"))
    session_ttl_hours = int(os.getenv("SESSION_TTL_HOURS", "12"))
    cookie_secure = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    admin_email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "")
    admin_password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    upload_dir = Path(os.getenv("UPLOAD_DIR", str(ROOT / "backend" / "uploads")))
    max_upload_bytes = int(os.getenv("MAX_UPLOAD_BYTES", str(15 * 1024 * 1024)))

@lru_cache
def get_settings():
    return Settings()

settings = get_settings()
if settings.ai_provider=="openai" and not settings.openai_api_key:
    settings.ai_provider="mock"
if settings.ai_provider not in {"mock","openai"}:
    raise RuntimeError("AI_PROVIDER must be 'mock' or 'openai'")
