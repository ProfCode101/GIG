from os import getenv

from dotenv import load_dotenv

load_dotenv()


def _flag(name: str, default: str = "false") -> bool:
    return getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    DATABASE_URL: str | None = getenv("DATABASE_URL")

    JWT_SECRET_KEY: str | None = getenv("JWT_SECRET_KEY") #login tokens(jwt)
    JWT_ALGORITHM: str = getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

    # Email (Brevo transactional HTTP API)
    BREVO_API_KEY: str | None = getenv("BREVO_API_KEY") or None
    MAIL_FROM: str | None = getenv("MAIL_FROM") or None
    MAIL_FROM_NAME: str = getenv("MAIL_FROM_NAME", "GIG")
    # true: print emails in the server window instead of sending them (local development)
    EMAIL_DEBUG_CONSOLE: bool = _flag("EMAIL_DEBUG_CONSOLE")

settings = Settings()
