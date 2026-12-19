"""Lazy Firebase Admin SDK client manager supporting credentials, ADC, and test emulator."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import threading
import time
from typing import Any, Literal

import firebase_admin
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials
from google.auth.exceptions import DefaultCredentialsError

from app.config import Settings
from app.repositories.errors import (
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
)

FirestoreConnectionState = Literal["unconfigured", "configured", "connected", "unavailable"]
FirestoreAuthMode = Literal["none", "emulator", "service_account", "adc"]


class _EmulatorCredential(credentials.Base):
    """Firebase Admin credential wrapper for local Firestore emulator connections."""

    def get_credential(self) -> AnonymousCredentials:
        return AnonymousCredentials()


@dataclass(frozen=True)
class FirestoreHealthStatus:
    """Non-secret readiness state for Cloud Firestore."""

    configured: bool
    emulator: bool
    auth_mode: FirestoreAuthMode
    state: FirestoreConnectionState


class FirestoreClientManager:
    """Thread-safe lazy initializer and health tracker for Firebase Cloud Firestore."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.Lock()
        self._app: firebase_admin.App | None = None
        self._client: Any | None = None
        self._last_state: FirestoreConnectionState | None = None
        self._last_verified_at: float | None = None
        self._probe_cache_ttl_seconds: float = 30.0
        self._app_name = f"jansetu-firestore-{id(self)}"

    @property
    def settings(self) -> Settings:
        """Return runtime settings bound to this manager."""
        return self._settings

    def _validate_service_account_file(self) -> tuple[Path, str | None]:
        """Validate existence, JSON structure, and project-ID consistency without leaking keys."""
        cred_path = self._settings.resolved_credentials_path
        if not cred_path or not cred_path.is_file():
            raise FirestoreUnavailableError(
                "Configured Firebase service-account credential file is missing."
            )
        try:
            raw = json.loads(cred_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise FirestoreUnavailableError(
                "Configured Firebase service-account credential is invalid."
            ) from exc

        if not isinstance(raw, dict) or raw.get("type") != "service_account":
            raise FirestoreUnavailableError(
                "Configured Firebase credential must be a valid service account."
            )

        cred_project = raw.get("project_id")
        if cred_project is not None:
            if not isinstance(cred_project, str) or not cred_project.strip():
                raise FirestoreUnavailableError(
                    "Configured Firebase service-account credential lacks a valid project_id."
                )
            if (
                self._settings.firebase_project_id
                and cred_project.strip() != self._settings.firebase_project_id
            ):
                raise FirestoreUnavailableError(
                    "Configured FIREBASE_PROJECT_ID does not match service-account project_id."
                )
            return cred_path, cred_project.strip()
        return cred_path, None

    def _validate_local_config(self) -> bool:
        """Verify local non-network configuration prerequisites without leaking secrets."""
        if not self._settings.firestore_configured:
            return False

        if self._settings.app_env == "production" and self._settings.firestore_emulator_host:
            self._last_state = "unavailable"
            return False

        if (
            (self._settings.demo_mode or self._settings.firebase_project_id == "demo-jansetu-ai")
            and not self._settings.firestore_emulator_host
        ):
            self._last_state = "unavailable"
            return False

        if self._settings.firestore_auth_mode == "service_account":
            try:
                self._validate_service_account_file()
            except FirestoreUnavailableError:
                self._last_state = "unavailable"
                return False

        return True

    def _build_app_and_client(self) -> tuple[firebase_admin.App, Any]:
        """Initialize Firebase Admin App and Firestore client lazily."""
        if not self._settings.firestore_configured:
            raise FirestoreNotConfiguredError("Cloud Firestore is not configured.")

        if self._settings.app_env == "production" and self._settings.firestore_emulator_host:
            raise FirestoreUnavailableError(
                "FIRESTORE_EMULATOR_HOST is forbidden when APP_ENV=production."
            )

        if (
            (self._settings.demo_mode or self._settings.firebase_project_id == "demo-jansetu-ai")
            and not self._settings.firestore_emulator_host
        ):
            raise FirestoreUnavailableError(
                "Emulator mode requires FIRESTORE_EMULATOR_HOST; refusing fallback to live Cloud Firestore."
            )

        if os.getenv("PYTEST_BLOCK_REAL_FIRESTORE_PROJECT") and self._settings.firestore_auth_mode != "emulator":
            blocked_proj = os.getenv("PYTEST_BLOCK_REAL_FIRESTORE_PROJECT", "").strip()
            target_proj = self._settings.firebase_project_id or ""
            if not target_proj and self._settings.firestore_auth_mode == "service_account":
                _, target_proj_opt = self._validate_service_account_file()
                target_proj = target_proj_opt or ""
            if blocked_proj and (target_proj == blocked_proj or self._settings.firestore_auth_mode == "adc"):
                raise FirestoreUnavailableError(
                    "Live Firestore connections are blocked during isolated automated tests."
                )

        auth_mode = self._settings.firestore_auth_mode
        options: dict[str, str] = {}
        if self._settings.firebase_project_id:
            options["projectId"] = self._settings.firebase_project_id

        if auth_mode == "emulator":
            emulator_host = self._settings.firestore_emulator_host
            assert emulator_host is not None
            os.environ["FIRESTORE_EMULATOR_HOST"] = emulator_host
            options.setdefault("projectId", "demo-jansetu-ai")
            cred: credentials.Base = _EmulatorCredential()
        elif auth_mode == "service_account":
            cred_path, cred_project_id = self._validate_service_account_file()
            if cred_project_id and "projectId" not in options:
                options["projectId"] = cred_project_id
            try:
                cred = credentials.Certificate(str(cred_path))
            except Exception as exc:
                raise FirestoreUnavailableError(
                    "Configured Firebase service-account credential is invalid."
                ) from exc
        else:
            try:
                cred = credentials.ApplicationDefault()
            except Exception as exc:
                raise FirestoreUnavailableError(
                    "Application Default Credentials are unavailable."
                ) from exc

        try:
            app = firebase_admin.initialize_app(cred, options=options or None, name=self._app_name)
            client = firestore.client(app=app)
        except DefaultCredentialsError as exc:
            self._cleanup_app_quietly()
            raise FirestoreUnavailableError(
                "Firebase Application Default Credentials could not be resolved."
            ) from exc
        except Exception as exc:
            self._cleanup_app_quietly()
            raise FirestoreUnavailableError("Failed to initialize Firestore client.") from exc

        return app, client

    def _cleanup_app_quietly(self) -> None:
        try:
            existing = firebase_admin.get_app(self._app_name)
            firebase_admin.delete_app(existing)
        except ValueError:
            pass

    def get_client(self) -> Any:
        """Return lazily initialized Firestore client, creating it on first use."""
        if not self._settings.firestore_configured:
            raise FirestoreNotConfiguredError("Cloud Firestore is not configured.")

        with self._lock:
            if self._client is not None:
                return self._client

            try:
                app, client = self._build_app_and_client()
            except FirestoreUnavailableError:
                self._last_state = "unavailable"
                raise

            self._app = app
            self._client = client
            return self._client

    def verify_connection(self, timeout_seconds: float = 8.0) -> FirestoreHealthStatus:
        """Run a read-only check against Firestore without writing any documents."""
        auth_mode = self._settings.firestore_auth_mode
        emulator = bool(self._settings.firestore_emulator_host)

        if not self._settings.firestore_configured:
            return FirestoreHealthStatus(
                configured=False,
                emulator=False,
                auth_mode="none",
                state="unconfigured",
            )

        if not self._validate_local_config():
            return FirestoreHealthStatus(
                configured=True,
                emulator=emulator,
                auth_mode=auth_mode,
                state="unavailable",
            )

        with self._lock:
            if (
                self._last_state == "connected"
                and self._last_verified_at is not None
                and (time.monotonic() - self._last_verified_at) < self._probe_cache_ttl_seconds
            ):
                return FirestoreHealthStatus(
                    configured=True,
                    emulator=emulator,
                    auth_mode=auth_mode,
                    state="connected",
                )

        try:
            client = self.get_client()
            client.collection("_jansetu_health").limit(1).get(
                timeout=timeout_seconds,
            )
        except (FirestoreNotConfiguredError, FirestoreUnavailableError, Exception):
            with self._lock:
                self._last_state = "unavailable"
                self._last_verified_at = None
            return FirestoreHealthStatus(
                configured=True,
                emulator=emulator,
                auth_mode=auth_mode,
                state="unavailable",
            )

        with self._lock:
            self._last_state = "connected"
            self._last_verified_at = time.monotonic()
        return FirestoreHealthStatus(
            configured=True,
            emulator=emulator,
            auth_mode=auth_mode,
            state="connected",
        )

    def get_status(self, probe: bool = False, timeout_seconds: float = 8.0) -> FirestoreHealthStatus:
        """Return current Firestore state: unconfigured, configured, connected, or unavailable."""
        if not self._settings.firestore_configured:
            return FirestoreHealthStatus(
                configured=False,
                emulator=False,
                auth_mode="none",
                state="unconfigured",
            )

        if not self._validate_local_config():
            return FirestoreHealthStatus(
                configured=True,
                emulator=bool(self._settings.firestore_emulator_host),
                auth_mode=self._settings.firestore_auth_mode,
                state="unavailable",
            )

        if probe:
            return self.verify_connection(timeout_seconds=timeout_seconds)

        with self._lock:
            state: FirestoreConnectionState = self._last_state or "configured"

        return FirestoreHealthStatus(
            configured=True,
            emulator=bool(self._settings.firestore_emulator_host),
            auth_mode=self._settings.firestore_auth_mode,
            state=state,
        )

    def mark_connected(self) -> None:
        """Record that a repository operation succeeded against Firestore."""
        with self._lock:
            self._last_state = "connected"
            self._last_verified_at = time.monotonic()

    def mark_unavailable(self) -> None:
        """Record that a repository operation failed due to Firestore unavailability."""
        with self._lock:
            self._last_state = "unavailable"
            self._last_verified_at = None

    def reset(self) -> None:
        """Release any initialized Firebase Admin app and reset cached state."""
        with self._lock:
            if self._app is not None:
                try:
                    firebase_admin.delete_app(self._app)
                except ValueError:
                    pass
            else:
                self._cleanup_app_quietly()
            self._app = None
            self._client = None
            self._last_state = None
            self._last_verified_at = None
            if hasattr(self, "_shared_catalogue_cache"):
                self._shared_catalogue_cache.invalidate()
