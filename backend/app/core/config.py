from os import getenv

from dotenv import load_dotenv

load_dotenv()


class Settings:
    DATABASE_URL: str | None = getenv("DATABASE_URL")

    JWT_SECRET_KEY: str | None = getenv("JWT_SECRET_KEY") #login tokens(jwt)
    JWT_ALGORITHM: str = getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

settings = Settings()
