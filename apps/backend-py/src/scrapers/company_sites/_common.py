"""
Shared helpers for ATS board readers.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from html import unescape
from typing import Any

from pydantic import ValidationError

from ...models.job_listing import (
    ExperienceLevel,
    JobListing,
    JobSource,
    JobType,
    WorkMode,
)
from ...utils.text_normalizer import normalize_job_description
from .types import AtsProvider, FetchFn

BOARD_SLUG_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
MAX_BOARD_PAGES = 20
PAGINATION_CAP_ERROR = "pagination cap: 20 pages"


def validate_board_slug(slug: str) -> str | None:
    """
    Validate a board slug before any HTTP request.

    Args:
        slug: Board token from the careers URL.

    Returns:
        An error message when the slug is invalid, else ``None``.
    """
    if not slug or not BOARD_SLUG_PATTERN.fullmatch(slug):
        return "invalid board slug"
    return None


def make_job_id(provider: AtsProvider, slug: str, native_id: str) -> str:
    """
    Build a stable Job Raider id for a company-site posting.

    Args:
        provider: ATS provider.
        slug: Board slug.
        native_id: Provider posting id.

    Returns:
        A plain id safe for file paths.
    """
    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", slug).strip("-")[:40] or "board"
    safe_native = re.sub(r"[^A-Za-z0-9_-]+", "-", str(native_id)).strip("-")[:60]
    return f"cs-{provider.value}-{safe_slug}-{safe_native}"


def html_to_text(html: str | None) -> str | None:
    """
    Turn a small HTML fragment into plain text for descriptions.

    Args:
        html: HTML string or None.

    Returns:
        Normalized plain text, or None when input is empty.
    """
    if not html or not str(html).strip():
        return None
    text = re.sub(r"<[^>]+>", " ", unescape(str(html)))
    text = re.sub(r"\s+", " ", text).strip()
    return normalize_job_description(text) if text else None


def parse_iso_datetime(value: Any) -> datetime | None:
    """
    Parse an ISO-8601 datetime string.

    Args:
        value: Raw value from JSON.

    Returns:
        Aware datetime in UTC, or None when parsing fails.
    """
    if not value or not isinstance(value, str):
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def parse_epoch_ms(value: Any) -> datetime | None:
    """
    Parse a Unix epoch in milliseconds (Lever).

    Args:
        value: Milliseconds since epoch.

    Returns:
        Aware datetime in UTC, or None.
    """
    if value is None:
        return None
    try:
        ms = int(value)
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(ms / 1000.0, tz=UTC)


def parse_ymd(value: Any) -> datetime | None:
    """
    Parse a calendar date (Workable ``published_on``).

    Args:
        value: ``YYYY-MM-DD`` string.

    Returns:
        Midnight UTC on that date, or None.
    """
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        return None


def location_from_parts(*parts: str | None) -> str | None:
    """
    Join location parts into one display string.

    Args:
        *parts: City, region, country fragments.

    Returns:
        A single location string, or None.
    """
    cleaned = [p.strip() for p in parts if isinstance(p, str) and p.strip()]
    if not cleaned:
        return None
    return ", ".join(cleaned)


# Read error of a board that does not exist (any more).
NOT_FOUND_ERROR = "HTTP 404"


def load_json_response(url: str, fetch: FetchFn) -> tuple[Any | None, str | None]:
    """
    Fetch and decode JSON from a URL.

    Args:
        url: Request URL.
        fetch: Injected fetch.

    Returns:
        Tuple of (payload, error message). One of them is always set.
    """
    try:
        status, body = fetch(url)
    except Exception as exc:  # noqa: BLE001
        return None, f"fetch failed: {exc}"
    if status != 200:
        return None, f"HTTP {status}"
    if not body or not body.strip():
        return None, "empty response body"
    try:
        return json.loads(body), None
    except json.JSONDecodeError:
        return None, "response is not JSON"


def append_listing(
    listings: list[JobListing],
    *,
    provider: AtsProvider,
    slug: str,
    company: str,
    native_id: str,
    title: str,
    source_url: str | None,
    location: str | None,
    description: str | None,
    posted_date: datetime | None,
    is_remote: bool = False,
    work_mode: WorkMode | None = None,
) -> bool:
    """
    Build one listing and append it, or skip the row on validation failure.

    Returns:
        ``True`` when the row was skipped (for example invalid URL).
    """
    try:
        listings.append(
            base_listing(
                provider=provider,
                slug=slug,
                company=company,
                native_id=native_id,
                title=title,
                source_url=source_url,
                location=location,
                description=description,
                posted_date=posted_date,
                is_remote=is_remote,
                work_mode=work_mode,
            )
        )
    except ValidationError:
        return True
    return False


def base_listing(
    *,
    provider: AtsProvider,
    slug: str,
    company: str,
    native_id: str,
    title: str,
    source_url: str | None,
    location: str | None,
    description: str | None,
    posted_date: datetime | None,
    is_remote: bool = False,
    work_mode: WorkMode | None = None,
) -> JobListing:
    """
    Build a ``JobListing`` for a company-site ATS row.

    Args:
        provider: ATS name.
        slug: Board slug.
        company: Display company name.
        native_id: Provider id.
        title: Job title.
        source_url: Apply or job page URL.
        location: Location text.
        description: Plain description.
        posted_date: Post time when known.
        is_remote: Remote flag.
        work_mode: Work arrangement override.

    Returns:
        A populated ``JobListing``.
    """
    mode = work_mode
    if mode is None:
        mode = WorkMode.REMOTE if is_remote else WorkMode.ON_SITE
    return JobListing(
        title=title.strip(),
        company=company.strip() or slug,
        job_id=make_job_id(provider, slug, native_id),
        source=JobSource.COMPANY_SITE,
        source_url=source_url,  # type: ignore[arg-type]
        location=location,
        work_mode=mode,
        is_remote=is_remote,
        job_type=JobType.FULL_TIME,
        experience_level=ExperienceLevel.NOT_SPECIFIED,
        description=description,
        posted_date=posted_date,
        metadata={
            "ats_provider": provider.value,
            "board_slug": slug,
            "native_id": str(native_id),
        },
    )
