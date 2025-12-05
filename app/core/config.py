from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    FETCH_INTERVAL_SECONDS: int
    ON_MAIN_URL: str
    ON_MAIN_ALT_URL: str

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


Config = Settings()