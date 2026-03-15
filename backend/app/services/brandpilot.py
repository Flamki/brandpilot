from __future__ import annotations

import os
from datetime import datetime, timezone
from threading import Lock
from uuid import uuid4

from app.config import Settings
from app.models import (
    DashboardPayload,
    NotificationPreferences,
    OnboardingConfig,
    Persona,
    RunResponse,
    RunSummary,
    SocialConnection,
    StrategyPlan,
    TimelineCreateRequest,
    TimelineItem,
    TimelineItemPatch,
    TimelinePayload,
    TimelinePreferences,
    TimelineStatus,
)
from app.services.agents import run_all_agents
from app.services.agency_report import generate_agency_report
from app.services.bedrock_digest import BedrockDigestService
from app.services.digest import generate_digest
from app.services.notifications import SnsNotifier
from app.services.strategy import generate_strategy_plan, generate_timeline_items, merge_timeline
from app.services.storage import Storage


def _default_onboarding(user_email: str | None = None) -> OnboardingConfig:
    email = (user_email or "owner@bluebirdcoffee.com").strip() or "owner@bluebirdcoffee.com"
    local_name = email.split("@", 1)[0].replace(".", " ").replace("_", " ").strip() or "Bluebird"
    business_seed = local_name.title()
    return OnboardingConfig(
        business_name=f"{business_seed} Coffee",
        brand_name=business_seed,
        industry="hospitality",
        location="Mumbai",
        target_persona=Persona.SMB,
        competitor_urls=["https://example.com"],
        tracking_keywords=["specialty coffee", "latte art"],
        notification_email=email,
        company_description="Neighborhood specialty coffee brand focused on weekday office crowd.",
        target_audience="Urban professionals and students looking for fast premium coffee.",
        primary_goals=["Increase repeat purchases", "Improve online sentiment", "Boost local awareness"],
        product_catalog=["Espresso blends", "Signature cold brew", "Fresh bakery bundles"],
        social_connections=[
            SocialConnection(platform="Instagram", account_handle="@bluebirdcoffee"),
            SocialConnection(platform="Google Business Profile"),
            SocialConnection(platform="X / Twitter"),
            SocialConnection(platform="Facebook"),
            SocialConnection(platform="Reddit"),
        ],
        notification_preferences=NotificationPreferences(
            digest_enabled=True,
            digest_email=email,
            digest_frequency="weekly",
            alerts_enabled=True,
        ),
        timeline_preferences=TimelinePreferences(timezone="Asia/Kolkata", planning_horizon_days=14),
    )


def _persona_metadata(persona: Persona) -> dict:
    if persona == Persona.SMB:
        return {
            "headline": "Competitors, reviews, and grants at a glance",
            "focus": ["Price intelligence", "Review response", "Local growth opportunities"],
        }
    if persona == Persona.INFLUENCER:
        return {
            "headline": "Brand deals, trend velocity, and creator benchmarks",
            "focus": ["Campaign opportunities", "Hashtag momentum", "Rate positioning"],
        }
    if persona == Persona.STUDIO:
        return {
            "headline": "Project leads, submission calls, and portfolio reach",
            "focus": ["RFP discovery", "Award tracking", "Client reputation"],
        }
    return {
        "headline": "Strategic intelligence across competitors and market shifts",
        "focus": ["Roadmap inference", "PR monitoring", "Partnership opportunities"],
    }


class BrandPilotService:
    def __init__(self, settings: Settings, storage: Storage, user_email: str | None = None):
        self.settings = settings
        self.storage = storage
        self.user_email = (user_email or "").strip()
        self._bedrock = BedrockDigestService(settings) if settings.bedrock_enabled else None
        self._notifier = (
            SnsNotifier(settings) if settings.sns_enabled and settings.sns_topic_arn else None
        )
        self._run_lock = Lock()

    def get_onboarding(self) -> OnboardingConfig:
        config = self.storage.load_onboarding() or _default_onboarding(self.user_email)
        config = self._hydrate_onboarding(config)
        return self._enforce_user_identity(config)

    def save_onboarding(self, config: OnboardingConfig) -> OnboardingConfig:
        config = self._hydrate_onboarding(config)
        config = self._enforce_user_identity(config)
        self.storage.save_onboarding(config)
        if self._notifier is not None:
            try:
                self._notifier.ensure_delivery_target(config)
            except Exception:
                # Do not block onboarding save on notification infra issues.
                pass
        return config

    def run(self, config: OnboardingConfig | None = None) -> RunResponse:
        if not self._run_lock.acquire(blocking=False):
            raise RuntimeError("A run is already in progress. Please wait for it to finish.")

        try:
            active_config = config or self.get_onboarding()
            if self.settings.nova_act_api_key and not os.getenv("NOVA_ACT_API_KEY"):
                os.environ["NOVA_ACT_API_KEY"] = self.settings.nova_act_api_key
            started_at = datetime.now(timezone.utc)
            output, agent_meta = run_all_agents(
                active_config,
                mode=self.settings.resolved_agent_mode,
                nova_act_max_links=self.settings.nova_act_max_links,
                nova_browser_backend=self.settings.nova_browser_backend,
                agentcore_browser_region=self.settings.agentcore_browser_region,
            )
            digest = generate_digest(active_config, output)
            digest_source = "rule_based"
            if self._bedrock is not None:
                digest, used_bedrock = self._bedrock.generate(active_config, output, digest)
                digest_source = "bedrock" if used_bedrock else "rule_based"
            finished_at = datetime.now(timezone.utc)
            total_duration_ms = int((finished_at - started_at).total_seconds() * 1000)

            execution = {
                "digest_source": digest_source,
                "duration_ms": total_duration_ms,
                "agent_runtime": agent_meta,
                "notifications": {"sns_sent": False},
            }

            run = RunResponse(
                run_id=str(uuid4()),
                started_at=started_at,
                finished_at=finished_at,
                output=output,
                digest=digest,
                execution=execution,
            )

            if self._notifier is not None:
                delivery_state = "active"
                if hasattr(self._notifier, "ensure_delivery_target"):
                    try:
                        delivery_state = self._notifier.ensure_delivery_target(active_config)
                    except Exception:
                        delivery_state = "error"

                if delivery_state == "pending_confirmation":
                    run.execution["notifications"]["sns_sent"] = False
                    run.execution["notifications"]["sns_reason"] = "pending_confirmation"
                elif delivery_state in {"disabled", "error"}:
                    run.execution["notifications"]["sns_sent"] = False
                    run.execution["notifications"]["sns_reason"] = (
                        "subscription_sync_failed" if delivery_state == "error" else "disabled"
                    )
                elif self._should_send_sns(run):
                    send_result = self._notifier.send_digest(active_config, run)
                    sent = send_result[0] if isinstance(send_result, tuple) else bool(send_result)
                    run.execution["notifications"]["sns_sent"] = sent
                    run.execution["notifications"]["sns_reason"] = "sent" if sent else "publish_failed"
                else:
                    run.execution["notifications"]["sns_sent"] = False
                    run.execution["notifications"]["sns_reason"] = "cooldown_active"

            self.storage.save_run(run)
            strategy = generate_strategy_plan(active_config, output, digest, run.run_id)
            existing_timeline = self.storage.load_timeline()
            generated_timeline = generate_timeline_items(output, digest)
            timeline = merge_timeline(existing_timeline, generated_timeline, run.run_id)
            self.storage.save_strategy(strategy)
            self.storage.save_timeline(timeline)

            dashboard_metadata = _persona_metadata(active_config.target_persona)
            dashboard_metadata["execution"] = run.execution
            dashboard_metadata["channels_connected"] = sum(
                1 for connection in active_config.social_connections if connection.status.value == "connected"
            )
            dashboard_metadata["channels_total"] = len(active_config.social_connections)
            dashboard_metadata["timeline_items"] = len(timeline.items)
            dashboard_metadata["agency_report"] = generate_agency_report(
                active_config,
                run.output,
                run.digest,
                timeline.items,
            )

            dashboard = DashboardPayload(
                persona=active_config.target_persona,
                last_run_id=run.run_id,
                last_updated=run.finished_at,
                output=run.output,
                digest=run.digest,
                strategy=strategy,
                timeline=timeline.items,
                metadata=dashboard_metadata,
            )
            self.storage.save_dashboard(dashboard)
            return run
        finally:
            self._run_lock.release()

    def _should_send_sns(self, run: RunResponse) -> bool:
        cooldown = max(0, int(self.settings.sns_cooldown_minutes))
        if cooldown <= 0:
            return True

        # Cooldown should apply only relative to the last run that actually
        # delivered SNS, not simply the latest run timestamp.
        recent_runs = self.storage.list_runs(limit=100)
        latest_sent_run = next(
            (
                item
                for item in recent_runs
                if bool(item.execution.get("notifications", {}).get("sns_sent", False))
            ),
            None,
        )
        if latest_sent_run is None:
            return True

        elapsed_minutes = (run.finished_at - latest_sent_run.finished_at).total_seconds() / 60.0
        return elapsed_minutes >= cooldown

    def get_dashboard(self, persona: Persona) -> DashboardPayload:
        dashboard = self.storage.load_dashboard()
        strategy = self.storage.load_strategy()
        timeline = self.storage.load_timeline()
        if dashboard is None:
            config = self.get_onboarding()
            mock_output = run_all_agents(config, mode="mock")[0]
            metadata = _persona_metadata(persona)
            metadata["execution"] = {
                "digest_source": "rule_based",
                "agent_runtime": {"mode": "mock"},
                "notifications": {"sns_sent": False},
            }
            metadata["channels_connected"] = sum(
                1 for connection in config.social_connections if connection.status.value == "connected"
            )
            metadata["channels_total"] = len(config.social_connections)
            metadata["timeline_items"] = len(timeline.items) if timeline else 0
            metadata["agency_report"] = generate_agency_report(
                config,
                mock_output,
                None,
                timeline.items if timeline else [],
            )
            return DashboardPayload(
                persona=persona,
                output=mock_output,
                strategy=strategy,
                timeline=(timeline.items if timeline else []),
                metadata=metadata,
            )

        # Re-map metadata for selected persona while preserving latest data.
        existing_execution = dashboard.metadata.get("execution")
        dashboard.persona = persona
        dashboard.metadata = _persona_metadata(persona)
        if existing_execution is not None:
            dashboard.metadata["execution"] = existing_execution
        if strategy is not None:
            dashboard.strategy = strategy
        if timeline is not None:
            dashboard.timeline = timeline.items
        config = self.get_onboarding()
        dashboard.metadata["channels_connected"] = sum(
            1 for connection in config.social_connections if connection.status.value == "connected"
        )
        dashboard.metadata["channels_total"] = len(config.social_connections)
        dashboard.metadata["timeline_items"] = len(dashboard.timeline)
        dashboard.metadata["agency_report"] = generate_agency_report(
            config,
            dashboard.output,
            dashboard.digest,
            dashboard.timeline,
        )
        return dashboard

    def get_latest_run(self) -> RunResponse | None:
        return self.storage.load_latest_run()

    def get_recent_runs(self, limit: int = 12) -> list[RunSummary]:
        runs = self.storage.list_runs(limit=max(1, min(limit, 50)))
        summaries: list[RunSummary] = []
        for run in runs:
            task_meta = run.execution.get("agent_runtime", {}).get("tasks", {})
            signals_total = sum(int(item.get("items", 0)) for item in task_meta.values())
            summaries.append(
                RunSummary(
                    run_id=run.run_id,
                    started_at=run.started_at,
                    finished_at=run.finished_at,
                    duration_ms=int(run.execution.get("duration_ms", 0)),
                    digest_source=str(run.execution.get("digest_source", "rule_based")),
                    agent_mode=str(run.execution.get("agent_runtime", {}).get("mode", "mock")),
                    signals_total=signals_total,
                    sns_sent=bool(run.execution.get("notifications", {}).get("sns_sent", False)),
                    sns_reason=str(run.execution.get("notifications", {}).get("sns_reason", "not_attempted")),
                )
            )
        return summaries

    def get_digest_delivery_status(self) -> dict[str, str]:
        config = self.get_onboarding()
        target_email = (
            (config.notification_preferences.digest_email if config.notification_preferences else "")
            or config.notification_email
            or ""
        ).strip()
        if not self.settings.sns_enabled or self._notifier is None:
            return {"status": "disabled", "target_email": target_email}
        try:
            state = self._notifier.ensure_delivery_target(config)
            return {"status": state, "target_email": target_email}
        except Exception:
            return {"status": "error", "target_email": target_email}

    def get_latest_strategy(self) -> StrategyPlan | None:
        return self.storage.load_strategy()

    def get_timeline(self) -> TimelinePayload:
        return self.storage.load_timeline() or TimelinePayload(items=[])

    def save_timeline(self, payload: TimelinePayload) -> TimelinePayload:
        payload.generated_at = datetime.now(timezone.utc)
        self.storage.save_timeline(payload)
        dashboard = self.storage.load_dashboard()
        if dashboard is not None:
            dashboard.timeline = payload.items
            dashboard.metadata["timeline_items"] = len(payload.items)
            self.storage.save_dashboard(dashboard)
        return payload

    def add_timeline_item(self, request: TimelineCreateRequest) -> TimelineItem:
        timeline = self.get_timeline()
        now = datetime.now(timezone.utc)
        item = TimelineItem(
            id=f"tl-{uuid4()}",
            title=request.title,
            description=request.description,
            due_date=request.due_date,
            owner=request.owner,
            status=TimelineStatus.TODO,
            priority=request.priority,
            source="user_manual",
            notes=request.notes,
            created_at=now,
            updated_at=now,
        )
        timeline.items.append(item)
        timeline.generated_at = now
        self.save_timeline(timeline)
        return item

    def update_timeline_item(self, item_id: str, patch: TimelineItemPatch) -> TimelineItem:
        timeline = self.get_timeline()
        now = datetime.now(timezone.utc)
        target: TimelineItem | None = None
        for item in timeline.items:
            if item.id == item_id:
                target = item
                break

        if target is None:
            raise KeyError(item_id)

        updates = patch.model_dump(exclude_none=True)
        for field_name, value in updates.items():
            setattr(target, field_name, value)
        target.updated_at = now

        timeline.generated_at = now
        self.save_timeline(timeline)
        return target

    @staticmethod
    def _hydrate_onboarding(config: OnboardingConfig) -> OnboardingConfig:
        if config.notification_preferences is None:
            config.notification_preferences = NotificationPreferences(
                digest_enabled=True,
                digest_email=config.notification_email,
                digest_frequency="weekly",
                alerts_enabled=True,
            )
        elif not config.notification_preferences.digest_email:
            config.notification_preferences.digest_email = config.notification_email

        if config.timeline_preferences is None:
            config.timeline_preferences = TimelinePreferences(timezone="UTC", planning_horizon_days=14)

        if not config.social_connections:
            config.social_connections = [
                SocialConnection(platform="Instagram"),
                SocialConnection(platform="Google Business Profile"),
                SocialConnection(platform="X / Twitter"),
                SocialConnection(platform="Facebook"),
            ]
        return config

    def _enforce_user_identity(self, config: OnboardingConfig) -> OnboardingConfig:
        # Workspace notification identity is bound to authenticated account email.
        if not self.user_email:
            return config
        login_email = self.user_email.strip().lower()
        if not login_email:
            return config
        config.notification_email = login_email
        if config.notification_preferences is None:
            config.notification_preferences = NotificationPreferences(
                digest_enabled=True,
                digest_email=login_email,
                digest_frequency="weekly",
                alerts_enabled=True,
            )
        else:
            config.notification_preferences.digest_email = login_email
        return config
