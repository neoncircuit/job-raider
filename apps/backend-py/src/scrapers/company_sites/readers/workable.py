"""
Workable account widget API reader.

Public widget endpoint (no auth):
GET https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true
"""

from __future__ import annotations

from .._common import (
    append_listing,
    html_to_text,
    load_json_response,
    location_from_parts,
    parse_ymd,
)
from ..types import AtsProvider, BoardReadResult, FetchFn

API_TEMPLATE = "https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true"


def read_board(
    slug: str,
    *,
    company: str,
    fetch: FetchFn,
) -> BoardReadResult:
    """
    Read open jobs from a Workable career account.

    Args:
        slug: Account slug from ``apply.workable.com/{slug}``.
        company: Company display name (fallback: top-level ``name`` field).
        fetch: Injected fetch.

    Returns:
        Mapped listings or a recorded error (rule R2).
    """
    url = API_TEMPLATE.format(slug=slug)
    payload, err = load_json_response(url, fetch)
    if err:
        return BoardReadResult(error=err)
    if not isinstance(payload, dict):
        return BoardReadResult(error="expected JSON object")
    jobs = payload.get("jobs")
    if jobs is None:
        return BoardReadResult(error="missing jobs array")
    if not isinstance(jobs, list):
        return BoardReadResult(error="jobs is not a list")

    board_name = payload.get("name")
    company_name = company or (str(board_name) if board_name else slug)

    listings: list = []
    skipped = 0
    for row in jobs:
        if not isinstance(row, dict):
            continue
        title = row.get("title")
        shortcode = row.get("shortcode")
        if not title or not shortcode:
            continue
        location = location_from_parts(
            row.get("city"),
            row.get("state"),
            row.get("country"),
        )
        locs = row.get("locations")
        if isinstance(locs, list) and locs:
            parts: list[str] = []
            for item in locs:
                if isinstance(item, dict) and not item.get("hidden"):
                    parts.append(
                        location_from_parts(
                            item.get("city"),
                            item.get("region"),
                            item.get("country"),
                        )
                        or ""
                    )
            joined = "; ".join(p for p in parts if p)
            if joined:
                location = joined
        is_remote = bool(row.get("telecommuting"))
        description = html_to_text(row.get("description"))
        if append_listing(
            listings,
            provider=AtsProvider.WORKABLE,
            slug=slug,
            company=company_name,
            native_id=str(shortcode),
            title=str(title),
            source_url=row.get("url") or row.get("shortlink"),
            location=location,
            description=description,
            posted_date=parse_ymd(row.get("published_on")),
            is_remote=is_remote,
        ):
            skipped += 1
    return BoardReadResult(listings=listings, skipped_rows=skipped)
