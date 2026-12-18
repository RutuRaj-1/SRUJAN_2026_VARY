"""Unit tests for lazy Firebase initialization and health states."""

from pathlib import Path
from unittest.mock import MagicMock

from google.auth.exceptions import DefaultCredentialsError
import pytest

from app.config import Settings
from app.repositories.errors import (
    FirestoreNotConfiguredError,
    FirestoreUnavailableError,
)
from app.repositories.firebase_client import FirestoreClientManager


@pytest.fixture(autouse=True)
def _isolate_firebase_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "FIREBASE_PROJECT_ID",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "FIRESTORE_EMULATOR_HOST",
    ):
        monkeypatch.delenv(var, raising=False)


def test_unconfigured_state_and_lazy_error() -> None:
    settings = Settings(_env_file=None)
    manager = FirestoreClientManager(settings)

    status = manager.get_status()
    assert status.configured is False
    assert status.emulator is False
    assert status.auth_mode == "none"
    assert status.state == "unconfigured"

    with pytest.raises(FirestoreNotConfiguredError):
        manager.get_client()


def test_configured_adc_state_is_lazy(monkeypatch: pytest.MonkeyPatch) -> None:
    init_spy = MagicMock()
    monkeypatch.setattr("app.repositories.firebase_client.firebase_admin.initialize_app", init_spy)

    settings = Settings(_env_file=None, firebase_project_id="demo-project")
    manager = FirestoreClientManager(settings)

    status = manager.get_status()
    assert status.configured is True
    assert status.auth_mode == "adc"
    assert status.state == "configured"
    init_spy.assert_not_called()


def test_missing_service_account_file_is_unavailable_without_path_leak() -> None:
    secret_path = "/very/secret/path/service-account.json"
    settings = Settings(
        _env_file=None,
        firebase_project_id="demo-project",
        google_application_credentials=secret_path,
    )
    manager = FirestoreClientManager(settings)

    status = manager.get_status()
    assert status.configured is True
    assert status.auth_mode == "service_account"
    assert status.state == "unavailable"

    with pytest.raises(FirestoreUnavailableError) as exc_info:
        manager.get_client()
    assert secret_path not in str(exc_info.value)


def test_service_account_initialization_and_connected_probe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cred_file = tmp_path / "sa.json"
    cred_file.write_text('{"type": "service_account"}', encoding="utf-8")

    fake_app = MagicMock()
    fake_client = MagicMock()
    fake_client.collection.return_value.limit.return_value.get.return_value = []

    monkeypatch.setattr(
        "app.repositories.firebase_client.credentials.Certificate",
        MagicMock(return_value=MagicMock()),
    )
    monkeypatch.setattr(
        "app.repositories.firebase_client.firebase_admin.initialize_app",
        MagicMock(return_value=fake_app),
    )
    monkeypatch.setattr(
        "app.repositories.firebase_client.firebase_admin.delete_app",
        MagicMock(),
    )
    monkeypatch.setattr(
        "app.repositories.firebase_client.firestore.client",
        MagicMock(return_value=fake_client),
    )

    settings = Settings(
        _env_file=None,
        firebase_project_id="demo-project",
        google_application_credentials=str(cred_file),
    )
    manager = FirestoreClientManager(settings)

    assert manager.get_status(probe=False).state == "configured"
    probed = manager.get_status(probe=True)
    assert probed.state == "connected"
    assert probed.auth_mode == "service_account"

    # Second get_client reuses cached client
    assert manager.get_client() is fake_client
    manager.reset()


def test_adc_failure_transitions_to_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.repositories.firebase_client.credentials.ApplicationDefault",
        MagicMock(side_effect=DefaultCredentialsError("missing adc")),
    )

    settings = Settings(_env_file=None, firebase_project_id="demo-project")
    manager = FirestoreClientManager(settings)

    status = manager.get_status(probe=True)
    assert status.configured is True
    assert status.state == "unavailable"


def test_probe_rpc_failure_transitions_to_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_app = MagicMock()
    fake_client = MagicMock()
    fake_client.collection.return_value.limit.return_value.get.side_effect = RuntimeError("timeout")

    monkeypatch.setattr(
        "app.repositories.firebase_client.firebase_admin.initialize_app",
        MagicMock(return_value=fake_app),
    )
    monkeypatch.setattr(
        "app.repositories.firebase_client.firebase_admin.delete_app",
        MagicMock(),
    )
    monkeypatch.setattr(
        "app.repositories.firebase_client.firestore.client",
        MagicMock(return_value=fake_client),
    )

    settings = Settings(_env_file=None, firestore_emulator_host="127.0.0.1:8080")
    manager = FirestoreClientManager(settings)

    status = manager.get_status(probe=True)
    assert status.configured is True
    assert status.emulator is True
    assert status.auth_mode == "emulator"
    assert status.state == "unavailable"
    manager.reset()


def test_service_account_project_mismatch_and_prod_emulator_fail_closed(
    tmp_path: Path,
) -> None:
    cred_file = tmp_path / "sa-mismatch.json"
    cred_file.write_text(
        '{"type": "service_account", "project_id": "actual-firebase-proj", "private_key": "secret-key-text"}',
        encoding="utf-8",
    )

    mismatch_settings = Settings(
        _env_file=None,
        firebase_project_id="different-proj",
        google_application_credentials=str(cred_file),
    )
    mismatch_mgr = FirestoreClientManager(mismatch_settings)
    assert mismatch_mgr.get_status().state == "unavailable"
    with pytest.raises(FirestoreUnavailableError) as exc_info:
        mismatch_mgr.get_client()
    assert "secret-key-text" not in str(exc_info.value)
    assert str(cred_file) not in str(exc_info.value)

    prod_emulator_settings = Settings(
        _env_file=None,
        app_env="production",
        firebase_project_id="actual-firebase-proj",
        firestore_emulator_host="127.0.0.1:8088",
    )
    prod_mgr = FirestoreClientManager(prod_emulator_settings)
    assert prod_mgr.get_status().state == "unavailable"
    with pytest.raises(FirestoreUnavailableError):
        prod_mgr.get_client()
