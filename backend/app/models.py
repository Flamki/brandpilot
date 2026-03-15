from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class Persona(str, Enum):
    SMB = "smb"
    INFLUENCER = "influencer"
    STUDIO = "studio"
    SCALEUP = "scaleup"


class ConnectionStatus(str, Enum):
    NOT_CONNECTED = "not_connected"
    PENDING = "pending"
    CONNECTED = "connected"
    ERROR = "error"


class TimelineStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"


class TimelinePriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SocialConnection(BaseModel):
    platform: str = Field(min_length=2, max_length=64)
    account_handle: str = Field(default="", max_length=120)
    status: ConnectionStatus = ConnectionStatus.NOT_CONNECTED
    scopes: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=300)
    last_sync_at: datetime | None = None


class NotificationPreferences(BaseModel):
    digest_enabled: bool = True
    digest_email: str = Field(default="", max_length=150)
    digest_frequency: str = Field(default="weekly", max_length=30)
    alerts_enabled: bool = True


class TimelinePreferences(BaseModel):
    timezone: str = Field(default="UTC", max_length=80)
    planning_horizon_days: int = Field(default=14, ge=7, le=90)


class OnboardingConfig(BaseModel):
    business_name: str = Field(min_length=2, max_length=120)
    brand_name: str = Field(min_length=2, max_length=120)
    industry: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=120)
    company_description: str = Field(default="", max_length=500)
    website_url: str = Field(default="", max_length=200)
    target_audience: str = Field(default="", max_length=220)
    primary_goals: list[str] = Field(default_factory=list)
    product_catalog: list[str] = Field(default_factory=list)
    target_persona: Persona = Persona.SMB
    competitor_urls: list[HttpUrl] = Field(default_factory=list)
    tracking_keywords: list[str] = Field(default_factory=list)
    notification_email: str = Field(min_length=5, max_length=150)
    social_connections: list[SocialConnection] = Field(default_factory=list)
    notification_preferences: NotificationPreferences | None = None
    timeline_preferences: TimelinePreferences | None = None


class CompetitorSignal(BaseModel):
    competitor_name: str
    highlights: list[str]
    prices: list[str]
    promotions: list[str]


class ReviewSignal(BaseModel):
    reviewer: str
    rating: int = Field(ge=1, le=5)
    text: str
    date: str
    reply_suggestion: str


class MentionSignal(BaseModel):
    source: str
    title: str
    sentiment: str
    engagement: str
    detected_at: str


class OpportunitySignal(BaseModel):
    platform: str
    title: str
    summary: str
    value: str
    deadline: str
    action_label: str


class Digest(BaseModel):
    generated_at: datetime
    headline: str
    priorities: list[str]
    opportunities: list[str]
    risk_alerts: list[str]


class StrategyPlan(BaseModel):
    generated_at: datetime
    run_id: str | None = None
    market_summary: str
    trend_signals: list[str] = Field(default_factory=list)
    product_moves: list[str] = Field(default_factory=list)
    channel_moves: list[str] = Field(default_factory=list)
    campaign_ideas: list[str] = Field(default_factory=list)
    owner_brief: str = ""


class TimelineItem(BaseModel):
    id: str = Field(min_length=8, max_length=120)
    title: str = Field(min_length=3, max_length=220)
    description: str = Field(default="", max_length=600)
    due_date: str = Field(default="")
    owner: str = Field(default="Team")
    status: TimelineStatus = TimelineStatus.TODO
    priority: TimelinePriority = TimelinePriority.MEDIUM
    source: str = Field(default="system", max_length=40)
    notes: str = Field(default="", max_length=400)
    created_at: datetime
    updated_at: datetime


class TimelinePayload(BaseModel):
    generated_at: datetime | None = None
    run_id: str | None = None
    items: list[TimelineItem] = Field(default_factory=list)


class TimelineReplaceRequest(BaseModel):
    items: list[TimelineItem] = Field(default_factory=list)


class TimelineItemPatch(BaseModel):
    title: str | None = None
    description: str | None = None
    due_date: str | None = None
    owner: str | None = None
    status: TimelineStatus | None = None
    priority: TimelinePriority | None = None
    notes: str | None = None


class TimelineCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=220)
    description: str = Field(default="", max_length=600)
    due_date: str = Field(default="")
    owner: str = Field(default="Team", max_length=120)
    priority: TimelinePriority = TimelinePriority.MEDIUM
    notes: str = Field(default="", max_length=400)


class AgentOutput(BaseModel):
    competitor_scout: list[CompetitorSignal] = Field(default_factory=list)
    review_guardian: list[ReviewSignal] = Field(default_factory=list)
    mention_tracker: list[MentionSignal] = Field(default_factory=list)
    opportunity_hunter: list[OpportunitySignal] = Field(default_factory=list)


class RunResponse(BaseModel):
    run_id: str
    started_at: datetime
    finished_at: datetime
    output: AgentOutput
    digest: Digest
    execution: dict[str, Any] = Field(default_factory=dict)


class RunSummary(BaseModel):
    run_id: str
    started_at: datetime
    finished_at: datetime
    duration_ms: int = 0
    digest_source: str = "rule_based"
    agent_mode: str = "mock"
    signals_total: int = 0
    sns_sent: bool = False
    sns_reason: str = "not_attempted"


class RunTriggerResponse(BaseModel):
    status: str
    mode: str
    message: str
    run_id: str | None = None
    queued_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class DashboardPayload(BaseModel):
    persona: Persona
    last_run_id: str | None = None
    last_updated: datetime | None = None
    output: AgentOutput
    digest: Digest | None = None
    strategy: StrategyPlan | None = None
    timeline: list[TimelineItem] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    detail: str


class AuthRegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    full_name: str = Field(default="", max_length=120)


class AuthLoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=8, max_length=200)


class AuthUser(BaseModel):
    user_id: str = Field(min_length=8, max_length=120)
    email: str = Field(min_length=5, max_length=200)
    full_name: str = Field(default="", max_length=120)
    password_hash: str = Field(default="", max_length=500)
    google_sub: str = Field(default="", max_length=200)
    onboarding_completed: bool = True
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None = None


class AuthSessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: AuthUser


class AuthMeResponse(BaseModel):
    user: AuthUser


class GoogleAuthStartResponse(BaseModel):
    authorization_url: str
