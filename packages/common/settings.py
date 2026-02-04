from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://market:market@localhost:5432/market_radar"

    kalshi_limit: int = 100
    polymarket_limit: int = 200
    poll_seconds: int = 60
    kalshi_orderbook_top_n: int = 25

    log_level: str = "INFO"

settings = Settings()
