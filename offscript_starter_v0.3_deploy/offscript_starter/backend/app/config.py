from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_env: str = "development"
    app_secret: str = "development-only-change-me"
    database_url: str = "sqlite:///./offscript.db"  # use the postgresql+psycopg URL from .env in real use
    anthropic_api_key: str | None = None
    claude_model: str | None = None
    whatsapp_access_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_business_account_id: str | None = None
    whatsapp_app_secret: str | None = None
    whatsapp_verify_token: str | None = None
    whatsapp_graph_version: str = "v21.0"  # check Meta docs for the current version
    staff_whatsapp_number: str = "918829829440"  # receives escalation alerts (country code, no +)
    guest_form_url: str = "https://forms.gle/MX7z3szqySr3RNi5A"
    channel_manager_name: str | None = None
    channel_manager_base_url: str | None = None
    channel_manager_api_key: str | None = None

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

settings = Settings()
