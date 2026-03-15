from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.models import AuthSessionResponse, AuthUser
from app.services.aws_clients import create_boto3_session_from_values


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    padded = value + "=" * ((4 - len(value) % 4) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8"))


def _canonical_email(value: str) -> str:
    return value.strip().lower()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _hash_password(password: str, *, iterations: int = 240_000) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64url(salt)}${_b64url(digest)}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algo, iter_raw, salt_raw, hash_raw = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_raw)
        salt = _b64url_decode(salt_raw)
        expected = _b64url_decode(hash_raw)
        current = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(current, expected)
    except Exception:
        return False


@dataclass
class AuthService:
    settings: Settings

    def __post_init__(self) -> None:
        self._local_path: Path = self.settings.data_dir / "auth" / "users.json"
        self._s3_key = "auth/users.json"
        self._s3_client = None
        if self.settings.storage_backend.lower() == "s3" and self.settings.s3_bucket:
            session = create_boto3_session_from_values(
                aws_region=self.settings.aws_region,
                aws_profile=self.settings.aws_profile,
            )
            self._s3_client = session.client("s3")

    # ---------- public user/session API ----------
    def register(self, email: str, password: str, full_name: str = "") -> AuthSessionResponse:
        email_clean = _canonical_email(email)
        users = self._load_users()
        if self._find_by_email(users, email_clean) is not None:
            raise RuntimeError("Email is already registered")

        now = _utcnow()
        user = AuthUser(
            user_id=f"usr_{uuid4().hex}",
            email=email_clean,
            full_name=full_name.strip(),
            password_hash=_hash_password(password),
            google_sub="",
            onboarding_completed=False,
            created_at=now,
            updated_at=now,
            last_login_at=now,
        )
        users.append(user)
        self._save_users(users)
        return self._build_session(user)

    def login(self, email: str, password: str) -> AuthSessionResponse:
        email_clean = _canonical_email(email)
        users = self._load_users()
        user = self._find_by_email(users, email_clean)
        if user is None:
            raise RuntimeError("No account found for this email. Create account first.")
        if not user.password_hash:
            raise RuntimeError("This account uses Google sign-in. Please continue with Google.")
        if not _verify_password(password, user.password_hash):
            raise RuntimeError("Invalid password")

        user.last_login_at = _utcnow()
        user.updated_at = _utcnow()
        self._save_users(users)
        return self._build_session(user)

    def authenticate_token(self, token: str) -> AuthUser:
        payload = self._decode_token(token)
        user_id = str(payload.get("sub", "")).strip()
        email = _canonical_email(str(payload.get("email", "")))
        if not user_id or not email:
            raise RuntimeError("Invalid auth token payload")

        users = self._load_users()
        user = self._find_by_id(users, user_id)
        if user is None or _canonical_email(user.email) != email:
            raise RuntimeError("User not found for token")
        return user

    # ---------- Google auth ----------
    def build_google_authorization_url(
        self,
        callback_url: str,
        frontend_redirect: str | None,
        auth_mode: str = "login",
    ) -> str:
        if not (self.settings.google_client_id and self.settings.google_client_secret):
            raise RuntimeError("Google login is not configured")
        auth_mode_value = auth_mode.strip().lower()
        if auth_mode_value not in {"login", "register"}:
            raise RuntimeError("Invalid Google auth mode")

        state_payload = {
            "purpose": "google_login",
            "auth_mode": auth_mode_value,
            "frontend_redirect": frontend_redirect or self.settings.frontend_base_url,
            "nonce": secrets.token_urlsafe(12),
            "ts": int(time.time()),
        }
        params = {
            "response_type": "code",
            "client_id": self.settings.google_client_id,
            "redirect_uri": callback_url,
            "scope": "openid email profile",
            "access_type": "offline",
            "prompt": "select_account",
            "state": self._encode_state(state_payload),
        }
        return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"

    def complete_google_callback(self, callback_url: str, code: str, state: str) -> tuple[AuthSessionResponse, str]:
        state_payload = self._decode_state(state)
        if str(state_payload.get("purpose", "")) != "google_login":
            raise RuntimeError("Invalid OAuth state")

        token_data = self._post_form_json(
            "https://oauth2.googleapis.com/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": callback_url,
                "client_id": self.settings.google_client_id,
                "client_secret": self.settings.google_client_secret,
            },
        )
        id_token = str(token_data.get("id_token", "")).strip()
        if not id_token:
            raise RuntimeError("Missing id_token from Google")

        token_info = self._get_json(
            f"https://oauth2.googleapis.com/tokeninfo?id_token={id_token}",
        )
        aud = str(token_info.get("aud", ""))
        if aud != self.settings.google_client_id:
            raise RuntimeError("Google token audience mismatch")
        if str(token_info.get("email_verified", "")).lower() not in {"true", "1"}:
            raise RuntimeError("Google email is not verified")

        email = _canonical_email(str(token_info.get("email", "")))
        google_sub = str(token_info.get("sub", "")).strip()
        full_name = str(token_info.get("name", "")).strip()
        if not email or not google_sub:
            raise RuntimeError("Google account did not return required profile fields")

        auth_mode = str(state_payload.get("auth_mode", "login")).strip().lower()
        if auth_mode not in {"login", "register"}:
            raise RuntimeError("Invalid Google auth mode")

        if auth_mode == "register":
            session = self._upsert_google_user(email=email, google_sub=google_sub, full_name=full_name)
        else:
            session = self._login_google_user(email=email, google_sub=google_sub, full_name=full_name)
        frontend_redirect = str(state_payload.get("frontend_redirect", self.settings.frontend_base_url))
        return session, frontend_redirect

    # ---------- internal helpers ----------
    def _build_session(self, user: AuthUser) -> AuthSessionResponse:
        expires_in = max(3600, int(self.settings.auth_token_ttl_hours) * 3600)
        token = self._encode_token(
            {
                "sub": user.user_id,
                "email": _canonical_email(user.email),
                "iat": int(time.time()),
                "exp": int(time.time()) + expires_in,
            }
        )
        return AuthSessionResponse(
            access_token=token,
            expires_in_seconds=expires_in,
            user=self._public_user(user),
        )

    @staticmethod
    def _public_user(user: AuthUser) -> AuthUser:
        return AuthUser(**{**user.model_dump(mode="json"), "password_hash": ""})

    def _upsert_google_user(self, *, email: str, google_sub: str, full_name: str) -> AuthSessionResponse:
        users = self._load_users()
        user = self._find_by_google_sub(users, google_sub)
        if user is None:
            user = self._find_by_email(users, email)

        now = _utcnow()
        if user is None:
            user = AuthUser(
                user_id=f"usr_{uuid4().hex}",
                email=email,
                full_name=full_name,
                password_hash="",
                google_sub=google_sub,
                onboarding_completed=False,
                created_at=now,
                updated_at=now,
                last_login_at=now,
            )
            users.append(user)
        else:
            user.email = email
            if full_name and not user.full_name:
                user.full_name = full_name
            user.google_sub = google_sub
            user.last_login_at = now
            user.updated_at = now

        self._save_users(users)
        return self._build_session(user)

    def mark_onboarding_completed(self, user_id: str) -> None:
        users = self._load_users()
        user = self._find_by_id(users, user_id)
        if user is None:
            raise RuntimeError("User not found")
        if user.onboarding_completed:
            return
        user.onboarding_completed = True
        user.updated_at = _utcnow()
        self._save_users(users)

    def _login_google_user(self, *, email: str, google_sub: str, full_name: str) -> AuthSessionResponse:
        users = self._load_users()
        user = self._find_by_google_sub(users, google_sub)
        if user is None:
            user = self._find_by_email(users, email)
            if user is None:
                raise RuntimeError("No account found for this Google email. Create account first.")
            if not user.google_sub:
                raise RuntimeError("Google sign-in is not enabled for this account. Create account with Google first.")
            if user.google_sub != google_sub:
                raise RuntimeError("Google account mismatch for this email. Use your original Google account.")

        now = _utcnow()
        user.email = email
        if full_name and not user.full_name:
            user.full_name = full_name
        user.google_sub = google_sub
        user.last_login_at = now
        user.updated_at = now
        self._save_users(users)
        return self._build_session(user)

    def _encode_token(self, payload: dict) -> str:
        header = {"alg": "HS256", "typ": "JWT"}
        header_b64 = _b64url(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        payload_b64 = _b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        message = f"{header_b64}.{payload_b64}".encode("utf-8")
        signature = hmac.new(
            self.settings.auth_token_secret.encode("utf-8"),
            message,
            hashlib.sha256,
        ).digest()
        return f"{header_b64}.{payload_b64}.{_b64url(signature)}"

    def _decode_token(self, token: str) -> dict:
        try:
            header_b64, payload_b64, signature_b64 = token.split(".", 2)
            message = f"{header_b64}.{payload_b64}".encode("utf-8")
            expected_sig = hmac.new(
                self.settings.auth_token_secret.encode("utf-8"),
                message,
                hashlib.sha256,
            ).digest()
            if not hmac.compare_digest(_b64url_decode(signature_b64), expected_sig):
                raise RuntimeError("Invalid token signature")
            payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
            exp = int(payload.get("exp", 0))
            if exp and int(time.time()) > exp:
                raise RuntimeError("Token expired")
            return payload
        except Exception as exc:
            raise RuntimeError("Invalid auth token") from exc

    def _encode_state(self, payload: dict) -> str:
        encoded_payload = _b64url(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        signature = hmac.new(
            self.settings.auth_token_secret.encode("utf-8"),
            encoded_payload.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return f"{encoded_payload}.{_b64url(signature)}"

    def _decode_state(self, state: str) -> dict:
        try:
            encoded_payload, signature = state.split(".", 1)
            expected = _b64url(
                hmac.new(
                    self.settings.auth_token_secret.encode("utf-8"),
                    encoded_payload.encode("utf-8"),
                    hashlib.sha256,
                ).digest()
            )
            if not hmac.compare_digest(signature, expected):
                raise RuntimeError("Invalid OAuth state signature")
            payload = json.loads(_b64url_decode(encoded_payload).decode("utf-8"))
            ts = int(payload.get("ts", 0))
            if abs(int(time.time()) - ts) > 900:
                raise RuntimeError("OAuth state expired")
            return payload
        except Exception as exc:
            raise RuntimeError("Invalid OAuth state") from exc

    def _load_users(self) -> list[AuthUser]:
        if self._s3_client is not None:
            try:
                response = self._s3_client.get_object(Bucket=self.settings.s3_bucket, Key=self._s3_key)
                payload = json.loads(response["Body"].read().decode("utf-8"))
                items = payload.get("users", [])
                return [AuthUser.model_validate(item) for item in items]
            except (ClientError, BotoCoreError, ValueError, KeyError):
                return []

        if not self._local_path.exists():
            return []
        try:
            payload = json.loads(self._local_path.read_text(encoding="utf-8"))
            items = payload.get("users", [])
            return [AuthUser.model_validate(item) for item in items]
        except (ValueError, KeyError):
            return []

    def _save_users(self, users: list[AuthUser]) -> None:
        payload = {"users": [item.model_dump(mode="json") for item in users]}
        if self._s3_client is not None:
            self._s3_client.put_object(
                Bucket=self.settings.s3_bucket,
                Key=self._s3_key,
                Body=json.dumps(payload, indent=2, default=str).encode("utf-8"),
                ContentType="application/json",
            )
            return

        self._local_path.parent.mkdir(parents=True, exist_ok=True)
        self._local_path.write_text(
            json.dumps(payload, indent=2, default=str),
            encoding="utf-8",
        )

    @staticmethod
    def _find_by_email(users: list[AuthUser], email: str) -> AuthUser | None:
        for user in users:
            if _canonical_email(user.email) == email:
                return user
        return None

    @staticmethod
    def _find_by_google_sub(users: list[AuthUser], google_sub: str) -> AuthUser | None:
        for user in users:
            if user.google_sub and user.google_sub == google_sub:
                return user
        return None

    @staticmethod
    def _find_by_id(users: list[AuthUser], user_id: str) -> AuthUser | None:
        for user in users:
            if user.user_id == user_id:
                return user
        return None

    @staticmethod
    def _post_form_json(url: str, data: dict, headers: dict[str, str] | None = None) -> dict:
        body = urlencode(data).encode("utf-8")
        request = Request(url, data=body, headers=headers or {"Content-Type": "application/x-www-form-urlencoded"}, method="POST")
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _get_json(url: str, headers: dict[str, str] | None = None) -> dict:
        request = Request(url, headers=headers or {}, method="GET")
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
