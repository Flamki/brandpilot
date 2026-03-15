from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BrandPilot API"
    app_version: str = "1.1.0"
    app_env: str = "development"
    app_port: int = 8000
    api_key: str = ""
    auth_token_secret: str = "brandpilot-auth-secret"
    auth_token_ttl_hours: int = 168

    cors_origins: str = "http://localhost:5173"

    data_dir: Path = Path("./data")
    storage_backend: str = "local"  # local | s3

    aws_region: str = "us-east-1"
    s3_bucket: str = ""
    aws_profile: str = ""

    # Agent runtime mode: mock | hybrid | live
    agent_mode: str = ""
    # Backward compatible alias, kept for older env files.
    use_mock_data: bool = True
    nova_act_max_links: int = 3

    bedrock_enabled: bool = False
    bedrock_model_id: str = "us.amazon.nova-2-lite-v1:0"
    bedrock_temperature: float = 0.2
    bedrock_max_tokens: int = 700

    sns_enabled: bool = False
    sns_topic_arn: str = ""
    sns_message_subject: str = "BrandPilot Weekly Digest"
    sns_cooldown_minutes: int = 0

    scheduler_enabled: bool = False
    scheduler_interval_minutes: int = 10080
    scheduler_function_name: str = ""

    # Optional Nova Act integration.
    nova_act_api_key: str = ""
    nova_browser_backend: str = "agentcore"  # local | agentcore
    agentcore_browser_region: str = "us-east-1"

    # OAuth integrations
    oauth_state_secret: str = "brandpilot-oauth-state-secret"
    frontend_base_url: str = "http://localhost:5173"

    google_client_id: str = ""
    google_client_secret: str = ""

    meta_client_id: str = ""
    meta_client_secret: str = ""

    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""

    x_client_id: str = ""
    x_client_secret: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_agent_mode(self) -> str:
        mode = self.agent_mode.lower().strip()
        if mode in {"mock", "hybrid", "live"}:
            return mode
        return "mock" if self.use_mock_data else "hybrid"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    if not settings.oauth_state_secret.strip():
        settings.oauth_state_secret = "brandpilot-oauth-state-secret"
    if not settings.auth_token_secret.strip():
        settings.auth_token_secret = settings.oauth_state_secret or "brandpilot-auth-secret"
    if settings.storage_backend.lower() == "local":
        settings.data_dir.mkdir(parents=True, exist_ok=True)
    return settings
