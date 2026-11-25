"""pytest configuration for cloud-ai tests.

Adds the cloud-ai root to sys.path so that ``import app`` works
regardless of the working directory.

Integration tests (marked ``@pytest.mark.integration``) are skipped by default.
Set the environment variable ``RUN_GEMINI_INTEGRATION=1`` to enable them.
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
