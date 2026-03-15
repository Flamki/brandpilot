from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from app.config import Settings
from app.services.oauth_integrations import OAuthIntegrationService
from app.services.storage import LocalStorage


def test_list_integrations_returns_supported_providers(tmp_path: Path):
    settings = Settings(data_dir=tmp_path)
    storage = LocalStorage(data_dir=tmp_path)
    service = OAuthIntegrationService(settings=settings, storage=storage)

    items = service.list_integrations()
    providers = {item["provider"] for item in items}

    assert providers == {"google", "meta", "linkedin", "x"}
    assert all(item["configured"] is False for item in items)


def test_build_authorization_url_requires_provider_credentials(tmp_path: Path):
    settings = Settings(data_dir=tmp_path)
    storage = LocalStorage(data_dir=tmp_path)
    service = OAuthIntegrationService(settings=settings, storage=storage)

    with pytest.raises(RuntimeError):
        service.build_authorization_url(
            provider_key="google",
            callback_url="http://localhost:8000/callback",
            frontend_redirect="http://localhost:5173",
        )


def test_disconnect_unknown_provider_raises(tmp_path: Path):
    settings = Settings(data_dir=tmp_path)
    storage = LocalStorage(data_dir=tmp_path)
    service = OAuthIntegrationService(settings=settings, storage=storage)

    with pytest.raises(ValueError):
        service.disconnect("unknown")


def test_oauth_state_carries_user_context(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        google_client_id="test-google-client",
        google_client_secret="test-google-secret",
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = OAuthIntegrationService(settings=settings, storage=storage)

    url = service.build_authorization_url(
        provider_key="google",
        callback_url="http://localhost:8000/callback",
        frontend_redirect="http://localhost:5173",
        user_id="usr_123",
    )
    params = parse_qs(urlparse(url).query)
    state = params["state"][0]
    payload = service.extract_state_payload(state)

    assert payload["provider"] == "google"
    assert payload["user_id"] == "usr_123"
