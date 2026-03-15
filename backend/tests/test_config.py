from app.config import Settings


def test_resolved_agent_mode_uses_legacy_flag_when_mode_missing():
    settings = Settings(agent_mode="", use_mock_data=False)
    assert settings.resolved_agent_mode == "hybrid"


def test_resolved_agent_mode_prefers_explicit_mode():
    settings = Settings(agent_mode="live", use_mock_data=True)
    assert settings.resolved_agent_mode == "live"


def test_default_bedrock_model_is_nova_2_lite():
    settings = Settings()
    assert settings.bedrock_model_id == "us.amazon.nova-2-lite-v1:0"
