from __future__ import annotations

from datetime import date, datetime, timezone
import re
from typing import Any

from app.models import AgentOutput, Digest, OnboardingConfig, TimelineItem


def _industry_key(industry: str) -> str:
    return re.sub(r"\s+", " ", (industry or "").strip().lower())


def _resolve_profile_match(industry: str) -> dict[str, Any]:
    key = _industry_key(industry)
    known_profile_keys = {
        "hospitality",
        "saas",
        "saas_crm",
        "retail",
        "e-commerce",
        "healthcare",
        "education",
        "professional services",
        "agency_services",
        "fintech",
        "real_estate",
        "logistics",
        "consumer_brand",
    }

    if key in known_profile_keys:
        return {
            "profile_key": key,
            "confidence": 98,
            "match_mode": "exact",
            "matched_on": key,
            "input_key": key,
        }

    alias_order: list[tuple[str, tuple[str, ...]]] = [
        ("saas_crm", ("crm", "saas crm", "sales automation", "marketing automation", "revops", "customer success")),
        ("hospitality", ("hospitality", "restaurant", "cafe", "coffee", "hotel", "f&b", "food service")),
        ("consumer_brand", ("consumer brand", "cpg", "fmcg", "beauty", "fashion", "lifestyle brand", "d2c")),
        ("e-commerce", ("e-commerce", "ecommerce", "online store", "marketplace", "shopify")),
        ("retail", ("retail", "store", "consumer goods")),
        ("fintech", ("fintech", "payments", "banking", "insurtech", "wealth", "lending")),
        ("healthcare", ("healthcare", "health care", "clinic", "hospital", "medtech", "wellness")),
        ("education", ("education", "edtech", "academy", "school", "coaching", "training")),
        ("professional services", ("professional services", "consulting firm", "service firm", "client services")),
        ("real_estate", ("real estate", "real-estate", "property", "brokerage", "realtor")),
        ("logistics", ("logistics", "supply chain", "shipping", "delivery operations", "transport")),
        ("agency_services", ("agency", "marketing agency", "creative agency", "performance agency", "outsourcing")),
        ("saas", ("saas", "software", "platform", "cloud app", "b2b software")),
    ]
    for profile_key, aliases in alias_order:
        for alias in aliases:
            normalized_alias = _industry_key(alias)
            if not normalized_alias:
                continue
            if key == normalized_alias:
                return {
                    "profile_key": profile_key,
                    "confidence": 94,
                    "match_mode": "alias_exact",
                    "matched_on": normalized_alias,
                    "input_key": key,
                }
            if normalized_alias in key:
                return {
                    "profile_key": profile_key,
                    "confidence": 86,
                    "match_mode": "alias_contains",
                    "matched_on": normalized_alias,
                    "input_key": key,
                }
    return {
        "profile_key": key,
        "confidence": 55,
        "match_mode": "fallback",
        "matched_on": "",
        "input_key": key,
    }


def _source_kind(source: str) -> str:
    value = (source or "").lower()
    if value.startswith("opportunity"):
        return "opportunity"
    if value.startswith("review"):
        return "review"
    if value.startswith("competitor"):
        return "competitor"
    if value.startswith("mention"):
        return "mention"
    if value.startswith("risk"):
        return "risk"
    if value.startswith("digest"):
        return "digest"
    if value.startswith("user"):
        return "manual"
    return "general"


def _industry_profile(industry: str) -> dict[str, Any]:
    match = _resolve_profile_match(industry)
    key = str(match.get("profile_key", ""))
    profiles: dict[str, dict[str, Any]] = {
        "hospitality": {
            "name": "Hospitality Growth",
            "weights": {"impact": 0.60, "urgency": 0.40},
            "source_min_impact": {
                "review": 92,
                "opportunity": 88,
                "competitor": 84,
                "mention": 76,
                "risk": 90,
            },
            "sentiment": {"base": 56, "pos_review": 7, "neg_review": 9, "pos_mention": 5, "neg_mention": 8},
            "gap_terms": ("slow", "missing", "no ", "limited", "weak", "support", "delivery", "response"),
        },
        "saas": {
            "name": "SaaS Demand Engine",
            "weights": {"impact": 0.67, "urgency": 0.33},
            "source_min_impact": {
                "competitor": 92,
                "opportunity": 90,
                "mention": 80,
                "review": 74,
                "risk": 88,
            },
            "sentiment": {"base": 60, "pos_review": 5, "neg_review": 7, "pos_mention": 6, "neg_mention": 7},
            "gap_terms": ("pricing", "trial", "onboarding", "churn", "integration", "latency", "support"),
        },
        "saas_crm": {
            "name": "SaaS CRM Pipeline Engine",
            "weights": {"impact": 0.70, "urgency": 0.30},
            "source_min_impact": {
                "competitor": 94,
                "opportunity": 90,
                "mention": 84,
                "review": 76,
                "risk": 90,
                "digest": 80,
            },
            "sentiment": {"base": 61, "pos_review": 4, "neg_review": 7, "pos_mention": 7, "neg_mention": 8},
            "gap_terms": (
                "pipeline",
                "lead quality",
                "onboarding",
                "integration",
                "api",
                "automation",
                "pricing",
                "churn",
                "seat",
                "sync",
            ),
        },
        "retail": {
            "name": "Retail Conversion Engine",
            "weights": {"impact": 0.61, "urgency": 0.39},
            "source_min_impact": {
                "opportunity": 90,
                "competitor": 86,
                "review": 82,
                "mention": 74,
                "risk": 88,
            },
            "sentiment": {"base": 57, "pos_review": 6, "neg_review": 8, "pos_mention": 5, "neg_mention": 7},
            "gap_terms": ("stock", "discount", "offer", "delivery", "checkout", "return", "availability"),
        },
        "e-commerce": {
            "name": "E-commerce Demand Engine",
            "weights": {"impact": 0.64, "urgency": 0.36},
            "source_min_impact": {
                "competitor": 90,
                "opportunity": 88,
                "review": 80,
                "mention": 78,
                "risk": 86,
            },
            "sentiment": {"base": 58, "pos_review": 6, "neg_review": 8, "pos_mention": 5, "neg_mention": 8},
            "gap_terms": ("checkout", "shipping", "return", "price", "bundle", "promotion", "cart"),
        },
        "healthcare": {
            "name": "Healthcare Trust Engine",
            "weights": {"impact": 0.56, "urgency": 0.44},
            "source_min_impact": {
                "review": 90,
                "risk": 96,
                "competitor": 80,
                "mention": 82,
                "opportunity": 78,
            },
            "sentiment": {"base": 54, "pos_review": 6, "neg_review": 10, "pos_mention": 5, "neg_mention": 9},
            "gap_terms": ("trust", "wait", "delay", "accuracy", "response", "support", "compliance"),
        },
        "education": {
            "name": "Education Enrollment Engine",
            "weights": {"impact": 0.59, "urgency": 0.41},
            "source_min_impact": {
                "opportunity": 86,
                "competitor": 84,
                "review": 80,
                "mention": 78,
                "risk": 88,
            },
            "sentiment": {"base": 57, "pos_review": 6, "neg_review": 8, "pos_mention": 5, "neg_mention": 8},
            "gap_terms": ("admission", "course", "curriculum", "fees", "placement", "support", "schedule"),
        },
        "professional services": {
            "name": "Professional Services Pipeline",
            "weights": {"impact": 0.63, "urgency": 0.37},
            "source_min_impact": {
                "opportunity": 92,
                "competitor": 88,
                "mention": 82,
                "review": 78,
                "risk": 90,
            },
            "sentiment": {"base": 59, "pos_review": 5, "neg_review": 8, "pos_mention": 6, "neg_mention": 8},
            "gap_terms": ("turnaround", "proposal", "pricing", "service gap", "support", "response", "retainer"),
        },
        "agency_services": {
            "name": "Agency Delivery Engine",
            "weights": {"impact": 0.64, "urgency": 0.36},
            "source_min_impact": {
                "opportunity": 92,
                "competitor": 86,
                "mention": 84,
                "review": 78,
                "risk": 90,
                "manual": 72,
            },
            "sentiment": {"base": 58, "pos_review": 5, "neg_review": 8, "pos_mention": 6, "neg_mention": 8},
            "gap_terms": ("turnaround", "scope", "proposal", "retainer", "delivery delay", "response", "campaign"),
        },
        "fintech": {
            "name": "Fintech Trust & Growth",
            "weights": {"impact": 0.66, "urgency": 0.34},
            "source_min_impact": {
                "risk": 96,
                "competitor": 90,
                "mention": 84,
                "review": 80,
                "opportunity": 82,
            },
            "sentiment": {"base": 55, "pos_review": 5, "neg_review": 10, "pos_mention": 6, "neg_mention": 9},
            "gap_terms": ("fees", "trust", "security", "uptime", "transfer", "latency", "support", "compliance"),
        },
        "real_estate": {
            "name": "Real Estate Lead Engine",
            "weights": {"impact": 0.63, "urgency": 0.37},
            "source_min_impact": {
                "opportunity": 92,
                "competitor": 88,
                "mention": 82,
                "review": 80,
                "risk": 88,
            },
            "sentiment": {"base": 58, "pos_review": 6, "neg_review": 8, "pos_mention": 5, "neg_mention": 8},
            "gap_terms": ("inventory", "listing", "lead response", "price drop", "local demand", "agent support"),
        },
        "logistics": {
            "name": "Logistics Reliability Engine",
            "weights": {"impact": 0.61, "urgency": 0.39},
            "source_min_impact": {
                "risk": 95,
                "review": 88,
                "competitor": 86,
                "mention": 80,
                "opportunity": 82,
            },
            "sentiment": {"base": 56, "pos_review": 5, "neg_review": 9, "pos_mention": 5, "neg_mention": 8},
            "gap_terms": ("delay", "delivery", "last mile", "tracking", "sla", "return", "support"),
        },
        "consumer_brand": {
            "name": "Consumer Brand Momentum",
            "weights": {"impact": 0.62, "urgency": 0.38},
            "source_min_impact": {
                "opportunity": 90,
                "mention": 86,
                "review": 84,
                "competitor": 82,
                "risk": 88,
            },
            "sentiment": {"base": 57, "pos_review": 6, "neg_review": 8, "pos_mention": 7, "neg_mention": 8},
            "gap_terms": ("trend", "influencer", "ugc", "stockout", "bundle", "promo", "launch"),
        },
    }
    return profiles.get(
        key,
        {
            "name": "General Growth",
            "weights": {"impact": 0.62, "urgency": 0.38},
            "source_min_impact": {
                "opportunity": 90,
                "competitor": 80,
                "review": 82,
                "mention": 74,
                "risk": 88,
            },
            "sentiment": {"base": 58, "pos_review": 6, "neg_review": 8, "pos_mention": 5, "neg_mention": 7},
            "gap_terms": ("slow", "missing", "no ", "limited", "weak"),
        },
    )


def _short(value: str, max_chars: int = 120) -> str:
    text = re.sub(r"\s+", " ", (value or "").strip())
    if len(text) <= max_chars:
        return text
    return f"{text[: max_chars - 3].rstrip()}..."


def _parse_date(value: str) -> date | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw).date()
    except ValueError:
        return None


def _days_until(value: str) -> int | None:
    due = _parse_date(value)
    if due is None:
        return None
    return (due - datetime.now(timezone.utc).date()).days


def _priority_weight(priority: str) -> int:
    rank = {
        "critical": 98,
        "high": 86,
        "medium": 68,
        "low": 52,
    }
    return rank.get((priority or "").lower(), 60)


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def _money_score(raw: str) -> int:
    text = (raw or "").replace(",", "").lower()
    match = re.search(r"(\d+(?:\.\d+)?)\s*([kmb])?", text)
    if not match:
        return 0
    amount = float(match.group(1))
    suffix = (match.group(2) or "").lower()
    if suffix == "k":
        amount *= 1_000
    elif suffix == "m":
        amount *= 1_000_000
    elif suffix == "b":
        amount *= 1_000_000_000

    if amount >= 1_000_000:
        return 95
    if amount >= 100_000:
        return 86
    if amount >= 10_000:
        return 74
    if amount > 0:
        return 62
    return 0


def _timeline_action(item: TimelineItem, profile: dict[str, Any]) -> dict[str, Any]:
    source_kind = _source_kind(str(item.source))
    days_left = _days_until(item.due_date)
    urgency = 52
    if days_left is not None:
        if days_left <= 0:
            urgency = 96
        elif days_left <= 2:
            urgency = 88
        elif days_left <= 7:
            urgency = 74
        else:
            urgency = 60

    if source_kind in {"risk", "review"} and days_left is not None and days_left <= 2:
        urgency = max(urgency, 92)

    impact = _priority_weight(item.priority.value if hasattr(item.priority, "value") else str(item.priority))
    source_floor = int(profile.get("source_min_impact", {}).get(source_kind, 0))
    if source_floor:
        impact = max(impact, source_floor)

    weight_impact = float(profile.get("weights", {}).get("impact", 0.62))
    weight_urgency = float(profile.get("weights", {}).get("urgency", 0.38))
    score = round((impact * weight_impact) + (urgency * weight_urgency))

    return {
        "title": _short(item.title, 110),
        "owner": item.owner or "Team",
        "due_date": item.due_date or "No date",
        "impact": impact,
        "urgency": urgency,
        "priority_score": _clamp(score, 0, 100),
        "source": item.source,
        "source_kind": source_kind,
        "reason": _short(item.description or "Action selected from latest intelligence cycle.", 120),
        "status": item.status.value if hasattr(item.status, "value") else str(item.status),
    }


def generate_agency_report(
    config: OnboardingConfig,
    output: AgentOutput,
    digest: Digest | None,
    timeline: list[TimelineItem],
) -> dict[str, Any]:
    profile_match = _resolve_profile_match(config.industry)
    profile = _industry_profile(config.industry)
    sentiment_model = profile.get("sentiment", {})

    # 1) Competitor intelligence
    website_baseline = (config.website_url or "").strip()
    website_baseline_status = (
        f"Baseline website loaded ({website_baseline}) for direct messaging/pricing comparison."
        if website_baseline
        else "No baseline website set. Add Website URL in Company to improve apples-to-apples comparison."
    )
    competitor_pricing: list[str] = []
    competitor_promotions: list[str] = []
    website_changes: list[str] = []
    keyword_targets: list[str] = []

    for competitor in output.competitor_scout[:6]:
        name = competitor.competitor_name
        if competitor.prices:
            competitor_pricing.append(f"{name}: {', '.join(competitor.prices[:2])}")
        if competitor.promotions:
            competitor_promotions.append(f"{name}: {', '.join(competitor.promotions[:2])}")
        if competitor.highlights:
            website_changes.append(f"{name}: {_short(competitor.highlights[0], 96)}")

    for keyword in config.tracking_keywords[:8]:
        cleaned = keyword.strip()
        if cleaned:
            keyword_targets.append(cleaned)

    competitor_intelligence = {
        "summary": (
            f"Tracked {len(output.competitor_scout)} competitor profile(s) across pricing, offers, and website updates this cycle. "
            f"{website_baseline_status}"
        ),
        "baseline_website": website_baseline or "",
        "pricing_changes": competitor_pricing or ["No competitor price movement captured in this run."],
        "new_offers": competitor_promotions or ["No new competitor promotion captured in this run."],
        "keyword_targets": keyword_targets or ["Add target keywords in Company > Intelligence Settings."],
        "website_changes": website_changes or ["No material competitor website changes detected in this run."],
    }

    # 2) Brand health
    positives = sum(1 for review in output.review_guardian if review.rating >= 4)
    negatives = sum(1 for review in output.review_guardian if review.rating <= 3)
    mention_positive = sum(1 for mention in output.mention_tracker if mention.sentiment.lower() == "positive")
    mention_negative = sum(1 for mention in output.mention_tracker if mention.sentiment.lower() == "negative")
    mention_neutral = max(0, len(output.mention_tracker) - mention_positive - mention_negative)

    sentiment_score = (
        int(sentiment_model.get("base", 58))
        + (positives * int(sentiment_model.get("pos_review", 6)))
        + (mention_positive * int(sentiment_model.get("pos_mention", 5)))
        - (negatives * int(sentiment_model.get("neg_review", 8)))
        - (mention_negative * int(sentiment_model.get("neg_mention", 7)))
    )
    sentiment_score = _clamp(sentiment_score, 0, 100)

    recent_reviews = [
        {
            "reviewer": review.reviewer,
            "rating": review.rating,
            "summary": _short(review.text, 100),
            "tone": "positive" if review.rating >= 4 else "negative",
        }
        for review in output.review_guardian[:4]
    ]

    brand_mentions = [
        {
            "source": mention.source,
            "title": _short(mention.title, 94),
            "sentiment": mention.sentiment,
            "engagement": mention.engagement,
        }
        for mention in output.mention_tracker[:4]
    ]

    brand_health = {
        "summary": (
            f"Sentiment score {sentiment_score}/100 from {len(output.review_guardian)} review signal(s) and {len(output.mention_tracker)} mention signal(s)."
        ),
        "sentiment_score": sentiment_score,
        "reviews": {
            "positive": positives,
            "negative": negatives,
            "total": len(output.review_guardian),
            "recent": recent_reviews,
        },
        "mentions": {
            "positive": mention_positive,
            "neutral": mention_neutral,
            "negative": mention_negative,
            "total": len(output.mention_tracker),
            "recent": brand_mentions,
        },
    }

    # 3) Market opportunities
    grants: list[str] = []
    opportunities: list[str] = []
    opportunity_strength = 0
    for item in output.opportunity_hunter[:8]:
        line = f"{item.title} ({item.value}) via {item.platform}"
        opportunities.append(line)
        opportunity_strength = max(opportunity_strength, _money_score(item.value))
        text = f"{item.title} {item.summary}".lower()
        if any(token in text for token in ("grant", "fund", "funding", "subsidy")):
            grants.append(f"{line} - deadline {item.deadline or 'TBD'}")

    trending_topics = [
        _short(mention.title, 80)
        for mention in output.mention_tracker[:4]
        if mention.title.strip()
    ]

    gaps: list[str] = []
    gap_terms = tuple(profile.get("gap_terms", ("slow", "missing", "no ", "limited", "weak")))
    for competitor in output.competitor_scout[:5]:
        for detail in competitor.highlights[:2]:
            lowered = detail.lower()
            if any(term in lowered for term in gap_terms):
                gaps.append(f"{competitor.competitor_name}: {_short(detail, 90)}")

    if not gaps and digest is not None:
        gaps = [_short(item, 100) for item in digest.opportunities[:3]]

    market_opportunities = {
        "summary": (
            f"Detected {len(output.opportunity_hunter)} opportunity signal(s) with {_clamp(len(grants), 0, 99)} funding/grant-style lead(s)."
        ),
        "grants_or_funding": grants or ["No direct grants/funding surfaced in this run."],
        "trending_topics": trending_topics or ["No trend spikes captured. Add more tracking keywords."],
        "competitor_gaps": gaps or ["No explicit competitor gap extracted in this run."],
        "pipeline_size": len(output.opportunity_hunter),
        "opportunity_strength": opportunity_strength,
    }

    # 4) Action plan (impact x urgency score)
    timeline_candidates = [item for item in timeline if str(item.status.value if hasattr(item.status, "value") else item.status) != "done"]
    scored_actions = [_timeline_action(item, profile) for item in timeline_candidates]

    if not scored_actions:
        fallback_actions = (digest.priorities[:4] if digest is not None else [])
        impact_weight = float(profile.get("weights", {}).get("impact", 0.62))
        urgency_weight = float(profile.get("weights", {}).get("urgency", 0.38))
        fallback_score = round((78 * impact_weight) + (72 * urgency_weight))
        scored_actions = [
            {
                "title": _short(text, 108),
                "owner": "Marketing Lead",
                "due_date": "This week",
                "impact": 78,
                "urgency": 72,
                "priority_score": _clamp(fallback_score, 0, 100),
                "source": "digest_priority",
                "source_kind": "digest",
                "reason": "Auto-generated from latest weekly digest.",
                "status": "todo",
            }
            for text in fallback_actions
        ]

    scored_actions.sort(key=lambda item: item["priority_score"], reverse=True)

    action_plan = {
        "summary": (
            f"Prioritized weekly actions ranked by impact and urgency ({profile.get('name', 'General Growth')} model)."
        ),
        "this_week": scored_actions[:8],
        "top_action": scored_actions[0] if scored_actions else None,
    }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "business": config.business_name,
        "location": config.location,
        "competitor_intelligence": competitor_intelligence,
        "brand_health": brand_health,
        "market_opportunities": market_opportunities,
        "action_plan": action_plan,
        "scoring_profile": {
            "industry": config.industry,
            "profile_name": profile.get("name", "General Growth"),
            "weights": profile.get("weights", {"impact": 0.62, "urgency": 0.38}),
            "confidence": int(profile_match.get("confidence", 55)),
            "match_mode": str(profile_match.get("match_mode", "fallback")),
            "resolved_profile_key": str(profile_match.get("profile_key", "")),
            "matched_on": str(profile_match.get("matched_on", "")),
        },
    }
