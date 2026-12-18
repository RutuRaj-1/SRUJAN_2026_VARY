"""Pytest configuration isolating automated regression tests from live Cloud Firestore."""

import os
import pytest


@pytest.fixture(autouse=True, scope="session")
def _protect_live_firestore_during_automated_tests():
    """Block accidental connections to live production Firestore unless opted in explicitly."""
    if os.getenv("RUN_LIVE_FIRESTORE_TESTS") == "1":
        yield
        return

    prev_block = os.environ.get("PYTEST_BLOCK_REAL_FIRESTORE_PROJECT")
    prev_creds = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    os.environ["PYTEST_BLOCK_REAL_FIRESTORE_PROJECT"] = "jansetu-ai-6bbcb"
    if not os.getenv("FIRESTORE_EMULATOR_HOST"):
        os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
    try:
        yield
    finally:
        if prev_block is None:
            os.environ.pop("PYTEST_BLOCK_REAL_FIRESTORE_PROJECT", None)
        else:
            os.environ["PYTEST_BLOCK_REAL_FIRESTORE_PROJECT"] = prev_block
        if prev_creds is not None:
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = prev_creds
