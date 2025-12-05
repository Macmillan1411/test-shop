from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # SQLite configuration
    DATABASE_URL: str = "sqlite+aiosqlite:///./shop.db"
    
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


Config = Settings()