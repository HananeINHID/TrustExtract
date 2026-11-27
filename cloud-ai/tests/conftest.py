"""pytest configuration for cloud-ai tests.

Adds the cloud-ai root to sys.path so that ``import app`` works
regardless of the working directory.

Integration tests (marked ``@pytest.mark.integration``) are skipped by default.
Set the environment variable ``RUN_GEMINI_INTEGRATION=1`` to enable them.

Isolation strategy (Mission 2.1 — Phase 2.1)
----------------------------------------------
Unit tests that use the FastAPI TestClient must NOT load the real ``.env``.
The ``Settings`` class uses ``@lru_cache``; if a test module imports ``app.main``
before this fixture runs, the cached Settings will already carry the real API key.

The solution: provide a module-level ``unconfigured_app`` fixture that overrides
``get_settings`` via FastAPI's ``app.dependency_overrides`` mechanism.
Tests that need an unconfigured Gemini must use this fixture (or its client).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Ensure the cloud-ai package is importable.
CLOUD_AI_ROOT = Path(__file__).resolve().parents[1]
if str(CLOUD_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(CLOUD_AI_ROOT))


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: live Gemini API tests — enabled only when RUN_GEMINI_INTEGRATION=1",
    )


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Skip integration tests unless RUN_GEMINI_INTEGRATION=1."""
    if os.getenv("RUN_GEMINI_INTEGRATION", "0") != "1":
        skip_integration = pytest.mark.skip(
            reason="Integration tests disabled. Set RUN_GEMINI_INTEGRATION=1 to run."
        )
        for item in items:
            if item.get_closest_marker("integration"):
                item.add_marker(skip_integration)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def gemini_integration_limiter():
    """Share one pacing schedule across all live integration tests."""
    from app.config import get_settings
    from app.services.gemini_rate_limit import GeminiRateLimiter

    return GeminiRateLimiter(get_settings().gemini_benchmark_requests_per_minute)


@pytest.fixture()
def unconfigured_settings():
    """Return a Settings instance with empty API key and model (no .env loaded)."""
    from app.config import Settings

    return Settings(gemini_api_key="", gemini_model="")


@pytest.fixture()
def unconfigured_app(unconfigured_settings):
    """Return the FastAPI app with get_settings overridden to return empty settings.

    Usage::

        def test_something(unconfigured_app):
            from fastapi.testclient import TestClient
            client = TestClient(unconfigured_app, base_url="http://localhost", client=("127.0.0.1", 50000))
            response = client.get("/health")
            ...

    The override is cleaned up after each test.
    """
    from app.config import get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: unconfigured_settings
    yield app
    app.dependency_overrides.pop(get_settings, None)


@pytest.fixture()
def unconfigured_client(unconfigured_app):
    """TestClient backed by the unconfigured app — Gemini not configured."""
    from fastapi.testclient import TestClient

    return TestClient(unconfigured_app, base_url="http://localhost", client=("127.0.0.1", 50000))
