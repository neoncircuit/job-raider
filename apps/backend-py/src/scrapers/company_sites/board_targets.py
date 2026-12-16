"""
User target-company entries for the board list (step 2 store; Settings UI in step 4).
"""

from __future__ import annotations

from datetime import UTC, datetime

from .board_models import BoardSource, CompanySiteBoard
from .board_url import parse_ats_board_url
from .types import CompanyNameOrigin


def target_board_from_url(
    url: str,
    *,
    company: str | None = None,
    now: datetime | None = None,
) -> CompanySiteBoard | None:
    """
    Build a target-list board row from a careers or board URL.

    Args:
        url: User-supplied link.
        company: Optional display name override.
        now: Row timestamp (UTC now when None).

    Returns:
        Board row when the URL maps to a supported ATS, else None.
    """
    parsed = parse_ats_board_url(url)
    if parsed is None:
        return None
    ts = now or datetime.now(tz=UTC)
    display = (company or "").strip() or parsed.slug
    origin = (
        CompanyNameOrigin.USER if (company or "").strip() else CompanyNameOrigin.SLUG
    )
    return CompanySiteBoard(
        provider=parsed.provider,
        slug=parsed.slug,
        company=display,
        source=BoardSource.TARGET,
        added_at=ts,
        source_url=url.strip(),
        eu=parsed.eu,
        company_name_origin=origin,
    )
