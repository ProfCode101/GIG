from os import getenv

from dotenv import load_dotenv

load_dotenv()


def _flag(name: str, default: str = "false") -> bool:
    return getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str) -> list[str]:
    """Comma-separated env var -> list, e.g. CORS_ORIGINS=https://a.vercel.app,http://localhost:5173"""
    return [item.strip().rstrip("/") for item in getenv(name, "").split(",") if item.strip()]


class Settings:
    DATABASE_URL: str | None = getenv("DATABASE_URL")

    # Signs login tokens (JWT). SECRET_KEY is accepted too, because the old deploy-prep branch used that name.
    JWT_SECRET_KEY: str | None = getenv("JWT_SECRET_KEY") or getenv("SECRET_KEY") or None
    JWT_ALGORITHM: str = getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

    # Published sandbox-only credentials; live credentials are never used here.
    SHURJOPAY_USERNAME = getenv("SHURJOPAY_USERNAME", "sp_sandbox")
    SHURJOPAY_PASSWORD = getenv("SHURJOPAY_PASSWORD", "pyyk97hu&6u6")
    SHURJOPAY_PREFIX = getenv("SHURJOPAY_PREFIX", "NOK")
    PAYMENT_BACKEND_URL = getenv("PAYMENT_BACKEND_URL", "http://localhost:8000").rstrip("/")
    PAYMENT_FRONTEND_URL = getenv("PAYMENT_FRONTEND_URL", "http://localhost:5173").rstrip("/")
    # Public address of the frontend, for links in notification emails.
    FRONTEND_URL = (getenv("FRONTEND_URL") or PAYMENT_FRONTEND_URL).rstrip("/")

    CHAT_ALLOWED_ORIGINS = getenv("CHAT_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

    GEMINI_API_KEY = getenv("GEMINI_API_KEY") or None
    GEMINI_MODERATION_MODEL = getenv("GEMINI_MODERATION_MODEL", "gemini-3.5-flash-lite")

    # Email (Brevo transactional HTTP API)
    BREVO_API_KEY: str | None = getenv("BREVO_API_KEY") or None
    MAIL_FROM: str | None = getenv("MAIL_FROM") or None
    MAIL_FROM_NAME: str = getenv("MAIL_FROM_NAME", "GIG")
    # true: print emails in the server window instead of sending them (local development)
    EMAIL_DEBUG_CONSOLE: bool = _flag("EMAIL_DEBUG_CONSOLE")

    # Browser origins allowed to call the API directly (comma-separated), e.g. the Vercel frontend.
    # Empty = no CORS headers, which is right for the local Vite proxy.
    CORS_ORIGINS: list[str] = _list("CORS_ORIGINS")


settings = Settings()
