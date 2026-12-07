import os
from typing import Optional, List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    PROJECT_NAME: str = "Animal Rescue Alert API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"

    DATABASE_URL: str = "sqlite:///./app.db"
    SECRET_KEY: str = "super_secure_animal_rescue_secret_key_2026_antigravity"
    DEMO_ADMIN_PASSWORD: Optional[str] = None
    FRONTEND_DIST_DIR: Optional[str] = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    UPLOADS_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
    ROBOFLOW_API_KEY: Optional[str] = None
    GOOGLE_MAPS_API_KEY: Optional[str] = None

    # SMTP / Email Alert Configuration
    MAIL_USERNAME: Optional[str] = ""
    MAIL_PASSWORD: Optional[str] = ""
    MAIL_FROM: str = "alerts@animalrescue.org"
    MAIL_SERVER: Optional[str] = ""
    MAIL_PORT: int = 587
    MAIL_FROM_NAME: str = "Animal Rescue Alert System"
    MAIL_STARTTLS: bool = True
    MAIL_SSL_TLS: bool = False
    USE_CREDENTIALS: bool = True
    VALIDATE_CERTS: bool = True

    # Comma-separated list of rescue team dispatch emails receiving new incident alerts
    RESCUE_TEAM_ALERT_EMAILS: str = "rescue-team@animalrescue.org"

    # Frontend / Rescue Command Center Dashboard URL
    FRONTEND_URL: str = "http://localhost:5173"

    # SMS Gateway Configuration (Twilio REST API)
    SMS_PROVIDER: str = "twilio"
    TWILIO_ACCOUNT_SID: Optional[str] = ""
    TWILIO_AUTH_TOKEN: Optional[str] = ""
    TWILIO_FROM_NUMBER: Optional[str] = ""
    SMS_DEFAULT_COUNTRY_CODE: str = "+91"
    RESCUE_DISPATCH_RADIUS_KM: float = 75.0

    @property
    def is_sms_configured(self) -> bool:
        """Returns True if Twilio SMS credentials and sender number are configured."""
        return bool(
            self.TWILIO_ACCOUNT_SID
            and self.TWILIO_AUTH_TOKEN
            and self.TWILIO_FROM_NUMBER
        )

    @property
    def is_smtp_configured(self) -> bool:
        """Returns True if the required SMTP configuration parameters are present."""
        if not self.MAIL_SERVER:
            return False
        if self.USE_CREDENTIALS and (not self.MAIL_USERNAME or not self.MAIL_PASSWORD):
            return False
        return True

    @property
    def rescue_team_email_list(self) -> List[str]:
        """Returns parsed list of rescue team email addresses."""
        if not self.RESCUE_TEAM_ALERT_EMAILS:
            return []
        return [e.strip() for e in self.RESCUE_TEAM_ALERT_EMAILS.split(",") if e.strip()]

    def __getattr__(self, item: str):
        """Allow fallback case-insensitive access to fields."""
        upper_item = item.upper()
        if hasattr(self, upper_item):
            return getattr(self, upper_item)
        lower_item = item.lower()
        if hasattr(self, lower_item):
            return getattr(self, lower_item)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{item}'")


settings = Settings()


