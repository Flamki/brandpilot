from app.models import AgentOutput, MentionSignal, OnboardingConfig, OpportunitySignal, Persona, ReviewSignal
from app.services.digest import generate_digest


def test_generate_digest_builds_priorities_and_risks():
    config = OnboardingConfig(
        business_name="Acme Co",
        brand_name="Acme",
        industry="retail",
        location="New York",
        target_persona=Persona.SMB,
        competitor_urls=["https://example.com"],
        tracking_keywords=["acme"],
        notification_email="owner@acme.com",
    )
    output = AgentOutput(
        review_guardian=[
            ReviewSignal(
                reviewer="Pat",
                rating=2,
                text="Slow response",
                date="2026-03-11",
                reply_suggestion="We are improving",
            )
        ],
        mention_tracker=[
            MentionSignal(
                source="Blog",
                title="Complaint post",
                sentiment="negative",
                engagement="high",
                detected_at="2026-03-12T00:00:00Z",
            )
        ],
        opportunity_hunter=[
            OpportunitySignal(
                platform="Portal",
                title="Growth Grant",
                summary="desc",
                value="$5,000",
                deadline="2026-04-01",
                action_label="Apply",
            )
        ],
    )

    digest = generate_digest(config, output)

    assert "verified signals" in digest.headline
    assert "ARC" not in digest.headline
    assert any("Owner:" in item for item in digest.priorities)
    assert any("negative" in item.lower() for item in digest.risk_alerts)
    assert any("Activation play" in item for item in digest.opportunities)
