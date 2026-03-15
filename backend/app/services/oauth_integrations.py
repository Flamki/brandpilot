from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.config import Settings
from app.models import ConnectionStatus, SocialConnection
from app.services.storage import Storage


@dataclass
class OAuthProviderConfig:
    key: str
    platform_name: str
    auth_url: str
    token_url: str
    scopes: list[str]
    client_id: str
    client_secret: str
    profile_url: str
    pkce: bool = False

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _json_payload(data: dict) -> str:
    return json.dumps(data, separators=(",", ":"), sort_keys=True)


class OAuthIntegrationService:
    def __init__(self, settings: Settings, storage: Storage):
        self.settings = settings
        self.storage = storage

    def _providers(self) -> dict[str, OAuthProviderConfig]:
        return {
            "google": OAuthProviderConfig(
                key="google",
                platform_name="Google Business Profile",
                auth_url="https://accounts.google.com/o/oauth2/v2/auth",
                token_url="https://oauth2.googleapis.com/token",
                scopes=[
                    "https://www.googleapis.com/auth/business.manage",
                    "openid",
                    "profile",
                    "email",
                ],
                client_id=self.settings.google_client_id,
                client_secret=self.settings.google_client_secret,
                profile_url="https://openidconnect.googleapis.com/v1/userinfo",
            ),
            "meta": OAuthProviderConfig(
                key="meta",
                platform_name="Facebook / Instagram",
                auth_url="https://www.facebook.com/v20.0/dialog/oauth",
                token_url="https://graph.facebook.com/v20.0/oauth/access_token",
                scopes=[
                    "pages_show_list",
                    "pages_read_engagement",
                    "instagram_basic",
                    "instagram_manage_insights",
                ],
                client_id=self.settings.meta_client_id,
                client_secret=self.settings.meta_client_secret,
                profile_url="https://graph.facebook.com/me?fields=id,name",
            ),
            "linkedin": OAuthProviderConfig(
                key="linkedin",
                platform_name="LinkedIn",
                auth_url="https://www.linkedin.com/oauth/v2/authorization",
                token_url="https://www.linkedin.com/oauth/v2/accessToken",
                scopes=["openid", "profile", "email", "w_member_social"],
                client_id=self.settings.linkedin_client_id,
                client_secret=self.settings.linkedin_client_secret,
                profile_url="https://api.linkedin.com/v2/userinfo",
            ),
            "x": OAuthProviderConfig(
                key="x",
                platform_name="X / Twitter",
                auth_url="https://twitter.com/i/oauth2/authorize",
                token_url="https://api.twitter.com/2/oauth2/token",
                scopes=["tweet.read", "users.read", "offline.access", "tweet.write"],
                client_id=self.settings.x_client_id,
                client_secret=self.settings.x_client_secret,
                profile_url="https://api.twitter.com/2/users/me",
                pkce=True,
            ),
        }

    def list_integrations(self) -> list[dict]:
        providers = self._providers()
        config = self.storage.load_onboarding()
        connections = {item.platform.lower(): item for item in (config.social_connections if config else [])}
        tokens = self.storage.load_integrations()

        statuses: list[dict] = []
        for key, provider in providers.items():
            token = tokens.get(key, {})
            platform_key = provider.platform_name.lower()
            connection = connections.get(platform_key)
            if connection is None:
                for value in (config.social_connections if config else []):
                    if key in value.platform.lower():
                        connection = value
                        break

            statuses.append(
                {
                    "provider": key,
                    "platform_name": provider.platform_name,
                    "configured": provider.configured,
                    "connected": bool(token.get("access_token"))
                    or (connection is not None and connection.status == ConnectionStatus.CONNECTED),
                    "account_handle": token.get("account_handle")
                    or (connection.account_handle if connection is not None else ""),
                    "scopes": token.get("scopes", []),
                    "last_connected_at": token.get("connected_at"),
                }
            )
        return statuses

    def build_authorization_url(
        self,
        provider_key: str,
        callback_url: str,
        frontend_redirect: str | None,
        user_id: str = "",
    ) -> str:
        provider = self._providers().get(provider_key)
        if provider is None:
            raise ValueError("Unknown provider")
        if not provider.configured:
            raise RuntimeError(f"{provider.platform_name} OAuth is not configured")

        state_payload: dict[str, str | int] = {
            "provider": provider.key,
            "nonce": secrets.token_urlsafe(12),
            "ts": int(time.time()),
            "frontend_redirect": frontend_redirect or self.settings.frontend_base_url,
        }
        if user_id.strip():
            state_payload["user_id"] = user_id.strip()
        params = {
            "response_type": "code",
            "client_id": provider.client_id,
            "redirect_uri": callback_url,
            "scope": " ".join(provider.scopes),
        }

        if provider.key == "google":
            params["access_type"] = "offline"
            params["prompt"] = "consent"

        if provider.pkce:
            code_verifier = secrets.token_urlsafe(72)
            code_challenge = _b64url(hashlib.sha256(code_verifier.encode("utf-8")).digest())
            state_payload["code_verifier"] = code_verifier
            params["code_challenge"] = code_challenge
            params["code_challenge_method"] = "S256"

        params["state"] = self._sign_state(state_payload)
        return f"{provider.auth_url}?{urlencode(params)}"

    def complete_callback(self, provider_key: str, callback_url: str, code: str, state: str) -> dict[str, str]:
        provider = self._providers().get(provider_key)
        if provider is None:
            raise ValueError("Unknown provider")

        state_payload = self._verify_state(state)
        if state_payload.get("provider") != provider.key:
            raise RuntimeError("OAuth state provider mismatch")

        token_payload = self._exchange_code(provider, callback_url, code, state_payload)
        access_token = str(token_payload.get("access_token", ""))
        if not access_token:
            raise RuntimeError("Missing access token from provider")

        account_handle = self._fetch_account_handle(provider, access_token)
        scope_value = str(token_payload.get("scope", "")).strip()
        scopes = scope_value.split() if scope_value else provider.scopes

        integrations = self.storage.load_integrations()
        integrations[provider.key] = {
            "access_token": access_token,
            "refresh_token": str(token_payload.get("refresh_token", "")),
            "expires_in": int(token_payload.get("expires_in", 0) or 0),
            "connected_at": datetime.now(timezone.utc).isoformat(),
            "scopes": scopes,
            "account_handle": account_handle,
            "token_type": str(token_payload.get("token_type", "")),
        }
        self.storage.save_integrations(integrations)
        self._upsert_connection(provider, account_handle, scopes, ConnectionStatus.CONNECTED)
        return {
            "provider": provider.key,
            "platform_name": provider.platform_name,
            "account_handle": account_handle,
            "frontend_redirect": str(state_payload.get("frontend_redirect", self.settings.frontend_base_url)),
            "user_id": str(state_payload.get("user_id", "")),
        }

    def extract_state_payload(self, state: str) -> dict[str, str | int]:
        return self._verify_state(state)

    def disconnect(self, provider_key: str) -> dict[str, str]:
        provider = self._providers().get(provider_key)
        if provider is None:
            raise ValueError("Unknown provider")

        integrations = self.storage.load_integrations()
        if provider.key in integrations:
            integrations.pop(provider.key)
            self.storage.save_integrations(integrations)

        self._upsert_connection(provider, "", [], ConnectionStatus.NOT_CONNECTED)
        return {"provider": provider.key, "status": "disconnected"}

    def _sign_state(self, payload: dict[str, str | int]) -> str:
        encoded_payload = _b64url(_json_payload(payload).encode("utf-8"))
        signature = hmac.new(
            self.settings.oauth_state_secret.encode("utf-8"),
            encoded_payload.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return f"{encoded_payload}.{_b64url(signature)}"

    def _verify_state(self, state: str) -> dict[str, str | int]:
        chunks = state.split(".")
        if len(chunks) != 2:
            raise RuntimeError("Invalid OAuth state")
        encoded_payload, signature = chunks
        expected_sig = _b64url(
            hmac.new(
                self.settings.oauth_state_secret.encode("utf-8"),
                encoded_payload.encode("utf-8"),
                hashlib.sha256,
            ).digest()
        )
        if not hmac.compare_digest(signature, expected_sig):
            raise RuntimeError("Invalid OAuth state signature")

        padded = encoded_payload + "=" * ((4 - len(encoded_payload) % 4) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8"))
        ts = int(payload.get("ts", 0))
        if abs(int(time.time()) - ts) > 900:
            raise RuntimeError("OAuth state expired")
        return payload

    def _exchange_code(
        self,
        provider: OAuthProviderConfig,
        callback_url: str,
        code: str,
        state_payload: dict[str, str | int],
    ) -> dict:
        payload = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": callback_url,
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}

        if provider.pkce:
            payload["client_id"] = provider.client_id
            payload["code_verifier"] = str(state_payload.get("code_verifier", ""))
            basic_raw = f"{provider.client_id}:{provider.client_secret}".encode("utf-8")
            headers["Authorization"] = f"Basic {base64.b64encode(basic_raw).decode('utf-8')}"
        else:
            payload["client_id"] = provider.client_id
            payload["client_secret"] = provider.client_secret

        return self._post_form_json(provider.token_url, payload, headers=headers)

    def _fetch_account_handle(self, provider: OAuthProviderConfig, access_token: str) -> str:
        try:
            data = self._get_json(
                provider.profile_url,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except Exception:  # noqa: BLE001
            return ""

        if provider.key == "google":
            return str(data.get("email") or data.get("name") or "")
        if provider.key == "meta":
            return str(data.get("name") or data.get("id") or "")
        if provider.key == "linkedin":
            return str(data.get("email") or data.get("name") or data.get("sub") or "")
        if provider.key == "x":
            if isinstance(data.get("data"), dict):
                user_data = data.get("data", {})
                return str(user_data.get("username") or user_data.get("name") or user_data.get("id") or "")
        return ""

    def _upsert_connection(
        self,
        provider: OAuthProviderConfig,
        account_handle: str,
        scopes: list[str],
        status: ConnectionStatus,
    ) -> None:
        config = self.storage.load_onboarding()
        if config is None:
            return

        now = datetime.now(timezone.utc)
        updated = False
        for index, connection in enumerate(config.social_connections):
            matches_provider = provider.key in connection.platform.lower()
            matches_platform = connection.platform.lower() == provider.platform_name.lower()
            if not (matches_provider or matches_platform):
                continue
            config.social_connections[index] = SocialConnection(
                platform=provider.platform_name,
                account_handle=account_handle,
                status=status,
                scopes=scopes,
                notes=connection.notes,
                last_sync_at=now,
            )
            updated = True
            break

        if not updated:
            config.social_connections.append(
                SocialConnection(
                    platform=provider.platform_name,
                    account_handle=account_handle,
                    status=status,
                    scopes=scopes,
                    notes="Connected via OAuth",
                    last_sync_at=now,
                )
            )

        self.storage.save_onboarding(config)

    @staticmethod
    def _post_form_json(url: str, data: dict, headers: dict[str, str] | None = None) -> dict:
        body = urlencode(data).encode("utf-8")
        request = Request(url, data=body, headers=headers or {}, method="POST")
        with urlopen(request, timeout=20) as response:
            content = response.read().decode("utf-8")
            return json.loads(content)

    @staticmethod
    def _get_json(url: str, headers: dict[str, str] | None = None) -> dict:
        request = Request(url, headers=headers or {}, method="GET")
        with urlopen(request, timeout=20) as response:
            content = response.read().decode("utf-8")
            return json.loads(content)
