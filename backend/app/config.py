from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    INGEST_API_KEY: str = "change-me-ingest-key"
    ADMIN_TOKEN: str = "change-me-admin-token"
    DATABASE_URL: str = "sqlite:///./floodline.db"
    DASHBOARD_BASE_URL: str = "http://localhost:5173"

    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""
    TELEGRAM_SIM_ALERTS: bool = False

    REAL_NODE_ID: str = "FLOODLINE-001"
    REAL_NODE_NAME: str = "Demo Node 1"
    REAL_NODE_LAT: float = 12.9716
    REAL_NODE_LNG: float = 77.5946

    MAP_CENTER_LAT: float = 12.9716
    MAP_CENTER_LNG: float = 77.5946
    MAP_ZOOM: int = 12

    SIMULATOR_ENABLED: bool = True
    SIM_NODE_COUNT: int = 12
    SIM_SEED: int = 42

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    Z_WATCH: float = 3.0
    Z_WARN: float = 5.0
    Z_CLEAR: float = 1.5
    PERSIST_S: int = 10
    CLEAR_HOLD_S: int = 30
    SIGMA_MIN_CM: float = 0.3
    CONSTRICTION_FULL_SCALE_CM: float = 3.0
    C_WARN: float = 40.0
    C_CRIT: float = 70.0
    SPIKE_CM: float = 3.0
    EMA_ALPHA: float = 0.4
    H_CRIT_FRAC: float = 0.85
    RAPID_RISE_CM_PER_MIN: float = 2.0
    RAPID_RISE_MIN_FILL_FRAC: float = 0.5
    STALE_S: int = 10
    SENSOR_FAULT_S: int = 5
    VERIFY_WINDOW_S: int = 90
    VERIFY_HOLD_S: int = 20


settings = Settings()
