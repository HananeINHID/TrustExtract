"""Process-local pacing for sequential Gemini benchmark and integration calls."""

import re
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timezone
from email.utils import parsedate_to_datetime
from threading import Lock

from app.utils.exceptions import GeminiDailyQuotaExceededError


class GeminiRateLimiter:
    def __init__(
        self,
        requests_per_minute: int = 6,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 1 <= requests_per_minute <= 6:
            raise ValueError("Gemini benchmark rate must be between 1 and 6 requests per minute")
        self.interval_seconds = 60 / requests_per_minute
        self._clock = clock
        self._sleep = sleep
        self._lock = Lock()
        self._next_start = 0.0
        self._daily_quota_exhausted = False

    @contextmanager
    def request_slot(self) -> Iterator[float]:
        entered = self._clock()
        with self._lock:
            if self._daily_quota_exhausted:
                raise GeminiDailyQuotaExceededError()
            remaining = self._next_start - self._clock()
            while remaining > 0:
                self._sleep(remaining)
                remaining = self._next_start - self._clock()
            started = self._clock()
            self._next_start = started + self.interval_seconds
            yield started - entered

    def defer(self, seconds: float) -> None:
        """Apply a server cooldown while holding the request slot."""
        self._next_start = max(self._next_start, self._clock() + seconds)

    def stop_for_daily_quota(self) -> None:
        """Latch an explicit daily quota failure while holding the request slot."""
        self._daily_quota_exhausted = True


def retry_after_seconds(exc: Exception) -> float | None:
    """Parse Retry-After delta seconds or an HTTP date without logging headers."""
    headers = getattr(getattr(exc, "response", None), "headers", None)
    value = headers.get("Retry-After") if headers is not None else None
    if not isinstance(value, str):
        return None
    value = value.strip()
    if re.fullmatch(r"[0-9]{1,12}", value):
        return float(value)
    try:
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        return max(0.0, date.timestamp() - time.time())
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def is_daily_quota_error(exc: Exception) -> bool:
    """Recognize daily quota identifiers or explicit daily-limit messages."""
    details = getattr(exc, "details", None)
    if isinstance(details, dict):
        payload = details.get("error", details)
        if isinstance(payload, dict):
            for detail in payload.get("details", []) or []:
                if not isinstance(detail, dict):
                    continue
                for violation in detail.get("violations", []) or []:
                    if isinstance(violation, dict):
                        label = f"{violation.get('quotaId', '')} {violation.get('quotaMetric', '')}"
                        if re.search(r"per[_ -]?day|daily", label, re.IGNORECASE):
                            return True
    message = getattr(exc, "message", None) or str(exc)
    return bool(isinstance(message, str) and re.search(
        r"\bdaily\s+(?:(?:request|token)\s+)?(?:limit|quota)\b|"
        r"\b(?:request|token)s?\s+per\s+day\b|PerDay", message, re.IGNORECASE,
    ))
