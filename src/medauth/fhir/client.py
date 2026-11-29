import random
import time
from collections.abc import Callable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit

import httpx

from .errors import FHIRPaginationLimitError, raise_for_fhir_status


FHIR_JSON = "application/fhir+json"
RETRYABLE_STATUS_CODES = {429, 502, 503, 504}


class FHIRClient:
    """Reusable HTTP client with bounded retries for safe GET requests."""

    def __init__(
        self,
        base_url: str,
        *,
        connect_timeout: float = 5.0,
        read_timeout: float = 10.0,
        write_timeout: float = 10.0,
        pool_timeout: float = 5.0,
        transport: httpx.BaseTransport | None = None,
        bearer_token: str | None = None,
        max_attempts: int = 3,
        base_retry_delay: float = 0.5,
        max_retry_delay: float = 8.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        random_fn: Callable[[], float] = random.random,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if base_retry_delay < 0 or max_retry_delay < 0:
            raise ValueError("Retry delays cannot be negative")

        self.base_url = base_url.rstrip("/")
        self.max_attempts = max_attempts
        self.base_retry_delay = base_retry_delay
        self.max_retry_delay = max_retry_delay
        self._sleep = sleep_fn
        self._random = random_fn

        timeout = httpx.Timeout(
            connect=connect_timeout,
            read=read_timeout,
            write=write_timeout,
            pool=pool_timeout,
        )

        headers = {"Accept": FHIR_JSON}

        if bearer_token:
            headers["Authorization"] = f"Bearer {bearer_token}"

        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
            follow_redirects=False,
            transport=transport,
        )

    def get(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
    ) -> httpx.Response:
        """Perform a GET with bounded retries for transient failures."""

        for attempt in range(self.max_attempts):
            try:
                response = self._client.get(path, params=params)
            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt == self.max_attempts - 1:
                    raise

                self._sleep(self._retry_delay(attempt))
                continue

            if (
                response.status_code not in RETRYABLE_STATUS_CODES
                or attempt == self.max_attempts - 1
            ):
                return response

            self._sleep(
                self._retry_delay(
                    attempt,
                    retry_after=response.headers.get("Retry-After"),
                )
            )

        raise RuntimeError("Retry loop ended unexpectedly")

    def read_resource(self, resource_type: str, resource_id: str) -> dict:
        """Read one FHIR resource by type and ID."""
        if not resource_type or not resource_type[0].isupper():
            raise ValueError("Invalid FHIR resource type")

        if not resource_id or "/" in resource_id:
            raise ValueError("Invalid FHIR resource ID")

        response = self.get(f"/{resource_type}/{resource_id}")
        raise_for_fhir_status(response, resource_type)

        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("FHIR response must be a JSON object")

        if payload.get("resourceType") != resource_type:
            raise ValueError("FHIR response resourceType does not match request")

        if payload.get("id") != resource_id:
            raise ValueError("FHIR response ID does not match request")

        return payload

    def search(
        self,
        resource_type: str,
        *,
        params: dict[str, str] | None = None,
    ) -> dict:
        """Search for FHIR resources and return a validated search Bundle."""
        if not resource_type or not resource_type[0].isupper():
            raise ValueError("Invalid FHIR resource type")

        response = self.get(f"/{resource_type}", params=params)
        raise_for_fhir_status(response, resource_type)

        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("FHIR search response must be a JSON object")

        if payload.get("resourceType") != "Bundle":
            raise ValueError("FHIR search response must be a Bundle")

        if payload.get("type") != "searchset":
            raise ValueError("FHIR search Bundle must have type 'searchset'")

        return payload

    @staticmethod
    def extract_resources(bundle: dict) -> list[dict]:
        """Extract individual resources from a FHIR search Bundle."""

        if not isinstance(bundle, dict):
            raise ValueError("FHIR Bundle must be a dictionary")

        if bundle.get("resourceType") != "Bundle":
            raise ValueError("Expected a FHIR Bundle")

        if bundle.get("type") != "searchset":
            raise ValueError("Expected a FHIR searchset Bundle")

        entries = bundle.get("entry", [])

        if not isinstance(entries, list):
            raise ValueError("FHIR Bundle entry must be a list")

        resources = []

        for entry in entries:
            if not isinstance(entry, dict):
                continue

            resource = entry.get("resource")

            if isinstance(resource, dict):
                resources.append(resource)

        return resources

    def search_all(
        self,
        resource_type: str,
        *,
        params: dict[str, str] | None = None,
        max_pages: int = 10,
    ) -> list[dict]:
        """Return complete search results or raise if the page limit is reached."""

        if max_pages < 1:
            raise ValueError("max_pages must be at least 1")

        resources = []
        current_bundle = self.search(resource_type, params=params)

        for page_number in range(max_pages):
            resources.extend(self.extract_resources(current_bundle))

            links = current_bundle.get("link", [])
            if not isinstance(links, list):
                raise ValueError("FHIR Bundle link must be a list")

            next_link = next(
                (
                    link for link in links
                    if isinstance(link, dict) and link.get("relation") == "next"
                ),
                None,
            )
            if next_link is None:
                return resources

            if page_number == max_pages - 1:
                break

            next_url = next_link.get("url")
            if not isinstance(next_url, str) or not next_url.strip():
                raise ValueError("FHIR next-page link must have a URL")

            validated_next_url = self._validate_pagination_url(next_url)
            response = self.get(validated_next_url)
            raise_for_fhir_status(response, resource_type)

            current_bundle = response.json()

            if (
                not isinstance(current_bundle, dict)
                or current_bundle.get("resourceType") != "Bundle"
                or current_bundle.get("type") != "searchset"
            ):
                raise ValueError(
                    "FHIR next-page response must be a searchset Bundle"
                )

        raise FHIRPaginationLimitError(max_pages)

    def _validate_pagination_url(self, next_url: str) -> str:
        """Resolve and validate a FHIR pagination URL against the client origin."""
        resolved_url = urljoin(f"{self.base_url}/", next_url)

        base = urlsplit(self.base_url)
        target = urlsplit(resolved_url)

        if (
            target.scheme != base.scheme
            or target.hostname != base.hostname
            or target.port != base.port
        ):
            raise ValueError("external pagination URL is not allowed")

        return resolved_url

    def _retry_delay(
        self,
        attempt: int,
        *,
        retry_after: str | None = None,
    ) -> float:
        """Calculate a capped delay, honoring a valid Retry-After header."""

        server_delay = self._parse_retry_after(retry_after)
        if server_delay is not None:
            return min(server_delay, self.max_retry_delay)

        exponential_delay = self.base_retry_delay * (2**attempt)
        jitter = self._random() * self.base_retry_delay

        return min(
            exponential_delay + jitter,
            self.max_retry_delay,
        )

    @staticmethod
    def _parse_retry_after(value: str | None) -> float | None:
        """Parse Retry-After as seconds or an HTTP date."""

        if not value:
            return None

        value = value.strip()

        if value.isdigit():
            return float(value)

        try:
            retry_time = parsedate_to_datetime(value)
            if retry_time.tzinfo is None:
                retry_time = retry_time.replace(tzinfo=timezone.utc)

            seconds = (
                retry_time - datetime.now(timezone.utc)
            ).total_seconds()
            return max(0.0, seconds)
        except (TypeError, ValueError, OverflowError):
            return None

    def close(self) -> None:
        """Release the HTTP connection pool."""
        self._client.close()

    def __enter__(self) -> "FHIRClient":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
