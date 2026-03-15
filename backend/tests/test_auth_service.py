from pathlib import Path

from app.config import Settings
from app.services.auth import AuthService


def test_register_and_login_roundtrip(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        storage_backend="local",
        auth_token_secret="test-secret",
        auth_token_ttl_hours=24,
    )
    auth = AuthService(settings=settings)

    session = auth.register("owner@example.com", "Password123!", "Owner")
    assert session.user.email == "owner@example.com"
    assert session.access_token

    me = auth.authenticate_token(session.access_token)
    assert me.user_id == session.user.user_id

    login_session = auth.login("owner@example.com", "Password123!")
    assert login_session.user.user_id == session.user.user_id


def test_register_duplicate_email_fails(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        storage_backend="local",
        auth_token_secret="test-secret",
    )
    auth = AuthService(settings=settings)
    auth.register("owner@example.com", "Password123!")

    try:
        auth.register("owner@example.com", "Password123!")
        assert False, "Expected duplicate registration to fail"
    except RuntimeError as exc:
        assert "already registered" in str(exc)
