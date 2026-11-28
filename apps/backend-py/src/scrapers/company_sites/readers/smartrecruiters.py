"""
SmartRecruiters Posting API reader.

Public docs: https://developers.smartrecruiters.com/docs/endpoints
Endpoint: GET https://api.smartrecruiters.com/v1/companies/{companyIdentifier}/postings

List endpoint rows do not include a job description; step 3 keyword matching uses title
(and any future detail fetch) only for SmartRecruiters listings from this reader.
"""

from __future__ import annotations

from .._common import (
    MAX_BOARD_PAGES,
    PAGINATION_CAP_ERROR,
    append_listing,
    load_json_response,
    location_from_parts,
    parse_iso_datetime,
)
from ..types import AtsProvider, BoardReadResult, FetchFn

API_BASE = "https://api.smartrecruiters.com/v1/companies"
PAGE_SIZE = 100


def read_board(
    slug: str,
    *,
    company: str,
    fetch: FetchFn,
) -> BoardReadResult:
    """
    Read active postings from a SmartRecruiters company board.

    Args:
        slug: Company identifier from ``careers.smartrecruiters.com/{slug}``.
        company: Company display name (fallback: API company name).
        fetch: Injected fetch.

    Returns:
        Mapped listings or a recorded error (rule R2).
    """
    listings: list = []
    skipped = 0
    offset = 0
    total: int | None = None
    pages = 0
    while total is None or offset < total:
        pages += 1
        url = f"{API_BASE}/{slug}/postings?limit={PAGE_SIZE}&offset={offset}"
        payload, err = load_json_response(url, fetch)
        if err:
            if listings:
                return BoardReadResult(
                    listings=listings,
                    skipped_rows=skipped,
                    error=f"partial: {err}",
                )
            return BoardReadResult(error=err)
        if not isinstance(payload, dict):
            return BoardReadResult(error="expected JSON object")
        content = payload.get("content")
        if content is None:
            return BoardReadResult(error="missing content array")
        if not isinstance(content, list):
            return BoardReadResult(error="content is not a list")
        if total is None:
            try:
                total = int(payload.get("totalFound", 0))
            except (TypeError, ValueError):
                total = len(content)
        for row in content:
            if not isinstance(row, dict):
                continue
            title = row.get("name")
            posting_id = row.get("id") or row.get("uuid")
            if not title or not posting_id:
                continue
            comp = row.get("company")
            company_name = company
            if isinstance(comp, dict) and comp.get("name"):
                company_name = str(comp["name"])
            loc = row.get("location") or {}
            location = None
            is_remote = False
            if isinstance(loc, dict):
                is_remote = bool(loc.get("remote"))
                location = loc.get("fullLocation")
                if not location:
                    location = location_from_parts(
                        loc.get("city"),
                        loc.get("region"),
                        loc.get("country"),
                    )
            apply = f"https://jobs.smartrecruiters.com/{slug}/{posting_id}"
            if append_listing(
                listings,
                provider=AtsProvider.SMARTRECRUITERS,
                slug=slug,
                company=company_name,
                native_id=str(posting_id),
                title=str(title),
                source_url=apply,
                location=str(location) if location else None,
                description=None,
                posted_date=parse_iso_datetime(row.get("releasedDate")),
                is_remote=is_remote,
            ):
                skipped += 1
        if not content:
            break
        if len(content) < PAGE_SIZE:
            break
        if pages >= MAX_BOARD_PAGES:
            return BoardReadResult(
                listings=listings,
                skipped_rows=skipped,
                error=PAGINATION_CAP_ERROR,
            )
        offset += len(content)
    return BoardReadResult(listings=listings, skipped_rows=skipped)
