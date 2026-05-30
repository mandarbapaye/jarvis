from __future__ import annotations

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    db_path: str
    public_base_url: str
    twilio_auth_token: str
    twilio_account_sid: str
    twilio_from_number: str
    meta_whatsapp_verify_token: str
    meta_whatsapp_access_token: str
    meta_whatsapp_phone_number_id: str
    home_location: str


def load_settings() -> Settings:
    return Settings(
        host=os.environ.get("JARVIS_HOST", "127.0.0.1"),
        port=int(os.environ.get("JARVIS_PORT", "8787")),
        db_path=os.environ.get("JARVIS_DB_PATH", "data/jarvis.sqlite3"),
        public_base_url=os.environ.get("JARVIS_PUBLIC_BASE_URL", ""),
        twilio_auth_token=os.environ.get("TWILIO_AUTH_TOKEN", ""),
        twilio_account_sid=os.environ.get("TWILIO_ACCOUNT_SID", ""),
        twilio_from_number=os.environ.get("TWILIO_FROM_NUMBER", ""),
        meta_whatsapp_verify_token=os.environ.get(
            "META_WHATSAPP_VERIFY_TOKEN", ""
        ),
        meta_whatsapp_access_token=os.environ.get(
            "META_WHATSAPP_ACCESS_TOKEN", ""
        ),
        meta_whatsapp_phone_number_id=os.environ.get(
            "META_WHATSAPP_PHONE_NUMBER_ID", ""
        ),
        home_location=os.environ.get("JARVIS_HOME_LOCATION", ""),
    )
