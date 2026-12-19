"""In-memory per-session sliding-window rate limiter for speech endpoints."""

from collections import deque
from threading import Lock
import time


class RateLimitExceededError(Exception):
    """Raised when a caller exceeds the per-session request quota."""

    def __init__(
        self,
        retry_after_seconds: int,
        message: str = "Speech endpoint rate limit exceeded. Please retry later.",
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = max(1, retry_after_seconds)


class SessionRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by session ID."""

    def __init__(
        self,
        max_requests: int = 20,
        window_seconds: float = 60.0,
        message: str = "Speech endpoint rate limit exceeded. Please retry later.",
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.message = message
        self._buckets: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check_and_record(self, key: str, now: float | None = None) -> None:
        """Record a hit for `key` or raise RateLimitExceededError if limit exceeded."""
        ts = time.monotonic() if now is None else now
        cutoff = ts - self.window_seconds

        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                oldest = bucket[0]
                retry_after = int(max(1.0, (oldest + self.window_seconds) - ts + 0.999))
                raise RateLimitExceededError(
                    retry_after_seconds=retry_after,
                    message=self.message,
                )

            bucket.append(ts)

    def reset(self) -> None:
        """Clear all tracked buckets (used in tests)."""
        with self._lock:
            self._buckets.clear()
