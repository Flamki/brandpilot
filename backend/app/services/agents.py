from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
from time import perf_counter
from typing import Any
from urllib.parse import quote_plus, urlparse

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.models import (
    AgentOutput,
    CompetitorSignal,
    MentionSignal,
    OnboardingConfig,
    OpportunitySignal,
    ReviewSignal,
)


class BrandWebsiteBaseline(BaseModel):
    primary_offer: str = ""
    core_products: list[str] = Field(default_factory=list)
    pricing_clarity: str = ""
    positioning: str = ""
    target_audience: str = ""


def _display_name_from_url(url: str) -> str:
    host = urlparse(url).netloc.replace("www.", "")
    return host.split(".")[0].replace("-", " ").title() if host else "Competitor"


def _mock_competitor_scout(config: OnboardingConfig) -> list[CompetitorSignal]:
    if not config.competitor_urls:
        return [
            CompetitorSignal(
                competitor_name="Local Market Leader",
                highlights=["New seasonal bundle", "Homepage refreshed with weekend promo"],
                prices=["Starter Plan: $39", "Premium Plan: $79"],
                promotions=["15% off for first-time buyers"],
            )
        ]

    signals = []
    for index, url in enumerate(config.competitor_urls[:5]):
        base_price = 29 + (index * 10)
        signals.append(
            CompetitorSignal(
                competitor_name=_display_name_from_url(str(url)),
                highlights=[
                    "Updated hero messaging for conversion",
                    "Shipping policy changed to 2-day delivery",
                ],
                prices=[f"Core offer: ${base_price}", f"Pro offer: ${base_price + 24}"],
                promotions=["Limited-time offer detected on landing page"],
            )
        )
    return signals


def _mock_review_guardian(config: OnboardingConfig) -> list[ReviewSignal]:
    now = datetime.now(timezone.utc)
    return [
        ReviewSignal(
            reviewer="Alex P.",
            rating=5,
            text=f"Loved the experience with {config.business_name}.",
            date=(now - timedelta(days=1)).date().isoformat(),
            reply_suggestion="Thanks Alex. We appreciate your support and look forward to seeing you again soon.",
        ),
        ReviewSignal(
            reviewer="Jordan K.",
            rating=3,
            text="Great service but checkout felt slow during peak hours.",
            date=(now - timedelta(days=2)).date().isoformat(),
            reply_suggestion="Thanks for the feedback. We are improving peak-hour staffing to reduce wait times.",
        ),
        ReviewSignal(
            reviewer="Chris M.",
            rating=4,
            text="Strong value for price. Would recommend.",
            date=(now - timedelta(days=3)).date().isoformat(),
            reply_suggestion="Thank you Chris. Glad you found great value and we appreciate the recommendation.",
        ),
    ]


def _mock_mention_tracker(config: OnboardingConfig) -> list[MentionSignal]:
    keyword = config.tracking_keywords[0] if config.tracking_keywords else config.brand_name
    now = datetime.now(timezone.utc)
    return [
        MentionSignal(
            source="Reddit",
            title=f"Users discussing {keyword} alternatives and recommendations",
            sentiment="neutral",
            engagement="124 comments",
            detected_at=(now - timedelta(hours=3)).isoformat(),
        ),
        MentionSignal(
            source="X / Twitter",
            title=f"{config.brand_name} campaign mentioned in creator thread",
            sentiment="positive",
            engagement="2.3K views",
            detected_at=(now - timedelta(hours=4)).isoformat(),
        ),
        MentionSignal(
            source="Industry Blog",
            title="Opinion piece flags customer support response times",
            sentiment="negative",
            engagement="Trending in niche",
            detected_at=(now - timedelta(hours=8)).isoformat(),
        ),
    ]


def _mock_opportunity_hunter(config: OnboardingConfig) -> list[OpportunitySignal]:
    now = datetime.now(timezone.utc)
    return [
        OpportunitySignal(
            platform="Grants Portal",
            title=f"{config.industry.title()} Innovation Grant",
            summary="Funding support for growth-stage marketing technology adoption.",
            value="$25,000",
            deadline=(now + timedelta(days=12)).date().isoformat(),
            action_label="Prepare Application",
        ),
        OpportunitySignal(
            platform="Creator Marketplace",
            title="Sponsored collaboration request in your niche",
            summary="Mid-tier brand partnership with performance bonus.",
            value="$3,500",
            deadline=(now + timedelta(days=7)).date().isoformat(),
            action_label="Draft Pitch",
        ),
        OpportunitySignal(
            platform="B2B Partnerships",
            title="Co-marketing webinar invitation",
            summary="Joint promotion with compatible audience and list swap.",
            value="Projected 900 qualified leads",
            deadline=(now + timedelta(days=20)).date().isoformat(),
            action_label="Contact Partner",
        ),
    ]


def _import_nova_act() -> Any:
    from nova_act import NovaAct  # type: ignore

    return NovaAct


def _normalize_list(payload: Any, model_type: type) -> list:
    if payload is None:
        return []
    if not isinstance(payload, list):
        payload = [payload]

    normalized = []
    for item in payload:
        try:
            normalized.append(model_type.model_validate(item))
        except ValidationError:
            continue
    return normalized


def _run_nova_with_schema(
    starting_page: str,
    prompt: str,
    schema: Any,
    browser_backend: str = "local",
    agentcore_browser_region: str = "us-east-1",
) -> Any:
    NovaAct = _import_nova_act()
    resolved_backend = browser_backend.lower().strip()
    stage = "init"

    try:
        if schema is None:
            nova_schema = None
        elif isinstance(schema, dict):
            nova_schema = schema
        else:
            # Nova Act expects JSONSchema mapping, not Python typing objects.
            nova_schema = TypeAdapter(schema).json_schema()

        if resolved_backend == "agentcore":
            # Use AgentCore Browser remote session so Lambda does not run local Chromium.
            from bedrock_agentcore.tools.browser_client import browser_session  # type: ignore

            region = agentcore_browser_region or os.getenv("AWS_REGION", "us-east-1")
            stage = "browser_session"
            with browser_session(region) as client:
                stage = "generate_ws_headers"
                ws_url, headers = client.generate_ws_headers()
                stage = "nova_session_start"
                with NovaAct(
                    starting_page=starting_page,
                    cdp_endpoint_url=ws_url,
                    cdp_headers=headers,
                    cdp_use_existing_page=False,
                ) as nova:
                    stage = "nova_act"
                    response = nova.act(prompt, schema=nova_schema)
        else:
            stage = "nova_session_start"
            with NovaAct(starting_page=starting_page) as nova:
                stage = "nova_act"
                response = nova.act(prompt, schema=nova_schema)
        return getattr(response, "parsed_response", response)
    except Exception as exc:  # noqa: BLE001
        error_text = str(exc)
        normalized_error_text = error_text.lower()
        recoverable_markers = (
            "humanvalidationerror",
            "information unavailable",
            "does not have the credentials",
            "task cannot be completed because the user does not have the credentials",
            "competitor intelligence is not available on the page",
            "agent_guardrails_triggered",
            "blocked by guardrails",
        )
        if any(marker in normalized_error_text for marker in recoverable_markers):
            # Real agent execution happened, but target sites required login/captcha
            # or an allowed-by-policy guardrail prevented extraction.
            # Return an empty result instead of synthetic mock fallback data.
            return []
        raise RuntimeError(f"nova_run_failed(stage={stage}, backend={resolved_backend}): {type(exc).__name__}: {exc}") from exc


def _live_competitor_scout(
    config: OnboardingConfig,
    max_links: int = 3,
    browser_backend: str = "local",
    agentcore_browser_region: str = "us-east-1",
) -> list[CompetitorSignal]:
    urls = [str(item) for item in config.competitor_urls[:max_links]]
    if not urls:
        return []

    merged: list[CompetitorSignal] = []
    baseline_context = _brand_website_baseline_context(
        config,
        browser_backend=browser_backend,
        agentcore_browser_region=agentcore_browser_region,
    )
    for url in urls:
        prompt = (
            "Extract competitor intelligence from this page. "
            "Return a list with competitor_name, highlights, prices, and promotions. "
            "In highlights, include concrete messaging/offer differences versus the baseline business context if provided. "
            f"{baseline_context}"
        )
        result = _run_nova_with_schema(
            url,
            prompt,
            list[CompetitorSignal],
            browser_backend=browser_backend,
            agentcore_browser_region=agentcore_browser_region,
        )
        parsed = _normalize_list(result, CompetitorSignal)
        if not parsed:
            parsed = [
                CompetitorSignal(
                    competitor_name=_display_name_from_url(url),
                    highlights=["Detected updates on landing page"],
                    prices=["Price information needs manual verification"],
                    promotions=["Promotion scan completed"],
                )
            ]
        merged.extend(parsed)
    return merged


def _brand_website_baseline_context(
    config: OnboardingConfig,
    browser_backend: str = "local",
    agentcore_browser_region: str = "us-east-1",
) -> str:
    website_url = (config.website_url or "").strip()
    if not website_url:
        return (
            f"Business context: brand={config.brand_name}, industry={config.industry}, "
            f"location={config.location}, audience={config.target_audience}."
        )

    prompt = (
        "Analyze this business website and return baseline context for competitor comparison. "
        "Extract primary_offer, core_products, pricing_clarity, positioning, and target_audience."
    )
    try:
        raw = _run_nova_with_schema(
            website_url,
            prompt,
            BrandWebsiteBaseline,
            browser_backend=browser_backend,
            agentcore_browser_region=agentcore_browser_region,
        )
        parsed = BrandWebsiteBaseline.model_validate(raw)
    except Exception:
        parsed = None

    if parsed is None:
        return (
            f"Business context: website={website_url}, brand={config.brand_name}, industry={config.industry}, "
            f"location={config.location}, audience={config.target_audience}."
        )

    core_products = ", ".join(parsed.core_products[:4]) if parsed.core_products else "not specified"
    return (
        "Baseline business context for comparison: "
        f"website={website_url}; "
        f"primary_offer={parsed.primary_offer or 'not specified'}; "
        f"core_products={core_products}; "
        f"pricing_clarity={parsed.pricing_clarity or 'not specified'}; "
        f"positioning={parsed.positioning or 'not specified'}; "
        f"target_audience={parsed.target_audience or config.target_audience or 'not specified'}; "
        f"industry={config.industry}; location={config.location}."
    )


def _live_review_guardian(
    config: OnboardingConfig,
    browser_backend: str = "local",
    agentcore_browser_region: str = "us-east-1",
) -> list[ReviewSignal]:
    search_url = f"https://www.google.com/search?q={quote_plus(config.business_name + ' reviews')}"
    prompt = (
        "Find the latest customer reviews for this business and return up to 5 entries with "
        "reviewer, rating (1-5), text, date, and reply_suggestion."
    )
    result = _run_nova_with_schema(
        search_url,
        prompt,
        list[ReviewSignal],
        browser_backend=browser_backend,
        agentcore_browser_region=agentcore_browser_region,
    )
    return _normalize_list(result, ReviewSignal)


def _live_mention_tracker(
    config: OnboardingConfig,
    browser_backend: str = "local",
    agentcore_browser_region: str = "us-east-1",
) -> list[MentionSignal]:
    keyword = config.tracking_keywords[0] if config.tracking_keywords else config.brand_name
    search_url = f"https://www.reddit.com/search/?q={quote_plus(keyword)}"
    prompt = (
        f"Track the latest online mentions for {config.brand_name}. "
        "Return top mentions with source, title, sentiment, engagement, detected_at."
    )
    result = _run_nova_with_schema(
        search_url,
        prompt,
        list[MentionSignal],
        browser_backend=browser_backend,
        agentcore_browser_region=agentcore_browser_region,
    )
    return _normalize_list(result, MentionSignal)


def _live_opportunity_hunter(
    config: OnboardingConfig,
    browser_backend: str = "local",
    agentcore_browser_region: str = "us-east-1",
) -> list[OpportunitySignal]:
    search_url = "https://www.grants.gov/search-grants"
    prompt = (
        f"Find opportunities relevant to {config.industry} in {config.location}. "
        "Return platform, title, summary, value, deadline, action_label."
    )
    result = _run_nova_with_schema(
        search_url,
        prompt,
        list[OpportunitySignal],
        browser_backend=browser_backend,
        agentcore_browser_region=agentcore_browser_region,
    )
    return _normalize_list(result, OpportunitySignal)


@dataclass
class AgentTaskResult:
    name: str
    data: list
    source: str
    duration_ms: int
    error: str | None = None

    @property
    def metadata(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "duration_ms": self.duration_ms,
            "items": len(self.data),
            "error": self.error,
        }


def _execute_task(name: str, mode: str, live_fn: Any, mock_fn: Any) -> AgentTaskResult:
    started = perf_counter()
    error: str | None = None
    source = "mock"

    try:
        if mode == "mock":
            data = mock_fn()
            source = "mock"
        elif mode == "live":
            data = live_fn()
            source = "live"
        else:  # hybrid
            try:
                data = live_fn()
                source = "live"
            except Exception as exc:  # noqa: BLE001
                data = mock_fn()
                source = "mock_fallback"
                error = str(exc)
    except Exception as exc:  # noqa: BLE001
        if mode == "live":
            data = mock_fn()
            source = "live_fallback"
        else:
            data = mock_fn()
            source = "mock_fallback"
        error = str(exc)

    duration_ms = int((perf_counter() - started) * 1000)
    return AgentTaskResult(name=name, data=data, source=source, duration_ms=duration_ms, error=error)


def run_all_agents(
    config: OnboardingConfig,
    mode: str = "mock",
    nova_act_max_links: int = 3,
    nova_browser_backend: str = "local",
    agentcore_browser_region: str = "us-east-1",
) -> tuple[AgentOutput, dict[str, dict[str, Any]]]:
    resolved_mode = mode.lower().strip()
    if resolved_mode not in {"mock", "hybrid", "live"}:
        resolved_mode = "mock"

    def competitor_task() -> AgentTaskResult:
        return _execute_task(
            name="competitor_scout",
            mode=resolved_mode,
            live_fn=lambda: _live_competitor_scout(
                config,
                max_links=nova_act_max_links,
                browser_backend=nova_browser_backend,
                agentcore_browser_region=agentcore_browser_region,
            ),
            mock_fn=lambda: _mock_competitor_scout(config),
        )

    def review_task() -> AgentTaskResult:
        return _execute_task(
            name="review_guardian",
            mode=resolved_mode,
            live_fn=lambda: _live_review_guardian(
                config,
                browser_backend=nova_browser_backend,
                agentcore_browser_region=agentcore_browser_region,
            ),
            mock_fn=lambda: _mock_review_guardian(config),
        )

    def mention_task() -> AgentTaskResult:
        return _execute_task(
            name="mention_tracker",
            mode=resolved_mode,
            live_fn=lambda: _live_mention_tracker(
                config,
                browser_backend=nova_browser_backend,
                agentcore_browser_region=agentcore_browser_region,
            ),
            mock_fn=lambda: _mock_mention_tracker(config),
        )

    def opportunity_task() -> AgentTaskResult:
        return _execute_task(
            name="opportunity_hunter",
            mode=resolved_mode,
            live_fn=lambda: _live_opportunity_hunter(
                config,
                browser_backend=nova_browser_backend,
                agentcore_browser_region=agentcore_browser_region,
            ),
            mock_fn=lambda: _mock_opportunity_hunter(config),
        )

    max_workers = 1 if resolved_mode == "live" else 4
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            "competitor_scout": executor.submit(competitor_task),
            "review_guardian": executor.submit(review_task),
            "mention_tracker": executor.submit(mention_task),
            "opportunity_hunter": executor.submit(opportunity_task),
        }

    task_results = {name: future.result() for name, future in futures.items()}

    output = AgentOutput(
        competitor_scout=task_results["competitor_scout"].data,
        review_guardian=task_results["review_guardian"].data,
        mention_tracker=task_results["mention_tracker"].data,
        opportunity_hunter=task_results["opportunity_hunter"].data,
    )

    metadata = {
        "mode": resolved_mode,
        "tasks": {name: result.metadata for name, result in task_results.items()},
    }
    return output, metadata
