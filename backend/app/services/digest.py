from __future__ import annotations

from datetime import date, datetime, timezone
import re
from typing import Iterable

from app.models import AgentOutput, Digest, MentionSignal, OnboardingConfig, OpportunitySignal, ReviewSignal


def _clean_text(value: str, business_name: str) -> str:
    cleaned = (
        value.replace("ARC by ", "")
        .replace("ARC", business_name)
        .replace("  ", " ")
        .strip(" -")
        .strip()
    )
    return re.sub(r"\s{2,}", " ", cleaned)


def _dedupe(values: Iterable[str], limit: int, business_name: str) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for raw in values:
        value = _clean_text(raw, business_name)
        key = value.lower()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(value)
        if len(result) >= limit:
            break
    return result


def _short(value: str, max_chars: int = 110) -> str:
    value = value.strip()
    if len(value) <= max_chars:
        return value
    return f"{value[: max_chars - 3].rstrip()}..."


def _parse_day(value: str) -> date | None:
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).date()
    except ValueError:
        return None


def _days_left(value: str) -> int | None:
    target = _parse_day(value)
    if target is None:
        return None
    return (target - datetime.now(timezone.utc).date()).days


def _extract_money(value: str) -> float:
    raw = (value or "").replace(",", "").strip().lower()
    if not raw:
        return 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*([kmb])?", raw)
    if not m:
        return 0.0
    amount = float(m.group(1))
    suffix = (m.group(2) or "").lower()
    if suffix == "k":
        amount *= 1_000
    elif suffix == "m":
        amount *= 1_000_000
    elif suffix == "b":
        amount *= 1_000_000_000
    return amount


def _fmt_money(amount: float) -> str:
    if amount >= 1_000_000_000:
        return f"${amount / 1_000_000_000:.1f}B"
    if amount >= 1_000_000:
        return f"${amount / 1_000_000:.1f}M"
    if amount >= 1_000:
        return f"${amount / 1_000:.1f}K"
    return f"${amount:.0f}"


def _signal_stats(output: AgentOutput) -> dict[str, int]:
    low_reviews = sum(1 for review in output.review_guardian if review.rating <= 3)
    high_reviews = sum(1 for review in output.review_guardian if review.rating >= 4)
    negative_mentions = sum(1 for mention in output.mention_tracker if mention.sentiment.lower() == "negative")
    positive_mentions = sum(1 for mention in output.mention_tracker if mention.sentiment.lower() == "positive")
    urgent_3d = sum(1 for item in output.opportunity_hunter if (_days_left(item.deadline) is not None and _days_left(item.deadline) <= 3))
    urgent_7d = sum(1 for item in output.opportunity_hunter if (_days_left(item.deadline) is not None and _days_left(item.deadline) <= 7))
    urgent_14d = sum(1 for item in output.opportunity_hunter if (_days_left(item.deadline) is not None and _days_left(item.deadline) <= 14))
    total_signals = (
        len(output.competitor_scout)
        + len(output.review_guardian)
        + len(output.mention_tracker)
        + len(output.opportunity_hunter)
    )
    channel_diversity = sum(
        1
        for count in (
            len(output.competitor_scout),
            len(output.review_guardian),
            len(output.mention_tracker),
            len(output.opportunity_hunter),
        )
        if count > 0
    )
    return {
        "total_signals": total_signals,
        "low_reviews": low_reviews,
        "high_reviews": high_reviews,
        "negative_mentions": negative_mentions,
        "positive_mentions": positive_mentions,
        "urgent_3d": urgent_3d,
        "urgent_7d": urgent_7d,
        "urgent_14d": urgent_14d,
        "channel_diversity": channel_diversity,
    }


def _strategic_scores(output: AgentOutput) -> tuple[int, int, float]:
    stats = _signal_stats(output)
    pressure = 20
    pressure += stats["low_reviews"] * 11
    pressure += stats["negative_mentions"] * 9
    pressure += stats["urgent_3d"] * 12
    pressure += max(0, stats["urgent_7d"] - stats["urgent_3d"]) * 7
    pressure += min(10, len(output.competitor_scout) * 3)
    pressure = max(10, min(99, pressure))

    confidence = 48
    confidence += min(20, stats["total_signals"] * 2)
    confidence += stats["channel_diversity"] * 7
    confidence += 5 if output.competitor_scout else 0
    confidence += 5 if output.opportunity_hunter else 0
    confidence -= stats["low_reviews"] * 3
    confidence -= stats["negative_mentions"] * 3
    confidence = max(30, min(96, confidence))

    opportunity_pipeline = sum(_extract_money(item.value) for item in output.opportunity_hunter)
    return pressure, confidence, opportunity_pipeline


def _pressure_word(score: int) -> str:
    if score >= 80:
        return "critical"
    if score >= 65:
        return "high"
    if score >= 45:
        return "elevated"
    return "controlled"


def _build_headline(config: OnboardingConfig, output: AgentOutput) -> str:
    stats = _signal_stats(output)
    pressure, confidence, pipeline = _strategic_scores(output)
    pipeline_text = _fmt_money(pipeline) if pipeline > 0 else "$0"
    return (
        f"{config.business_name} has {_pressure_word(pressure)} market pressure in {config.location}; "
        f"{confidence}% execution confidence from {stats['total_signals']} verified signals and {pipeline_text} pipeline in view."
    )


def _priority_from_reviews(reviews: list[ReviewSignal]) -> list[str]:
    low_reviews = sorted([review for review in reviews if review.rating <= 3], key=lambda review: review.rating)
    result: list[str] = []
    for review in low_reviews[:2]:
        result.append(
            f"Owner: Community Lead | Due: 24h | Reply to {review.reviewer} rating {review.rating}/5 and close root issue: {_short(review.text, 82)}"
        )
    return result


def _priority_from_competitors(output: AgentOutput) -> list[str]:
    priorities: list[str] = []
    for competitor in output.competitor_scout[:2]:
        highlight = competitor.highlights[0] if competitor.highlights else "competitor page and pricing changed"
        price_hint = competitor.prices[0] if competitor.prices else "price update detected"
        priorities.append(
            f"Owner: Growth Lead | Due: 24h | Benchmark {competitor.competitor_name} messaging ({_short(highlight, 64)}) and pricing ({_short(price_hint, 40)}), then ship parity test copy"
        )
    return priorities


def _priority_from_mentions(mentions: list[MentionSignal]) -> list[str]:
    priorities: list[str] = []
    negative = [item for item in mentions if item.sentiment.lower() == "negative"]
    for item in negative[:1]:
        priorities.append(
            f"Owner: Brand Lead | Due: 48h | Address negative {item.source} narrative ({_short(item.title, 70)}) with response thread and proof points"
        )
    return priorities


def _priority_from_opportunities(opportunities: list[OpportunitySignal]) -> list[str]:
    sorted_items = sorted(
        opportunities,
        key=lambda item: (_days_left(item.deadline) if _days_left(item.deadline) is not None else 9999, -_extract_money(item.value)),
    )
    results: list[str] = []
    for item in sorted_items[:3]:
        days = _days_left(item.deadline)
        urgency = f"{days} day(s) left" if days is not None else "deadline check needed"
        results.append(
            f"Owner: Partnerships Lead | Due: {urgency} | {item.action_label} {item.title} ({item.value}) with 1-page offer brief + submission checklist"
        )
    return results


def _opportunity_lines(config: OnboardingConfig, output: AgentOutput) -> list[str]:
    lines: list[str] = []
    sorted_items = sorted(
        output.opportunity_hunter,
        key=lambda item: (_days_left(item.deadline) if _days_left(item.deadline) is not None else 9999, -_extract_money(item.value)),
    )
    for item in sorted_items[:4]:
        days = _days_left(item.deadline)
        due = f"due in {days} day(s)" if days is not None else f"deadline {item.deadline or 'TBD'}"
        lines.append(
            f"{item.title} via {item.platform} ({item.value}, {due}). Activation play: {_short(item.summary, 86)}"
        )

    positive_mentions = [item for item in output.mention_tracker if item.sentiment.lower() == "positive"]
    for mention in positive_mentions[:1]:
        lines.append(
            f"Leverage positive {mention.source} momentum ({mention.engagement}) into social proof creatives and landing-page testimonials"
        )

    high_reviews = [item for item in output.review_guardian if item.rating >= 4]
    for review in high_reviews[:1]:
        lines.append(
            f"Repurpose {review.reviewer}'s rating {review.rating}/5 review into ad copy and conversion-page proof blocks"
        )
    return lines


def _risk_lines(output: AgentOutput) -> list[str]:
    lines: list[str] = []
    low_reviews = [review for review in output.review_guardian if review.rating <= 3]
    if low_reviews:
        lines.append(
            f"Reputation risk: {len(low_reviews)} low-rated review(s) open. Mitigation: close responses within 24h and track recovery sentiment daily"
        )

    negative_mentions: list[MentionSignal] = [item for item in output.mention_tracker if item.sentiment.lower() == "negative"]
    if negative_mentions:
        primary = negative_mentions[0]
        lines.append(
            f"Narrative risk: negative signal on {primary.source} ({_short(primary.title, 76)}). Mitigation: publish corrective proof and monitor mentions for 72h"
        )

    if not output.competitor_scout:
        lines.append(
            "Intelligence coverage risk: no competitor updates captured this run. Mitigation: expand competitor URLs and rerun scan"
        )

    urgent_3 = [item for item in output.opportunity_hunter if (_days_left(item.deadline) is not None and _days_left(item.deadline) <= 3)]
    urgent_7 = [item for item in output.opportunity_hunter if (_days_left(item.deadline) is not None and _days_left(item.deadline) <= 7)]
    if urgent_3:
        lines.append(
            f"Deadline risk: {len(urgent_3)} opportunity deadline(s) inside 3 days. Mitigation: assign owners now and submit priority pack today"
        )
    elif urgent_7:
        lines.append(
            f"Execution risk: {len(urgent_7)} opportunity deadline(s) inside 7 days. Mitigation: lock owners and prep assets within 48h"
        )

    if not lines:
        lines.append("No critical risk detected in this run; continue weekly scans to preserve early-warning coverage")
    return lines


def generate_digest(config: OnboardingConfig, output: AgentOutput) -> Digest:
    stats = _signal_stats(output)
    pressure, confidence, pipeline = _strategic_scores(output)

    headline = _clean_text(_build_headline(config, output), config.business_name)
    priority_candidates = (
        _priority_from_competitors(output)
        + _priority_from_reviews(output.review_guardian)
        + _priority_from_mentions(output.mention_tracker)
        + _priority_from_opportunities(output.opportunity_hunter)
    )
    if not priority_candidates:
        priority_candidates = [
            "Owner: Ops Lead | Due: this week | Expand tracking keywords and competitor sources, then rerun scan to increase signal confidence"
        ]

    opportunity_candidates = _opportunity_lines(config, output)
    if not opportunity_candidates and pipeline > 0:
        opportunity_candidates = [
            f"Potential pipeline identified ({_fmt_money(pipeline)}). Activate by assigning one owner per opportunity and launching 7-day execution plan"
        ]

    risk_candidates = _risk_lines(output)

    priorities = _dedupe(priority_candidates, limit=6, business_name=config.business_name)
    opportunities = _dedupe(opportunity_candidates, limit=6, business_name=config.business_name)
    risk_alerts = _dedupe(risk_candidates, limit=6, business_name=config.business_name)

    if not opportunities:
        opportunities = [
            f"No direct opportunity extracted this run. Improve discovery by adding channels and keywords for {config.location} audience intent"
        ]

    if not risk_alerts:
        risk_alerts = ["No critical risk detected in this run"]

    # Ensure headline keeps explicit verified-signal language used across UI/tests.
    if "verified signals" not in headline.lower():
        headline = f"{headline} ({stats['total_signals']} verified signals)"

    return Digest(
        generated_at=datetime.now(timezone.utc),
        headline=headline,
        priorities=priorities,
        opportunities=opportunities,
        risk_alerts=risk_alerts,
    )
