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


def lever_posting_description(row: dict[str, object]) -> str:
    """
    Build full posting text from a Lever list reply row.

    The list endpoint includes ``description``, structured ``lists``, and
    ``additional`` sections. All are kept in order for keyword search.

    Args:
        row: One posting object from the Lever JSON array.

    Returns:
        Plain text for the job description field.
    """
    parts: list[str] = []
    main = row.get("descriptionPlain") or row.get("description")
    if main:
        intro = html_to_text(str(main))
        if intro:
            parts.append(intro)
    lists = row.get("lists")
    if isinstance(lists, list):
        for item in lists:
            if not isinstance(item, dict):
                continue
            heading = item.get("text")
            content = item.get("content")
            block_parts: list[str] = []
            if heading:
                heading_text = html_to_text(str(heading))
                if heading_text:
                    block_parts.append(heading_text)
            if content:
                body_text = html_to_text(str(content))
                if body_text:
                    block_parts.append(body_text)
            if block_parts:
                parts.append("\n".join(block_parts))
    additional = row.get("additionalPlain") or row.get("additional")
    if additional:
        footer = html_to_text(str(additional))
        if footer:
            parts.append(footer)
    return "\n\n".join(part for part in parts if part.strip())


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
            desc = lever_posting_description(row)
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
