from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    BOT_TOKEN: str
    SUPERADMIN_ID: int

    # DB: Railway da PostgreSQL, local da SQLite
    DATABASE_URL: str = "sqlite+aiosqlite:///./secret_santa.db"

    # Redis: ixtiyoriy
    REDIS_URL: str = ""


settings = Settings()
