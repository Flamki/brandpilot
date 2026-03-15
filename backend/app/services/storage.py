from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.models import DashboardPayload, OnboardingConfig, RunResponse, StrategyPlan, TimelinePayload
from app.services.aws_clients import create_boto3_session_from_values


class Storage(Protocol):
    def save_onboarding(self, config: OnboardingConfig) -> None:
        ...

    def load_onboarding(self) -> OnboardingConfig | None:
        ...

    def save_run(self, run: RunResponse) -> None:
        ...

    def load_latest_run(self) -> RunResponse | None:
        ...

    def list_runs(self, limit: int = 20) -> list[RunResponse]:
        ...

    def save_dashboard(self, dashboard: DashboardPayload) -> None:
        ...

    def load_dashboard(self) -> DashboardPayload | None:
        ...

    def save_strategy(self, strategy: StrategyPlan) -> None:
        ...

    def load_strategy(self) -> StrategyPlan | None:
        ...

    def save_timeline(self, timeline: TimelinePayload) -> None:
        ...

    def load_timeline(self) -> TimelinePayload | None:
        ...

    def save_integrations(self, payload: dict[str, dict]) -> None:
        ...

    def load_integrations(self) -> dict[str, dict]:
        ...


def _sanitize_namespace(value: str) -> str:
    cleaned = "".join(ch for ch in value.strip() if ch.isalnum() or ch in {"-", "_", "."})
    return cleaned[:120]


@dataclass
class LocalStorage(Storage):
    data_dir: Path
    namespace: str = ""

    @property
    def scoped_dir(self) -> Path:
        ns = _sanitize_namespace(self.namespace)
        if not ns:
            return self.data_dir
        return self.data_dir / "users" / ns

    @property
    def onboarding_path(self) -> Path:
        return self.scoped_dir / "onboarding.json"

    @property
    def latest_run_path(self) -> Path:
        return self.scoped_dir / "latest_run.json"

    @property
    def dashboard_path(self) -> Path:
        return self.scoped_dir / "dashboard.json"

    @property
    def strategy_path(self) -> Path:
        return self.scoped_dir / "strategy.json"

    @property
    def timeline_path(self) -> Path:
        return self.scoped_dir / "timeline.json"

    @property
    def integrations_path(self) -> Path:
        return self.scoped_dir / "integrations.json"

    @property
    def runs_dir(self) -> Path:
        return self.scoped_dir / "runs"

    def save_onboarding(self, config: OnboardingConfig) -> None:
        self.onboarding_path.parent.mkdir(parents=True, exist_ok=True)
        self.onboarding_path.write_text(
            json.dumps(config.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )

    def load_onboarding(self) -> OnboardingConfig | None:
        if not self.onboarding_path.exists():
            return None
        return OnboardingConfig.model_validate_json(self.onboarding_path.read_text(encoding="utf-8"))

    def save_run(self, run: RunResponse) -> None:
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        run_json = json.dumps(run.model_dump(mode="json"), indent=2)
        (self.runs_dir / f"{run.run_id}.json").write_text(run_json, encoding="utf-8")
        self.latest_run_path.parent.mkdir(parents=True, exist_ok=True)
        self.latest_run_path.write_text(run_json, encoding="utf-8")

    def load_latest_run(self) -> RunResponse | None:
        if not self.latest_run_path.exists():
            return None
        return RunResponse.model_validate_json(self.latest_run_path.read_text(encoding="utf-8"))

    def list_runs(self, limit: int = 20) -> list[RunResponse]:
        if not self.runs_dir.exists():
            return []

        files = sorted(
            self.runs_dir.glob("*.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

        runs: list[RunResponse] = []
        for file_path in files[: max(limit, 1)]:
            try:
                runs.append(RunResponse.model_validate_json(file_path.read_text(encoding="utf-8")))
            except (ValueError, json.JSONDecodeError):
                continue
        return runs

    def save_dashboard(self, dashboard: DashboardPayload) -> None:
        self.dashboard_path.parent.mkdir(parents=True, exist_ok=True)
        self.dashboard_path.write_text(
            json.dumps(dashboard.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )

    def load_dashboard(self) -> DashboardPayload | None:
        if not self.dashboard_path.exists():
            return None
        return DashboardPayload.model_validate_json(self.dashboard_path.read_text(encoding="utf-8"))

    def save_strategy(self, strategy: StrategyPlan) -> None:
        self.strategy_path.parent.mkdir(parents=True, exist_ok=True)
        self.strategy_path.write_text(
            json.dumps(strategy.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )

    def load_strategy(self) -> StrategyPlan | None:
        if not self.strategy_path.exists():
            return None
        return StrategyPlan.model_validate_json(self.strategy_path.read_text(encoding="utf-8"))

    def save_timeline(self, timeline: TimelinePayload) -> None:
        self.timeline_path.parent.mkdir(parents=True, exist_ok=True)
        self.timeline_path.write_text(
            json.dumps(timeline.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )

    def load_timeline(self) -> TimelinePayload | None:
        if not self.timeline_path.exists():
            return None
        return TimelinePayload.model_validate_json(self.timeline_path.read_text(encoding="utf-8"))

    def save_integrations(self, payload: dict[str, dict]) -> None:
        self.integrations_path.parent.mkdir(parents=True, exist_ok=True)
        self.integrations_path.write_text(
            json.dumps(payload, indent=2),
            encoding="utf-8",
        )

    def load_integrations(self) -> dict[str, dict]:
        if not self.integrations_path.exists():
            return {}
        try:
            return json.loads(self.integrations_path.read_text(encoding="utf-8"))
        except (ValueError, json.JSONDecodeError):
            return {}


@dataclass
class S3Storage(Storage):
    bucket: str
    region: str
    aws_profile: str = ""
    namespace: str = ""

    def __post_init__(self) -> None:
        session = create_boto3_session_from_values(
            aws_region=self.region,
            aws_profile=self.aws_profile,
        )
        self.client = session.client("s3")
        ns = _sanitize_namespace(self.namespace)
        self.prefix = f"users/{ns}/" if ns else ""

    def _key(self, key: str) -> str:
        return f"{self.prefix}{key}" if self.prefix else key

    def _put_json(self, key: str, payload: dict) -> None:
        self.client.put_object(
            Bucket=self.bucket,
            Key=self._key(key),
            Body=json.dumps(payload, indent=2, default=str).encode("utf-8"),
            ContentType="application/json",
        )

    def _get_json(self, key: str) -> dict | None:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=self._key(key))
            return json.loads(response["Body"].read().decode("utf-8"))
        except (ClientError, BotoCoreError):
            return None

    def save_onboarding(self, config: OnboardingConfig) -> None:
        self._put_json("onboarding.json", config.model_dump(mode="json"))

    def load_onboarding(self) -> OnboardingConfig | None:
        payload = self._get_json("onboarding.json")
        if payload is None:
            return None
        return OnboardingConfig.model_validate(payload)

    def save_run(self, run: RunResponse) -> None:
        payload = run.model_dump(mode="json")
        self._put_json(f"runs/{run.run_id}.json", payload)
        self._put_json("latest_run.json", payload)

    def load_latest_run(self) -> RunResponse | None:
        payload = self._get_json("latest_run.json")
        if payload is None:
            return None
        return RunResponse.model_validate(payload)

    def list_runs(self, limit: int = 20) -> list[RunResponse]:
        max_items = max(limit, 1)
        objects: list[dict] = []
        runs_prefix = self._key("runs/")
        try:
            paginator = self.client.get_paginator("list_objects_v2")
            for page in paginator.paginate(
                Bucket=self.bucket,
                Prefix=runs_prefix,
                PaginationConfig={"PageSize": 1000},
            ):
                page_objects = page.get("Contents", [])
                if page_objects:
                    objects.extend(page_objects)
        except (ClientError, BotoCoreError):
            return []

        if not objects:
            return []

        sorted_objects = sorted(
            objects,
            key=lambda item: item.get("LastModified"),
            reverse=True,
        )

        runs: list[RunResponse] = []
        for item in sorted_objects:
            key = item.get("Key", "")
            if not key.endswith(".json"):
                continue
            relative_key = key[len(self.prefix) :] if self.prefix and key.startswith(self.prefix) else key
            payload = self._get_json(relative_key)
            if payload is None:
                continue
            try:
                runs.append(RunResponse.model_validate(payload))
            except ValueError:
                continue
            if len(runs) >= max_items:
                break
        return runs

    def save_dashboard(self, dashboard: DashboardPayload) -> None:
        self._put_json("dashboard.json", dashboard.model_dump(mode="json"))

    def load_dashboard(self) -> DashboardPayload | None:
        payload = self._get_json("dashboard.json")
        if payload is None:
            return None
        return DashboardPayload.model_validate(payload)

    def save_strategy(self, strategy: StrategyPlan) -> None:
        self._put_json("strategy.json", strategy.model_dump(mode="json"))

    def load_strategy(self) -> StrategyPlan | None:
        payload = self._get_json("strategy.json")
        if payload is None:
            return None
        return StrategyPlan.model_validate(payload)

    def save_timeline(self, timeline: TimelinePayload) -> None:
        self._put_json("timeline.json", timeline.model_dump(mode="json"))

    def load_timeline(self) -> TimelinePayload | None:
        payload = self._get_json("timeline.json")
        if payload is None:
            return None
        return TimelinePayload.model_validate(payload)

    def save_integrations(self, payload: dict[str, dict]) -> None:
        self._put_json("integrations.json", payload)

    def load_integrations(self) -> dict[str, dict]:
        payload = self._get_json("integrations.json")
        if not isinstance(payload, dict):
            return {}
        normalized: dict[str, dict] = {}
        for key, value in payload.items():
            if isinstance(key, str) and isinstance(value, dict):
                normalized[key] = value
        return normalized


def get_storage(settings: Settings, namespace: str = "") -> Storage:
    if settings.storage_backend.lower() == "s3":
        if not settings.s3_bucket:
            raise ValueError("S3 storage selected but S3_BUCKET is not configured")
        return S3Storage(
            bucket=settings.s3_bucket,
            region=settings.aws_region,
            aws_profile=settings.aws_profile,
            namespace=namespace,
        )
    return LocalStorage(data_dir=settings.data_dir, namespace=namespace)
