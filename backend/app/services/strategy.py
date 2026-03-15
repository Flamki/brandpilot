from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from typing import Iterable
from uuid import uuid4

from app.models import (
    AgentOutput,
    Digest,
    OnboardingConfig,
    StrategyPlan,
    TimelineItem,
    TimelinePayload,
    TimelinePriority,
    TimelineStatus,
)


def _due_in(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).date().isoformat()


def _safe_date(value: str, fallback_days: int) -> str:
    value = (value or "").strip()
    if not value:
        return _due_in(fallback_days)
    return value


def _timeline_item(
    title: str,
    description: str,
    due_date: str,
    priority: TimelinePriority,
    source: str,
    owner: str = "Marketing Lead",
) -> TimelineItem:
    now = datetime.now(timezone.utc)
    return TimelineItem(
        id=f"tl-{uuid4()}",
        title=title,
        description=description,
        due_date=due_date,
        owner=owner,
        status=TimelineStatus.TODO,
        priority=priority,
        source=source,
        notes="",
        created_at=now,
        updated_at=now,
    )


def _dedupe_text(values: Iterable[str], limit: int) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        key = value.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(value.strip())
        if len(out) >= limit:
            break
    return out


def _normalize_title(value: str) -> str:
    cleaned = re.sub(r"^(risk mitigation:\s*|risk mitigation\s*)", "", value.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned[:220].strip()


def _priority_rank(priority: TimelinePriority) -> int:
    ranks = {
        TimelinePriority.CRITICAL: 0,
        TimelinePriority.HIGH: 1,
        TimelinePriority.MEDIUM: 2,
        TimelinePriority.LOW: 3,
    }
    return ranks.get(priority, 4)


def _infer_priority_from_text(text: str, default_priority: TimelinePriority) -> TimelinePriority:
    value = text.lower()
    critical_terms = ("urgent", "immediate", "critical", "within 24", "today", "deadline")
    high_terms = ("verify", "respond", "audit", "fix", "risk", "monitor")
    medium_terms = ("draft", "prepare", "plan", "test")
    if any(term in value for term in critical_terms):
        return TimelinePriority.CRITICAL
    if any(term in value for term in high_terms):
        return TimelinePriority.HIGH
    if any(term in value for term in medium_terms):
        return TimelinePriority.MEDIUM
    return default_priority


def _infer_due_days(text: str, default_days: int) -> int:
    value = text.lower()
    if any(term in value for term in ("today", "within 24", "immediate")):
        return 1
    if any(term in value for term in ("this week", "within 7", "7 day")):
        return 3
    if any(term in value for term in ("next week", "14 day", "two week")):
        return 7
    return default_days


def generate_strategy_plan(
    config: OnboardingConfig,
    output: AgentOutput,
    digest: Digest,
    run_id: str,
) -> StrategyPlan:
    trend_signals = _dedupe_text(
        (
            [f"{item.source}: {item.title}" for item in output.mention_tracker]
            + [f"{item.competitor_name}: {item.highlights[0]}" for item in output.competitor_scout if item.highlights]
        ),
        limit=6,
    )

    product_moves = _dedupe_text(
        (
            [f"Test offer adjustment based on {item.competitor_name} price ladder" for item in output.competitor_scout]
            + [
                "Reduce checkout friction with queue-time intervention"
                for review in output.review_guardian
                if review.rating <= 3
            ]
        ),
        limit=5,
    )

    channel_moves = _dedupe_text(
        (
            [f"Publish response update on {item.source}" for item in output.mention_tracker]
            + [f"Push campaign around keyword '{keyword}'" for keyword in config.tracking_keywords]
        ),
        limit=5,
    )

    campaign_ideas = _dedupe_text(
        (
            [f"{item.action_label}: {item.title} ({item.value})" for item in output.opportunity_hunter]
            + [f"Promote 5-star feedback from {item.reviewer}" for item in output.review_guardian if item.rating >= 4]
        ),
        limit=6,
    )

    market_summary = (
        f"{config.business_name} has {len(output.mention_tracker)} active market conversations, "
        f"{len(output.competitor_scout)} tracked competitors, and {len(output.opportunity_hunter)} near-term opportunities."
    )

    owner_brief = (
        "Run this as a weekly rhythm: clear negative sentiment first, execute one quick-win campaign, "
        "and lock the highest-value opportunity before deadline."
    )

    return StrategyPlan(
        generated_at=datetime.now(timezone.utc),
        run_id=run_id,
        market_summary=market_summary,
        trend_signals=trend_signals,
        product_moves=product_moves,
        channel_moves=channel_moves,
        campaign_ideas=campaign_ideas,
        owner_brief=owner_brief,
    )


def generate_timeline_items(output: AgentOutput, digest: Digest) -> list[TimelineItem]:
    items: list[TimelineItem] = []
    seen_titles: set[str] = set()

    def add_item(
        *,
        title: str,
        description: str,
        due_date: str,
        priority: TimelinePriority,
        source: str,
        owner: str,
    ) -> None:
        normalized_title = _normalize_title(title)
        if not normalized_title:
            return
        key = normalized_title.lower()
        if key in seen_titles:
            return
        seen_titles.add(key)
        items.append(
            _timeline_item(
                title=normalized_title,
                description=description[:600],
                due_date=due_date,
                priority=priority,
                source=source,
                owner=owner,
            )
        )

    for opportunity in output.opportunity_hunter[:6]:
        priority = _infer_priority_from_text(
            f"{opportunity.title} {opportunity.summary}",
            TimelinePriority.CRITICAL,
        )
        due = _safe_date(opportunity.deadline, fallback_days=4)
        add_item(
            title=f"{opportunity.action_label}: {opportunity.title}",
            description=f"{opportunity.summary} Value: {opportunity.value}.",
            due_date=due,
            priority=priority,
            source="opportunity",
            owner="Growth Lead",
        )

    for review in output.review_guardian:
        if review.rating > 3:
            continue
        add_item(
            title=f"Reply to {review.reviewer} review",
            description=review.reply_suggestion,
            due_date=_due_in(1),
            priority=TimelinePriority.HIGH,
            source="review_guardian",
            owner="Community Lead",
        )

    for competitor in output.competitor_scout[:5]:
        highlight = competitor.highlights[0] if competitor.highlights else "Competitor update detected"
        add_item(
            title=f"Verify competitor change: {competitor.competitor_name}",
            description=f"{highlight}. Check pricing and landing-page message parity.",
            due_date=_due_in(2),
            priority=TimelinePriority.HIGH,
            source="competitor_scout",
            owner="Marketing Lead",
        )

    for priority in digest.priorities[:6]:
        inferred_priority = _infer_priority_from_text(priority, TimelinePriority.HIGH)
        due_days = _infer_due_days(priority, default_days=3)
        add_item(
            title=priority,
            description="Action generated from digest priority stream.",
            due_date=_due_in(due_days),
            priority=inferred_priority,
            source="digest_priority",
            owner="Marketing Lead",
        )

    for risk in digest.risk_alerts[:4]:
        inferred_priority = _infer_priority_from_text(risk, TimelinePriority.HIGH)
        due_days = _infer_due_days(risk, default_days=2)
        add_item(
            title=risk,
            description="Risk alert from latest run. Mitigate quickly to protect conversion and trust.",
            due_date=_due_in(due_days),
            priority=inferred_priority,
            source="risk_alert",
            owner="Operations Lead",
        )

    items.sort(key=lambda item: (item.due_date or "9999-12-31", _priority_rank(item.priority)))
    return items[:18]


def merge_timeline(existing: TimelinePayload | None, generated_items: list[TimelineItem], run_id: str) -> TimelinePayload:
    existing_items = existing.items if existing is not None else []
    existing_by_title = {item.title.strip().lower(): item for item in existing_items}

    merged: list[TimelineItem] = []

    for item in generated_items:
        key = item.title.strip().lower()
        previous = existing_by_title.get(key)
        if previous is not None:
            item.status = previous.status
            item.priority = previous.priority
            item.owner = previous.owner
            item.notes = previous.notes
            item.created_at = previous.created_at
            item.id = previous.id
        merged.append(item)

    merged_titles = {item.title.strip().lower() for item in merged}
    for existing_item in existing_items:
        key = existing_item.title.strip().lower()
        if key in merged_titles:
            continue
        if existing_item.source == "user_manual" or existing_item.status in {
            TimelineStatus.IN_PROGRESS,
            TimelineStatus.BLOCKED,
            TimelineStatus.DONE,
        }:
            merged.append(existing_item)

    merged.sort(key=lambda item: (item.due_date or "9999-12-31", _priority_rank(item.priority)))
    return TimelinePayload(
        generated_at=datetime.now(timezone.utc),
        run_id=run_id,
        items=merged[:25],
    )
