"""
Greenhouse Job Board API reader.

Public docs: https://developers.greenhouse.io/job-board.html#list-jobs
Endpoint: GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true
"""

from __future__ import annotations

from .._common import (
    append_listing,
    html_to_text,
    load_json_response,
    parse_iso_datetime,
)
from ..types import AtsProvider, BoardReadResult, FetchFn

API_BASE = "https://boards-api.greenhouse.io/v1/boards"


def read_board(
    slug: str,
    *,
    company: str,
    fetch: FetchFn,
) -> BoardReadResult:
    """
    Read all published jobs from a Greenhouse board.

    Args:
        slug: Board token from ``boards.greenhouse.io/{slug}``.
        company: Company display name for listings.
        fetch: Injected HTTP fetch.

    Returns:
        Mapped listings, or an error with zero listings (rule R2).
    """
    url = f"{API_BASE}/{slug}/jobs?content=true"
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

    listings: list = []
    skipped = 0
    for row in jobs:
        if not isinstance(row, dict):
            continue
        title = row.get("title")
        job_post_id = row.get("id")
        if not title or job_post_id is None:
            continue
        loc = row.get("location") or {}
        location = None
        if isinstance(loc, dict):
            location = loc.get("name") or None
        elif isinstance(loc, str):
            location = loc
        description = html_to_text(row.get("content"))
        if append_listing(
            listings,
            provider=AtsProvider.GREENHOUSE,
            slug=slug,
            company=company,
            native_id=str(job_post_id),
            title=str(title),
            source_url=row.get("absolute_url"),
            location=str(location) if location else None,
            description=description,
            posted_date=parse_iso_datetime(row.get("updated_at")),
        ):
            skipped += 1
    return BoardReadResult(listings=listings, skipped_rows=skipped)
