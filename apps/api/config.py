from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    base_dir: Path = Path(__file__).resolve().parent.parent.parent
    downloads_dir: Path = base_dir / "downloads"
    output_dir: Path = base_dir / "output"
    models_dir: Path = base_dir / "models"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:latest"
    ollama_timeout: int = 120

    whisper_model: str = "tiny"
    whisper_device: str = "cpu"

    clip_min_duration: int = 5
    clip_max_duration: int = 120
    max_clips: int = 3
    clip_num_moments: int = 3

    enable_gif: bool = False
    enable_square: bool = True
    enable_hw_accel: bool = True

    rate_limit_per_minute: int = 10
    rate_limit_per_day: int = 100

    free_quota_per_day: int = 5
    pro_quota_per_day: int = 100

    database_url: str = "sqlite+aiosqlite:///./clipai.db"

    jwt_secret: str = "change-me-to-a-random-secret-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    cors_origins: str = "http://localhost:3000"

    cleanup_max_age_days: int = 7

    base_url: str = "http://localhost:8000"

    cookies_file: str = "~/yt-cookies.txt"

    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""

    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""
    google_oauth_redirect_uri: str = ""

    webhook_timeout_sec: int = 10

    upload_dir: Path = base_dir / "uploads"
    max_upload_size_mb: int = 500

    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id: str = ""
    stripe_price_pro_monthly: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@clipai.app"
    smtp_from_name: str = "Clip AI"


settings = Settings()
