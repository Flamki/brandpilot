from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.models import OnboardingConfig, RunResponse
from app.services.aws_clients import create_boto3_session
from app.services.agency_report import generate_agency_report

logger = logging.getLogger(__name__)


@dataclass
class SnsNotifier:
    settings: Settings

    def __post_init__(self) -> None:
        session = create_boto3_session(self.settings)
        self.client = session.client("sns")

    def send_digest(self, config: OnboardingConfig, run: RunResponse) -> bool:
        if not self.settings.sns_enabled or not self.settings.sns_topic_arn:
            return False

        message = self._build_digest_message(config, run)
        try:
            self.client.publish(
                TopicArn=self.settings.sns_topic_arn,
                Subject=self.settings.sns_message_subject,
                Message=message,
            )
            return True
        except (ClientError, BotoCoreError):
            logger.exception("SNS digest publish failed")
            return False

    def ensure_delivery_target(self, config: OnboardingConfig) -> str:
        """Ensure SNS email delivery is aligned to onboarding email.

        Returns:
            - "active": target email is subscribed and confirmed.
            - "pending_confirmation": subscription was created or still pending confirmation.
            - "disabled": SNS not configured or no target email.
            - "error": failed to sync subscriptions.
        """
        if not self.settings.sns_enabled or not self.settings.sns_topic_arn:
            return "disabled"

        target_email = (
            (config.notification_preferences.digest_email if config.notification_preferences else "")
            or config.notification_email
            or ""
        ).strip()
        if not target_email:
            return "disabled"

        try:
            subscriptions = self._list_topic_subscriptions()
            target_lower = target_email.lower()
            target_matches = [
                sub
                for sub in subscriptions
                if str(sub.get("Protocol", "")).lower() == "email"
                and str(sub.get("Endpoint", "")).strip().lower() == target_lower
            ]

            has_confirmed = any(
                (arn := str(sub.get("SubscriptionArn", "")).strip())
                and arn not in {"PendingConfirmation", "Deleted"}
                for sub in target_matches
            )
            has_pending = any(
                str(sub.get("SubscriptionArn", "")).strip() == "PendingConfirmation"
                for sub in target_matches
            )

            if has_confirmed:
                return "active"

            if not target_matches:
                self.client.subscribe(
                    TopicArn=self.settings.sns_topic_arn,
                    Protocol="email",
                    Endpoint=target_email,
                    ReturnSubscriptionArn=True,
                )
                return "pending_confirmation"

            if has_pending:
                return "pending_confirmation"

            # Fallback safety: if matches exist but are neither confirmed nor pending
            # (e.g. all deleted), ask user to confirm via new subscription.
            self.client.subscribe(
                TopicArn=self.settings.sns_topic_arn,
                Protocol="email",
                Endpoint=target_email,
                ReturnSubscriptionArn=True,
            )
            return "pending_confirmation"
        except (ClientError, BotoCoreError):
            logger.exception("SNS subscription sync failed")
            return "error"

    def _list_topic_subscriptions(self) -> list[dict]:
        subscriptions: list[dict] = []
        token: str | None = None
        while True:
            kwargs = {"TopicArn": self.settings.sns_topic_arn}
            if token:
                kwargs["NextToken"] = token
            response = self.client.list_subscriptions_by_topic(**kwargs)
            subscriptions.extend(response.get("Subscriptions", []))
            token = response.get("NextToken")
            if not token:
                break
        return subscriptions

    @staticmethod
    def _build_digest_message(config: OnboardingConfig, run: RunResponse) -> str:
        digest = run.digest
        priorities = "\n".join(f"- {item}" for item in digest.priorities) or "- No urgent priorities"
        opportunities = "\n".join(f"- {item}" for item in digest.opportunities) or "- No new opportunities"
        risks = "\n".join(f"- {item}" for item in digest.risk_alerts) or "- No critical risks"
        agency = generate_agency_report(config, run.output, digest, [])
        competitor_intel = agency.get("competitor_intelligence", {})
        brand_health = agency.get("brand_health", {})
        market_ops = agency.get("market_opportunities", {})
        action_plan = agency.get("action_plan", {})
        scoring_profile = agency.get("scoring_profile", {})

        competitor_block = (
            "\n".join(
                [
                    f"- Pricing: {line}"
                    for line in list(competitor_intel.get("pricing_changes", []))[:2]
                ]
                + [
                    f"- Offers: {line}"
                    for line in list(competitor_intel.get("new_offers", []))[:2]
                ]
                + [
                    f"- Website: {line}"
                    for line in list(competitor_intel.get("website_changes", []))[:2]
                ]
            )
            or "- No competitor intelligence captured in this run"
        )
        sentiment_score = int(brand_health.get("sentiment_score", 0) or 0)
        review_stats = brand_health.get("reviews", {}) if isinstance(brand_health, dict) else {}
        mention_stats = brand_health.get("mentions", {}) if isinstance(brand_health, dict) else {}
        brand_health_block = (
            f"- Sentiment score: {sentiment_score}/100\n"
            f"- Reviews: {review_stats.get('total', 0)} total "
            f"({review_stats.get('positive', 0)} positive / {review_stats.get('negative', 0)} negative)\n"
            f"- Mentions: {mention_stats.get('total', 0)} total "
            f"({mention_stats.get('positive', 0)} positive / {mention_stats.get('negative', 0)} negative)"
        )
        opportunities_block = "\n".join(
            f"- {line}" for line in list(market_ops.get("grants_or_funding", []))[:2]
        ) or "- No grants/funding opportunities captured"
        trend_block = "\n".join(
            f"- {line}" for line in list(market_ops.get("trending_topics", []))[:2]
        ) or "- No trend opportunity captured"
        gap_block = "\n".join(
            f"- {line}" for line in list(market_ops.get("competitor_gaps", []))[:2]
        ) or "- No competitor gaps captured"
        weekly_actions = list(action_plan.get("this_week", []))
        action_block_lines: list[str] = []
        for item in weekly_actions[:5]:
            if not isinstance(item, dict):
                continue
            action_block_lines.append(
                (
                    f"- [{item.get('priority_score', 0)}/100] {item.get('title', 'Action')} "
                    f"(Owner: {item.get('owner', 'Team')}, Due: {item.get('due_date', 'This week')})"
                )
            )
        action_block = "\n".join(action_block_lines) or "- No weekly actions generated"
        task_meta = run.execution.get("agent_runtime", {}).get("tasks", {})
        signals_total = (
            len(run.output.competitor_scout)
            + len(run.output.review_guardian)
            + len(run.output.mention_tracker)
            + len(run.output.opportunity_hunter)
        )
        source_values = [str(item.get("source", "unknown")).lower() for item in task_meta.values()]
        fallback_tasks = sum(1 for value in source_values if "fallback" in value)
        live_tasks = sum(1 for value in source_values if value == "live")
        mock_tasks = sum(1 for value in source_values if value == "mock")
        if fallback_tasks > 0:
            data_quality = f"Mixed ({live_tasks} live / {fallback_tasks} fallback / {mock_tasks} mock)"
        elif live_tasks > 0 and mock_tasks == 0:
            data_quality = "Live"
        elif mock_tasks > 0 and live_tasks == 0:
            data_quality = "Demo/Mock"
        else:
            data_quality = "Unknown"
        duration_ms = int(run.execution.get("duration_ms", 0))
        total_value = sum(SnsNotifier._extract_money(item.value) for item in run.output.opportunity_hunter)
        pipeline_text = SnsNotifier._fmt_money(total_value) if total_value > 0 else "$0"
        confidence = SnsNotifier._execution_confidence(
            live_tasks=live_tasks,
            fallback_tasks=fallback_tasks,
            mock_tasks=mock_tasks,
            signals_total=signals_total,
            risk_count=len(digest.risk_alerts),
        )
        pressure = SnsNotifier._pressure_level(
            risks=len(digest.risk_alerts),
            opportunities=len(run.output.opportunity_hunter),
            competitors=len(run.output.competitor_scout),
        )
        immediate_plan = "\n".join(f"- {line}" for line in digest.priorities[:3]) or "- No immediate plan generated"
        week_plan = "\n".join(f"- {line}" for line in digest.opportunities[:3]) or "- No weekly opportunities identified"
        top_risk = digest.risk_alerts[0] if digest.risk_alerts else "No critical risk"

        return (
            f"BrandPilot Weekly Digest for {config.business_name}\n"
            f"Generated at: {digest.generated_at.isoformat()}\n\n"
            f"Run Metrics\n"
            f"- Run ID: {run.run_id[:8]}\n"
            f"- Scan duration: {duration_ms} ms\n"
            f"- Total signals: {signals_total}\n"
            f"- Competitors: {len(run.output.competitor_scout)} | Reviews: {len(run.output.review_guardian)} | Mentions: {len(run.output.mention_tracker)} | Opportunities: {len(run.output.opportunity_hunter)}\n"
            f"- Data quality: {data_quality}\n\n"
            f"Executive Scorecard\n"
            f"- Execution confidence: {confidence}%\n"
            f"- Market pressure: {pressure}\n"
            f"- Opportunity pipeline: {pipeline_text}\n"
            f"- Primary risk focus: {top_risk}\n\n"
            f"Scoring Model\n"
            f"- Profile: {scoring_profile.get('profile_name', 'General Growth')}\n"
            f"- Industry: {scoring_profile.get('industry', config.industry)}\n"
            f"- Weights: impact {scoring_profile.get('weights', {}).get('impact', 0.62)} / urgency {scoring_profile.get('weights', {}).get('urgency', 0.38)}\n\n"
            f"1. Competitor Intelligence\n{competitor_block}\n\n"
            f"2. Your Brand Health\n{brand_health_block}\n\n"
            f"3. Market Opportunities\n"
            f"Funding / Grants\n{opportunities_block}\n"
            f"Trending topics\n{trend_block}\n"
            f"Gaps competitors aren't filling\n{gap_block}\n\n"
            f"4. Action Plan (This Week, prioritized by impact and urgency)\n{action_block}\n\n"
            f"Headline\n{digest.headline}\n\n"
            f"Priority Actions\n{priorities}\n\n"
            f"Next 48 Hours\n{immediate_plan}\n\n"
            f"Opportunities\n{opportunities}\n\n"
            f"Next 7 Days\n{week_plan}\n\n"
            f"Risk Alerts\n{risks}\n"
        )

    @staticmethod
    def _extract_money(value: str) -> float:
        raw = (value or "").replace(",", "").strip().lower()
        if not raw:
            return 0.0
        match = re.search(r"(\d+(?:\.\d+)?)\s*([kmb])?", raw)
        if not match:
            return 0.0
        amount = float(match.group(1))
        suffix = (match.group(2) or "").lower()
        if suffix == "k":
            amount *= 1_000
        elif suffix == "m":
            amount *= 1_000_000
        elif suffix == "b":
            amount *= 1_000_000_000
        return amount

    @staticmethod
    def _fmt_money(amount: float) -> str:
        if amount >= 1_000_000_000:
            return f"${amount / 1_000_000_000:.1f}B"
        if amount >= 1_000_000:
            return f"${amount / 1_000_000:.1f}M"
        if amount >= 1_000:
            return f"${amount / 1_000:.1f}K"
        return f"${amount:.0f}"

    @staticmethod
    def _execution_confidence(
        *,
        live_tasks: int,
        fallback_tasks: int,
        mock_tasks: int,
        signals_total: int,
        risk_count: int,
    ) -> int:
        score = 52
        score += min(18, signals_total * 3)
        score += live_tasks * 5
        score -= fallback_tasks * 4
        score -= mock_tasks * 6
        score -= min(16, risk_count * 3)
        return max(25, min(96, score))

    @staticmethod
    def _pressure_level(*, risks: int, opportunities: int, competitors: int) -> str:
        score = (risks * 12) + (competitors * 5) + (3 if opportunities == 0 else 0)
        if score >= 40:
            return "High"
        if score >= 22:
            return "Elevated"
        return "Controlled"
