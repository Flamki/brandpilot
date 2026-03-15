from datetime import datetime, timezone

from app.models import (
    AgentOutput,
    CompetitorSignal,
    Digest,
    OpportunitySignal,
    ReviewSignal,
    TimelineItem,
    TimelinePayload,
    TimelinePriority,
    TimelineStatus,
)
from app.services.strategy import generate_timeline_items, merge_timeline


def test_generate_timeline_items_dedupes_and_normalizes_titles():
    output = AgentOutput(
        competitor_scout=[
            CompetitorSignal(
                competitor_name="Cafe Nova",
                highlights=["Updated pricing table on landing page"],
                prices=["$4.99"],
                promotions=["2-for-1"],
            )
        ],
        review_guardian=[
            ReviewSignal(
                reviewer="Alex",
                rating=2,
                text="Service delay at checkout",
                date="2026-03-15",
                reply_suggestion="Apologize and offer quick resolution.",
            )
        ],
        mention_tracker=[],
        opportunity_hunter=[
            OpportunitySignal(
                platform="Grant Board",
                title="Hospitality Grant",
                summary="Funding support for SMB coffee operations",
                value="$10,000",
                deadline="2026-03-20",
                action_label="Apply",
            )
        ],
    )
    digest = Digest(
        generated_at=datetime.now(timezone.utc),
        headline="Bluebird Coffee needs response",
        priorities=[
            "Risk mitigation: Verify competitor pricing and landing page",
            "Risk mitigation: Verify competitor pricing and landing page",
            "Reply to top negative review today",
        ],
        opportunities=["Grant application available"],
        risk_alerts=["Risk mitigation: Delayed response may reduce conversion"],
    )

    items = generate_timeline_items(output, digest)

    assert len(items) > 0
    assert len({item.title.lower() for item in items}) == len(items)
    assert all(not item.title.lower().startswith("risk mitigation") for item in items)
    assert any(item.owner == "Growth Lead" for item in items)


def test_merge_timeline_sorts_by_due_date_then_priority_rank():
    now = datetime.now(timezone.utc)
    generated = [
        TimelineItem(
            id="tl-low-001",
            title="Low priority action",
            description="",
            due_date="2026-03-25",
            owner="Ops",
            status=TimelineStatus.TODO,
            priority=TimelinePriority.LOW,
            source="digest_priority",
            notes="",
            created_at=now,
            updated_at=now,
        ),
        TimelineItem(
            id="tl-high-001",
            title="High priority action",
            description="",
            due_date="2026-03-25",
            owner="Ops",
            status=TimelineStatus.TODO,
            priority=TimelinePriority.HIGH,
            source="digest_priority",
            notes="",
            created_at=now,
            updated_at=now,
        ),
    ]
    merged = merge_timeline(existing=TimelinePayload(items=[]), generated_items=generated, run_id="run-1")
    assert [item.title for item in merged.items][:2] == ["High priority action", "Low priority action"]
