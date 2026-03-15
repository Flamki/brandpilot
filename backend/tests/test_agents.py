from app.models import OnboardingConfig, Persona
from app.services.agents import run_all_agents


def _config() -> OnboardingConfig:
    return OnboardingConfig(
        business_name="Acme Co",
        brand_name="Acme",
        industry="retail",
        location="New York",
        target_persona=Persona.SMB,
        competitor_urls=["https://example.com"],
        tracking_keywords=["acme"],
        notification_email="owner@acme.com",
    )


def test_run_all_agents_mock_mode_returns_metadata():
    output, metadata = run_all_agents(_config(), mode="mock")

    assert len(output.review_guardian) > 0
    assert metadata["mode"] == "mock"
    assert "competitor_scout" in metadata["tasks"]
    assert metadata["tasks"]["review_guardian"]["source"] == "mock"
