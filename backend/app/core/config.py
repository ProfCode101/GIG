from os import getenv

from dotenv import load_dotenv

load_dotenv()


def _flag(name: str, default: str = "false") -> bool:
    return getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str) -> list[str]:
    """Comma-separated env var -> list, e.g. CORS_ORIGINS=http://a.com,http://b.com"""
    return [item.strip().rstrip("/") for item in getenv(name, "").split(",") if item.strip()]


class Settings:
    DATABASE_URL: str | None = getenv("DATABASE_URL")

    # Signs login tokens (JWT). JWT_SECRET_KEY is the old name, still read so existing .env files keep working.
    SECRET_KEY: str | None = getenv("SECRET_KEY") or getenv("JWT_SECRET_KEY") or None
    JWT_ALGORITHM: str = getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

    # Email (Brevo transactional HTTP API)
    BREVO_API_KEY: str | None = getenv("BREVO_API_KEY") or None
    MAIL_FROM: str | None = getenv("MAIL_FROM") or None
    MAIL_FROM_NAME: str | None = getenv("MAIL_FROM_NAME") or None
    # true: print emails in the server window instead of sending them (local development)
    EMAIL_DEBUG_CONSOLE: bool = _flag("EMAIL_DEBUG_CONSOLE")


    # Browser origins allowed to call the API (comma-separated). Empty = no CORS headers.
    CORS_ORIGINS: list[str] = _list("CORS_ORIGINS")
    # Public address of the frontend, for links the backend builds (e.g. in emails).
    FRONTEND_URL: str | None = (getenv("FRONTEND_URL") or "").rstrip("/") or None

settings = Settings()
