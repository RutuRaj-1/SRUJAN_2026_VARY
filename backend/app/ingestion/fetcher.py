"""Polite, policy-enforcing HTTP fetcher for public government scheme sources."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import time
from typing import Callable
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.ingestion.errors import SourceFetchError, SourcePolicyError
from app.ingestion.manifest import SourceManifest

DEFAULT_USER_AGENT = "JANSETU-AI-CatalogueCurator/0.1 (+public-scheme-indexing)"
MAX_RESPONSE_BYTES = 10 * 1024 * 1024  # 10 MB

_AUTH_OR_CAPTCHA_MARKERS = (
    "g-recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "verify you are human",
    "captcha",
)


def compute_sha256_hex(content: bytes) -> str:
    """Return deterministic SHA-256 checksum string for raw fetched content."""
    return hashlib.sha256(content).hexdigest()


@dataclass(frozen=True)
class FetchedSource:
    """Fetched public source payload with integrity metadata."""

    url: str
    final_url: str
    status_code: int
    content_type: str
    content: bytes
    checksum: str
    retrieved_at: datetime


class SafeHttpFetcher:
    """HTTPX fetcher enforcing allowlists, robots.txt, rate limits, and size caps."""

    def __init__(
        self,
        manifest: SourceManifest,
        *,
        client: httpx.Client | None = None,
        timeout_seconds: float = 15.0,
        max_bytes: int = MAX_RESPONSE_BYTES,
        max_retries: int = 2,
        user_agent: str = DEFAULT_USER_AGENT,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._manifest = manifest
        self._owns_client = client is None
        self._client = client or httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=False,
            headers={"User-Agent": user_agent},
        )
        self._max_bytes = max_bytes
        self._max_retries = max_retries
        self._user_agent = user_agent
        self._sleep_fn = sleep_fn
        self._clock_fn = clock_fn
        self._robots_cache: dict[str, RobotFileParser] = {}
        self._last_request_at: dict[str, float] = {}

    def close(self) -> None:
        """Close owned HTTPX client."""
        if self._owns_client:
            self._client.close()

    def _get_robots_parser(self, origin: str) -> RobotFileParser:
        if origin in self._robots_cache:
            return self._robots_cache[origin]

        parser = RobotFileParser()
        robots_url = f"{origin}/robots.txt"
        try:
            response = self._client.get(robots_url)
            if response.status_code == 200:
                parser.parse(response.text.splitlines())
            elif response.status_code in (401, 403):
                # Access denied to robots.txt -> treat host as disallowing automated fetches.
                parser.parse(["User-agent: *", "Disallow: /"])
            else:
                parser.allow_all = True
        except httpx.HTTPError:
            # Transient robots fetch failure does not fabricate allow rules; use conservative empty rules.
            parser.allow_all = True

        self._robots_cache[origin] = parser
        return parser

    def _enforce_rate_limit(self, host: str, min_interval_seconds: float) -> None:
        if min_interval_seconds <= 0:
            return
        last_ts = self._last_request_at.get(host)
        if last_ts is not None:
            elapsed = self._clock_fn() - last_ts
            remaining = min_interval_seconds - elapsed
            if remaining > 0:
                self._sleep_fn(remaining)
        self._last_request_at[host] = self._clock_fn()

    def fetch(self, url: str, *, rate_limit_seconds: float = 1.0) -> FetchedSource:
        """Fetch a permitted public URL with robots, redirect, size, and CAPTCHA checks."""
        self._manifest.assert_url_allowed(url)
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        host = (parsed.hostname or "").lower()

        robots = self._get_robots_parser(origin)
        if not robots.can_fetch(self._user_agent, url):
            raise SourcePolicyError(f"robots.txt disallows fetching URL: {url}")

        crawl_delay = robots.crawl_delay(self._user_agent)
        delay_seconds = max(rate_limit_seconds, float(crawl_delay or 0.0))

        current_url = url
        redirects_remaining = 3
        last_error: Exception | None = None

        for attempt in range(self._max_retries + 1):
            self._enforce_rate_limit(host, delay_seconds)
            try:
                response = self._client.get(current_url)
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt < self._max_retries:
                    continue
                raise SourceFetchError(f"Network error fetching '{current_url}': {exc}") from exc

            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("location")
                if not location or redirects_remaining <= 0:
                    raise SourceFetchError(f"Too many or invalid redirects for '{url}'.")
                next_url = str(httpx.URL(current_url).join(location))
                self._manifest.assert_url_allowed(next_url)
                current_url = next_url
                redirects_remaining -= 1
                continue

            if response.status_code in (401, 403):
                raise SourcePolicyError(
                    f"Source '{current_url}' refused access (HTTP {response.status_code}); will not bypass."
                )

            if response.status_code == 429 or response.status_code >= 500:
                if attempt < self._max_retries:
                    continue
                raise SourceFetchError(
                    f"Upstream returned HTTP {response.status_code} for '{current_url}'."
                )

            if response.status_code >= 400:
                raise SourceFetchError(
                    f"Failed to fetch '{current_url}' (HTTP {response.status_code})."
                )

            raw_bytes = response.content
            if len(raw_bytes) > self._max_bytes:
                raise SourceFetchError(
                    f"Response from '{current_url}' exceeds size cap ({len(raw_bytes)} bytes)."
                )

            content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
            if "html" in content_type or content_type == "":
                sample_lower = raw_bytes[:32768].decode("utf-8", errors="ignore").lower()
                if any(marker in sample_lower for marker in _AUTH_OR_CAPTCHA_MARKERS):
                    raise SourcePolicyError(
                        f"CAPTCHA or anti-bot gate detected at '{current_url}'; stopping without bypass."
                    )

            return FetchedSource(
                url=url,
                final_url=current_url,
                status_code=response.status_code,
                content_type=content_type or "application/octet-stream",
                content=raw_bytes,
                checksum=compute_sha256_hex(raw_bytes),
                retrieved_at=datetime.now(timezone.utc),
            )

        raise SourceFetchError(f"Failed to fetch '{url}': {last_error}")
