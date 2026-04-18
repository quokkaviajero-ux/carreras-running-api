from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # Supabase
    supabase_url: str = Field(..., env="SUPABASE_URL")
    supabase_key: str = Field(..., env="SUPABASE_KEY")

    # App
    environment: str = Field("development", env="ENVIRONMENT")
    log_level: str = Field("INFO", env="LOG_LEVEL")
    api_port: int = Field(8000, env="API_PORT")

    # Scraping
    scraper_delay_min: float = Field(2.0, env="SCRAPER_DELAY_MIN")
    scraper_delay_max: float = Field(3.0, env="SCRAPER_DELAY_MAX")
    scraper_max_retries: int = Field(3, env="SCRAPER_MAX_RETRIES")
    scraper_timeout: int = Field(30, env="SCRAPER_TIMEOUT")
    scraper_batch_size: int = Field(100, env="SCRAPER_BATCH_SIZE")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
