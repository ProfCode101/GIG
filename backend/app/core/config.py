from os import getenv

from dotenv import load_dotenv

load_dotenv()


class Settings:
    DATABASE_URL: str | None = getenv("DATABASE_URL")


settings = Settings()
