import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    APP_NAME: str = "NEXORA AI"
    APP_VERSION: str = "1.0.0"
    ENV: str = os.getenv("NEXORA_ENV", "development")
    HOST: str = os.getenv("NEXORA_HOST", "0.0.0.0")
    PORT: int = int(os.getenv("NEXORA_PORT", "8000"))
    SECRET_KEY: str = os.getenv("NEXORA_SECRET_KEY", "nexora-dev-secret-change-me-in-production")
    CORS_ORIGINS: list[str] = [
        o.strip() for o in os.getenv("NEXORA_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()
    ]

    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'nexora.db').as_posix()}")
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    REPORTS_DIR: Path = BASE_DIR / "generated_reports"

    ENABLE_DEMO_DATA: bool = os.getenv("ENABLE_DEMO_DATA", "true").lower() == "true"
    STRICT_READ_ONLY: bool = True  # Always enforced at platform level

    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "auto").lower()
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN", "")
    PROMETHEUS_URL: str = os.getenv("PROMETHEUS_URL", "")
    OPENTELEMETRY_ENDPOINT: str = os.getenv("OPENTELEMETRY_ENDPOINT", "")
    ELASTICSEARCH_URL: str = os.getenv("ELASTICSEARCH_URL", "")
    ELASTICSEARCH_API_KEY: str = os.getenv("ELASTICSEARCH_API_KEY", "")
    SONARQUBE_URL: str = os.getenv("SONARQUBE_URL", "")
    SONARQUBE_TOKEN: str = os.getenv("SONARQUBE_TOKEN", "")
    SEMGREP_APP_TOKEN: str = os.getenv("SEMGREP_APP_TOKEN", "")
    TRIVY_SERVER_URL: str = os.getenv("TRIVY_SERVER_URL", "")
    OWASP_ZAP_URL: str = os.getenv("OWASP_ZAP_URL", "")
    OWASP_ZAP_API_KEY: str = os.getenv("OWASP_ZAP_API_KEY", "")


settings = Settings()
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
