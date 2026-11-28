"""
Ashby public Job Posting API reader.

Public docs: https://developers.ashbyhq.com/docs/public-job-posting-api
Endpoint: GET https://api.ashbyhq.com/posting-api/job-board/{JOB_BOARD_NAME}
"""

from __future__ import annotations

from .._common import (
    append_listing,
    html_to_text,
    load_json_response,
    parse_iso_datetime,
)
from ..types import AtsProvider, BoardReadResult, FetchFn

API_TEMPLATE = "https://api.ashbyhq.com/posting-api/job-board/{slug}"


def read_board(
    slug: str,
    *,
    company: str,
    fetch: FetchFn,
) -> BoardReadResult:
    """
    Read all listed jobs from an Ashby job board.

    Args:
        slug: Jobs page name from ``jobs.ashbyhq.com/{slug}``.
        company: Company display name.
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

    listings: list = []
    skipped = 0
    for row in jobs:
        if not isinstance(row, dict):
            continue
        if row.get("isListed") is False:
            continue
        title = row.get("title")
        job_id = row.get("id") or row.get("jobUrl") or row.get("applyUrl")
        if not title or not job_id:
            continue
        location = row.get("location")
        if not location and isinstance(row.get("address"), dict):
            addr = row["address"].get("postalAddress") or {}
            if isinstance(addr, dict):
                parts = [
                    addr.get("addressLocality"),
                    addr.get("addressRegion"),
                    addr.get("addressCountry"),
                ]
                location = ", ".join(p for p in parts if p)
        description = row.get("descriptionPlain") or html_to_text(
            row.get("descriptionHtml")
        )
        is_remote = (
            bool(row.get("isRemote"))
            or str(row.get("workplaceType") or "").lower() == "remote"
        )
        if append_listing(
            listings,
            provider=AtsProvider.ASHBY,
            slug=slug,
            company=company,
            native_id=str(job_id),
            title=str(title),
            source_url=row.get("jobUrl") or row.get("applyUrl"),
            location=str(location) if location else None,
            description=str(description) if description else None,
            posted_date=parse_iso_datetime(row.get("publishedAt")),
            is_remote=is_remote,
        ):
            skipped += 1
    return BoardReadResult(listings=listings, skipped_rows=skipped)
