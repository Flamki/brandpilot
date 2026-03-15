from pathlib import Path

from app.config import Settings
from app.models import Persona, TimelineItemPatch, TimelineStatus
from app.services.brandpilot import BrandPilotService
from app.services.storage import LocalStorage


class _NotifierStub:
    def __init__(self) -> None:
        self.calls = 0

    def send_digest(self, config, run) -> bool:  # noqa: ANN001, ANN201
        self.calls += 1
        return True


class _NotifierPendingThenActive:
    def __init__(self) -> None:
        self.calls = 0
        self.ensure_calls = 0

    def ensure_delivery_target(self, config):  # noqa: ANN001, ANN201
        self.ensure_calls += 1
        if self.ensure_calls == 1:
            return "pending_confirmation"
        return "active"

    def send_digest(self, config, run) -> bool:  # noqa: ANN001, ANN201
        self.calls += 1
        return True


def test_brandpilot_run_includes_execution_metadata(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=False,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)

    run = service.run()

    assert run.execution["agent_runtime"]["mode"] == "mock"
    assert run.execution["digest_source"] == "rule_based"
    assert run.execution["notifications"]["sns_sent"] is False

    dashboard = service.get_dashboard(Persona.SMB)
    assert dashboard.metadata["execution"]["digest_source"] == "rule_based"


def test_brandpilot_recent_runs_summary(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=False,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)

    service.run()
    service.run()

    runs = service.get_recent_runs(limit=5)

    assert len(runs) == 2
    assert runs[0].signals_total >= 1
    assert runs[0].agent_mode == "mock"


def test_brandpilot_run_generates_strategy_and_timeline(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=False,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)

    run = service.run()
    strategy = service.get_latest_strategy()
    timeline = service.get_timeline()

    assert strategy is not None
    assert strategy.run_id == run.run_id
    assert strategy.market_summary
    assert len(timeline.items) > 0
    assert timeline.run_id == run.run_id


def test_brandpilot_timeline_item_patch_persists(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=False,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)

    service.run()
    timeline = service.get_timeline()
    item = timeline.items[0]

    patched = service.update_timeline_item(
        item.id,
        TimelineItemPatch(status=TimelineStatus.IN_PROGRESS, notes="Owner started execution"),
    )
    refreshed = service.get_timeline()
    refreshed_item = [value for value in refreshed.items if value.id == item.id][0]

    assert patched.status == TimelineStatus.IN_PROGRESS
    assert refreshed_item.status == TimelineStatus.IN_PROGRESS
    assert refreshed_item.notes == "Owner started execution"


def test_brandpilot_concurrent_run_guard(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=False,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)

    acquired = service._run_lock.acquire(blocking=False)
    try:
        assert acquired is True
        try:
            service.run()
            assert False, "Expected concurrent run guard to reject a second run"
        except RuntimeError as exc:
            assert "already in progress" in str(exc)
    finally:
        if acquired:
            service._run_lock.release()


def test_brandpilot_sns_cooldown_prevents_spam(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=True,
        sns_topic_arn="arn:aws:sns:us-east-1:123456789012:test-topic",
        sns_cooldown_minutes=60,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)
    notifier = _NotifierStub()
    service._notifier = notifier

    first = service.run()
    second = service.run()

    assert first.execution["notifications"]["sns_sent"] is True
    assert second.execution["notifications"]["sns_sent"] is False
    assert second.execution["notifications"]["sns_reason"] == "cooldown_active"
    assert notifier.calls == 1


def test_brandpilot_sns_cooldown_ignores_pending_confirmation_runs(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=True,
        sns_topic_arn="arn:aws:sns:us-east-1:123456789012:test-topic",
        sns_cooldown_minutes=60,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)
    notifier = _NotifierPendingThenActive()
    service._notifier = notifier

    first = service.run()
    second = service.run()

    assert first.execution["notifications"]["sns_sent"] is False
    assert first.execution["notifications"]["sns_reason"] == "pending_confirmation"
    assert second.execution["notifications"]["sns_sent"] is True
    assert second.execution["notifications"]["sns_reason"] == "sent"
    assert notifier.calls == 1


def test_brandpilot_enforces_logged_in_email_for_notifications(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=False,
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage, user_email="owner@example.com")

    config = service.get_onboarding()
    config.notification_email = "other@example.com"
    if config.notification_preferences is not None:
        config.notification_preferences.digest_email = "other@example.com"

    saved = service.save_onboarding(config)

    assert saved.notification_email == "owner@example.com"
    assert saved.notification_preferences is not None
    assert saved.notification_preferences.digest_email == "owner@example.com"


def test_brandpilot_digest_delivery_status_reflects_notifier_state(tmp_path: Path):
    settings = Settings(
        data_dir=tmp_path,
        agent_mode="mock",
        bedrock_enabled=False,
        sns_enabled=True,
        sns_topic_arn="arn:aws:sns:us-east-1:123456789012:test-topic",
    )
    storage = LocalStorage(data_dir=tmp_path)
    service = BrandPilotService(settings=settings, storage=storage)
    notifier = _NotifierPendingThenActive()
    service._notifier = notifier

    first = service.get_digest_delivery_status()
    second = service.get_digest_delivery_status()

    assert first["status"] == "pending_confirmation"
    assert second["status"] == "active"
