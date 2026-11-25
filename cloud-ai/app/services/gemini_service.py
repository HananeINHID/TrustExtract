from __future__ import annotations

import logging

from app.config import Settings
from app.utils.exceptions import GeminiNotConfiguredError

logger = logging.getLogger("trustextract.cloud")


class GeminiService:
    """Thin wrapper around the Google Gen AI SDK.

    Extraction prompting is not implemented in this initialization phase.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None

    def require_configured(self) -> None:
        if not self._settings.gemini_configured:
            raise GeminiNotConfiguredError()

    def _client_or_raise(self):
        self.require_configured()
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self._settings.gemini_api_key)
        return self._client

    def list_models(self) -> list[dict[str, str]]:
        client = self._client_or_raise()
        models: list[dict[str, str]] = []
        for model in client.models.list():
            name = getattr(model, "name", "") or ""
            display = getattr(model, "display_name", "") or name
            models.append({"name": name, "display_name": display})
            if len(models) >= 50:
                break
        logger.info("Listed %s Gemini models (names only, no secrets).", len(models))
        return models
