"""
Lever Postings API reader.

Public docs: https://github.com/lever/postings-api
Endpoint: GET https://api.lever.co/v0/postings/{site}?mode=json&limit=100&skip={skip}
"""

from __future__ import annotations

from .._common import (
    MAX_BOARD_PAGES,
    PAGINATION_CAP_ERROR,
    append_listing,
    html_to_text,
    load_json_response,
    parse_epoch_ms,
)
from ..types import AtsProvider, BoardReadResult, FetchFn

API_BASE = "https://api.lever.co/v0/postings"
PAGE_SIZE = 100


def read_board(
    slug: str,
    *,
    company: str,
    fetch: FetchFn,
    eu: bool = False,
) -> BoardReadResult:
    """
    Read all published jobs from a Lever site.

    Args:
        slug: Site name from ``jobs.lever.co/{slug}``.
        company: Company display name.
        fetch: Injected HTTP fetch.
        eu: When true, use the EU API host.

    Returns:
        Mapped listings or a recorded error (rule R2).
    """
    base = "https://api.eu.lever.co/v0/postings" if eu else API_BASE
    listings: list = []
    skipped = 0
    skip = 0
    pages = 0
    while True:
        pages += 1
        url = f"{base}/{slug}?mode=json&limit={PAGE_SIZE}&skip={skip}"
        payload, err = load_json_response(url, fetch)
        if err:
            if listings:
                return BoardReadResult(
                    listings=listings,
                    skipped_rows=skipped,
                    error=f"partial: {err}",
                )
            return BoardReadResult(error=err)
        if not isinstance(payload, list):
            return BoardReadResult(error="expected JSON array")
        if not payload:
            break
        for row in payload:
            if not isinstance(row, dict):
                continue
            posting_id = row.get("id")
            title = row.get("text")
            if not posting_id or not title:
                continue
            categories = row.get("categories") or {}
            location = None
            if isinstance(categories, dict):
                location = categories.get("location")
                all_locs = categories.get("allLocations")
                if isinstance(all_locs, list) and all_locs:
                    location = ", ".join(str(x) for x in all_locs)
            workplace = str(row.get("workplaceType") or "").lower()
            is_remote = workplace == "remote"
            desc = html_to_text(
                row.get("description")
                or row.get("descriptionPlain")
                or row.get("lists")
            )
            if append_listing(
                listings,
                provider=AtsProvider.LEVER,
                slug=slug,
                company=company,
                native_id=str(posting_id),
                title=str(title),
                source_url=row.get("hostedUrl") or row.get("applyUrl"),
                location=str(location) if location else None,
                description=desc,
                posted_date=parse_epoch_ms(row.get("createdAt")),
                is_remote=is_remote,
            ):
                skipped += 1
        if len(payload) < PAGE_SIZE:
            break
        if pages >= MAX_BOARD_PAGES:
            return BoardReadResult(
                listings=listings,
                skipped_rows=skipped,
                error=PAGINATION_CAP_ERROR,
            )
        skip += PAGE_SIZE
    return BoardReadResult(listings=listings, skipped_rows=skipped)
