from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from urllib.parse import urlencode

import boto3
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings
from app.models import (
    AuthLoginRequest,
    AuthMeResponse,
    AuthRegisterRequest,
    AuthSessionResponse,
    AuthUser,
    DashboardPayload,
    Digest,
    GoogleAuthStartResponse,
    OnboardingConfig,
    Persona,
    RunTriggerResponse,
    RunSummary,
    StrategyPlan,
    TimelineCreateRequest,
    TimelineItem,
    TimelineItemPatch,
    TimelinePayload,
)
from app.services.auth import AuthService
from app.services.brandpilot import BrandPilotService
from app.services.oauth_integrations import OAuthIntegrationService
from app.services.storage import get_storage

router = APIRouter()
_auth_service: AuthService | None = None
_bearer = HTTPBearer(auto_error=False)


def get_auth_service(settings: Settings = Depends(get_settings)) -> AuthService:
    global _auth_service
    if _auth_service is None:
        _auth_service = AuthService(settings=settings)
    return _auth_service


def require_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        return auth_service.authenticate_token(credentials.credentials)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


def get_service(
    user: AuthUser = Depends(require_authenticated_user),
    settings: Settings = Depends(get_settings),
) -> BrandPilotService:
    storage = get_storage(settings, namespace=user.user_id)
    return BrandPilotService(settings=settings, storage=storage, user_email=user.email)


def build_oauth_service(settings: Settings, namespace: str = "") -> OAuthIntegrationService:
    return OAuthIntegrationService(settings=settings, storage=get_storage(settings, namespace=namespace))


def get_user_oauth_service(
    user: AuthUser = Depends(require_authenticated_user),
    settings: Settings = Depends(get_settings),
) -> OAuthIntegrationService:
    return build_oauth_service(settings=settings, namespace=user.user_id)


@router.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "time_utc": datetime.now(timezone.utc).isoformat(),
    }


def require_api_key(
    settings: Settings = Depends(get_settings),
    x_api_key: str | None = Header(default=None),
) -> None:
    if not settings.api_key:
        return
    if x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


def _queue_scheduler_run(settings: Settings, user: AuthUser) -> None:
    if not settings.scheduler_function_name:
        raise RuntimeError("Scheduler function is not configured for live run trigger.")

    client = boto3.client("lambda", region_name=settings.aws_region)
    response = client.invoke(
        FunctionName=settings.scheduler_function_name,
        InvocationType="Event",
        Payload=json.dumps({"user_id": user.user_id, "user_email": user.email}).encode("utf-8"),
    )
    status_code = int(response.get("StatusCode", 0))
    if status_code != 202:
        raise RuntimeError(f"Failed to queue live run. Lambda status code: {status_code}")


# ---------------------------
# Auth
# ---------------------------
@router.post("/api/auth/register", response_model=AuthSessionResponse)
def register(
    payload: AuthRegisterRequest,
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    try:
        session = auth_service.register(payload.email, payload.password, payload.full_name)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    service = BrandPilotService(
        settings=settings,
        storage=get_storage(settings, namespace=session.user.user_id),
        user_email=session.user.email,
    )
    onboarding = service.get_onboarding()
    onboarding.notification_email = session.user.email
    if onboarding.notification_preferences is not None:
        onboarding.notification_preferences.digest_email = session.user.email
    service.save_onboarding(onboarding)
    return session


@router.post("/api/auth/login", response_model=AuthSessionResponse)
def login(
    payload: AuthLoginRequest,
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthSessionResponse:
    try:
        session = auth_service.login(payload.email, payload.password)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    service = BrandPilotService(
        settings=settings,
        storage=get_storage(settings, namespace=session.user.user_id),
        user_email=session.user.email,
    )
    onboarding = service.get_onboarding()
    onboarding.notification_email = session.user.email
    if onboarding.notification_preferences is not None:
        onboarding.notification_preferences.digest_email = session.user.email
    service.save_onboarding(onboarding)
    return session


@router.get("/api/auth/me", response_model=AuthMeResponse)
def auth_me(user: AuthUser = Depends(require_authenticated_user)) -> AuthMeResponse:
    return AuthMeResponse(user=AuthUser(**{**user.model_dump(mode="json"), "password_hash": ""}))


@router.get("/api/auth/google/start", response_model=GoogleAuthStartResponse)
def auth_google_start(
    request: Request,
    frontend_redirect: str | None = None,
    auth_mode: str = "login",
    auth_service: AuthService = Depends(get_auth_service),
) -> GoogleAuthStartResponse:
    callback_url = str(request.url_for("auth_google_callback"))
    try:
        authorization_url = auth_service.build_google_authorization_url(callback_url, frontend_redirect, auth_mode)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return GoogleAuthStartResponse(authorization_url=authorization_url)


@router.get("/api/auth/google/callback", name="auth_google_callback")
def auth_google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    settings: Settings = Depends(get_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> RedirectResponse:
    base_redirect = settings.frontend_base_url
    if error:
        query = urlencode({"auth_error": error})
        return RedirectResponse(url=f"{base_redirect}?{query}", status_code=302)
    if not code or not state:
        query = urlencode({"auth_error": "Missing OAuth code or state"})
        return RedirectResponse(url=f"{base_redirect}?{query}", status_code=302)

    callback_url = str(request.url_for("auth_google_callback"))
    try:
        session, frontend_redirect = auth_service.complete_google_callback(callback_url, code, state)
        service = BrandPilotService(
            settings=settings,
            storage=get_storage(settings, namespace=session.user.user_id),
            user_email=session.user.email,
        )
        onboarding = service.get_onboarding()
        onboarding.notification_email = session.user.email
        if onboarding.notification_preferences is not None:
            onboarding.notification_preferences.digest_email = session.user.email
        service.save_onboarding(onboarding)

        query = urlencode(
            {
                "auth_token": session.access_token,
                "auth_email": session.user.email,
                "auth_status": "success",
            }
        )
        return RedirectResponse(url=f"{frontend_redirect}?{query}", status_code=302)
    except RuntimeError as exc:
        query = urlencode({"auth_error": str(exc)})
        return RedirectResponse(url=f"{base_redirect}?{query}", status_code=302)


# ---------------------------
# Core app APIs (auth required)
# ---------------------------
@router.get("/api/onboarding", response_model=OnboardingConfig)
def get_onboarding(service: BrandPilotService = Depends(get_service)) -> OnboardingConfig:
    return service.get_onboarding()


@router.post("/api/onboarding", response_model=OnboardingConfig)
def save_onboarding(
    payload: OnboardingConfig,
    _: None = Depends(require_api_key),
    user: AuthUser = Depends(require_authenticated_user),
    auth_service: AuthService = Depends(get_auth_service),
    service: BrandPilotService = Depends(get_service),
) -> OnboardingConfig:
    saved = service.save_onboarding(payload)
    try:
        auth_service.mark_onboarding_completed(user.user_id)
    except RuntimeError:
        # Do not fail onboarding write if user-flag update has a transient issue.
        pass
    return saved


@router.post("/api/run", response_model=RunTriggerResponse)
def run_agents(
    _: None = Depends(require_api_key),
    user: AuthUser = Depends(require_authenticated_user),
    settings: Settings = Depends(get_settings),
    service: BrandPilotService = Depends(get_service),
) -> RunTriggerResponse:
    if settings.resolved_agent_mode == "live":
        try:
            _queue_scheduler_run(settings, user)
            return RunTriggerResponse(
                status="queued",
                mode="live",
                message="Live scan queued. Refresh in about 1-2 minutes for updated results.",
                queued_at=datetime.now(timezone.utc),
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        run = service.run()
        sns_reason = str(run.execution.get("notifications", {}).get("sns_reason", "not_attempted"))
        if sns_reason == "pending_confirmation":
            message = "Scan completed. Digest email is waiting for SNS confirmation. Check inbox and click Confirm subscription."
        elif sns_reason == "sent":
            message = "Scan completed. Digest email sent."
        elif sns_reason == "cooldown_active":
            message = "Scan completed. Digest email skipped due to cooldown window."
        elif sns_reason == "publish_failed":
            message = "Scan completed. Digest generation succeeded but email publish failed."
        else:
            message = "Scan completed."
        return RunTriggerResponse(
            status="completed",
            mode=settings.resolved_agent_mode,
            message=message,
            run_id=run.run_id,
            started_at=run.started_at,
            finished_at=run.finished_at,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/api/dashboard/{persona}", response_model=DashboardPayload)
def get_dashboard(persona: Persona, service: BrandPilotService = Depends(get_service)) -> DashboardPayload:
    return service.get_dashboard(persona)


@router.get("/api/digest/latest", response_model=Digest)
def get_latest_digest(service: BrandPilotService = Depends(get_service)) -> Digest:
    run = service.get_latest_run()
    if run is None:
        raise HTTPException(status_code=404, detail="No run available yet")
    return run.digest


@router.get("/api/system/status")
def get_system_status(
    settings: Settings = Depends(get_settings),
    user: AuthUser = Depends(require_authenticated_user),
) -> dict[str, object]:
    oauth_providers_configured = {
        "google": bool(settings.google_client_id and settings.google_client_secret),
        "meta": bool(settings.meta_client_id and settings.meta_client_secret),
        "linkedin": bool(settings.linkedin_client_id and settings.linkedin_client_secret),
        "x": bool(settings.x_client_id and settings.x_client_secret),
    }
    return {
        "app_name": settings.app_name,
        "app_version": settings.app_version,
        "environment": settings.app_env,
        "agent_mode": settings.resolved_agent_mode,
        "storage_backend": settings.storage_backend,
        "bedrock_enabled": settings.bedrock_enabled,
        "bedrock_model_id": settings.bedrock_model_id,
        "sns_enabled": settings.sns_enabled,
        "scheduler_enabled": settings.scheduler_enabled,
        "nova_act_configured": bool(settings.nova_act_api_key or os.getenv("NOVA_ACT_API_KEY")),
        "oauth_providers_configured": oauth_providers_configured,
        "api_key_required": bool(settings.api_key),
        "current_user": {"user_id": user.user_id, "email": user.email, "full_name": user.full_name},
    }


@router.get("/api/runs", response_model=list[RunSummary])
def get_runs(limit: int = 12, service: BrandPilotService = Depends(get_service)) -> list[RunSummary]:
    clamped_limit = max(1, min(limit, 50))
    return service.get_recent_runs(limit=clamped_limit)


@router.get("/api/notifications/delivery-status")
def get_delivery_status(service: BrandPilotService = Depends(get_service)) -> dict[str, object]:
    payload = service.get_digest_delivery_status()
    payload["checked_at"] = datetime.now(timezone.utc).isoformat()
    return payload


@router.get("/api/strategy/latest", response_model=StrategyPlan)
def get_latest_strategy(service: BrandPilotService = Depends(get_service)) -> StrategyPlan:
    strategy = service.get_latest_strategy()
    if strategy is None:
        raise HTTPException(status_code=404, detail="No strategy available yet")
    return strategy


@router.get("/api/timeline", response_model=TimelinePayload)
def get_timeline(service: BrandPilotService = Depends(get_service)) -> TimelinePayload:
    return service.get_timeline()


@router.post("/api/timeline", response_model=TimelinePayload)
def save_timeline(
    payload: TimelinePayload,
    _: None = Depends(require_api_key),
    service: BrandPilotService = Depends(get_service),
) -> TimelinePayload:
    return service.save_timeline(payload)


@router.post("/api/timeline/item", response_model=TimelineItem)
def add_timeline_item(
    payload: TimelineCreateRequest,
    _: None = Depends(require_api_key),
    service: BrandPilotService = Depends(get_service),
) -> TimelineItem:
    return service.add_timeline_item(payload)


@router.patch("/api/timeline/{item_id}", response_model=TimelineItem)
def update_timeline_item(
    item_id: str,
    payload: TimelineItemPatch,
    _: None = Depends(require_api_key),
    service: BrandPilotService = Depends(get_service),
) -> TimelineItem:
    try:
        return service.update_timeline_item(item_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Timeline item not found") from exc


@router.get("/api/integrations")
def get_integrations(
    oauth_service: OAuthIntegrationService = Depends(get_user_oauth_service),
) -> dict[str, object]:
    return {"items": oauth_service.list_integrations()}


@router.get("/api/integrations/oauth/{provider}/start")
def oauth_start(
    provider: str,
    request: Request,
    frontend_redirect: str | None = None,
    _: None = Depends(require_api_key),
    user: AuthUser = Depends(require_authenticated_user),
    oauth_service: OAuthIntegrationService = Depends(get_user_oauth_service),
) -> dict[str, str]:
    callback_url = str(request.url_for("oauth_callback", provider=provider))
    try:
        authorization_url = oauth_service.build_authorization_url(
            provider_key=provider,
            callback_url=callback_url,
            frontend_redirect=frontend_redirect,
            user_id=user.user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"provider": provider, "authorization_url": authorization_url}


@router.get("/api/integrations/oauth/{provider}/callback", name="oauth_callback")
def oauth_callback(
    provider: str,
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    base_redirect = settings.frontend_base_url
    if error:
        query = urlencode(
            {
                "oauth_provider": provider,
                "oauth_status": "error",
                "oauth_message": error,
            }
        )
        return RedirectResponse(url=f"{base_redirect}?{query}", status_code=302)

    if not code or not state:
        query = urlencode(
            {
                "oauth_provider": provider,
                "oauth_status": "error",
                "oauth_message": "Missing OAuth code or state",
            }
        )
        return RedirectResponse(url=f"{base_redirect}?{query}", status_code=302)

    callback_url = str(request.url_for("oauth_callback", provider=provider))
    try:
        state_service = build_oauth_service(settings=settings)
        state_payload = state_service.extract_state_payload(state)
        state_user_id = str(state_payload.get("user_id", "")).strip()
        if not state_user_id:
            raise RuntimeError("OAuth state is missing user context. Start OAuth again from your dashboard.")

        oauth_service = build_oauth_service(settings=settings, namespace=state_user_id)
        result = oauth_service.complete_callback(
            provider_key=provider,
            callback_url=callback_url,
            code=code,
            state=state,
        )
        frontend_redirect = result.get("frontend_redirect") or base_redirect
        query = urlencode(
            {
                "oauth_provider": provider,
                "oauth_status": "success",
                "oauth_message": f"Connected {result.get('platform_name', provider)}",
            }
        )
        return RedirectResponse(url=f"{frontend_redirect}?{query}", status_code=302)
    except Exception as exc:  # noqa: BLE001
        query = urlencode(
            {
                "oauth_provider": provider,
                "oauth_status": "error",
                "oauth_message": str(exc),
            }
        )
        return RedirectResponse(url=f"{base_redirect}?{query}", status_code=302)


@router.post("/api/integrations/{provider}/disconnect")
def disconnect_integration(
    provider: str,
    _: None = Depends(require_api_key),
    oauth_service: OAuthIntegrationService = Depends(get_user_oauth_service),
) -> dict[str, str]:
    try:
        return oauth_service.disconnect(provider)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
