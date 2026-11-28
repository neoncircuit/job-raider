"""
Keyword and location filter for company-site listings (step 3).
"""

from __future__ import annotations

from ...models.job_listing import JobListing
from ...scoring.matcher import term_in_text
from ...utils.source_geography import (
    listing_allows_remote,
    listing_matches_requested_locations,
)
from ..base import SearchParams


def _keyword_match(listing: JobListing, keywords: list[str]) -> bool:
    """
    Return whether any keyword is a whole term in the title or description.

    SmartRecruiters rows have no description, so they match on the title only.

    Args:
        listing: One company-site listing.
        keywords: Pipeline keyword phrases.

    Returns:
        True when a keyword matches, or when no keyword was given.
    """
    phrases = [k.strip() for k in keywords if k and k.strip()]
    if not phrases:
        return True
    title = listing.title or ""
    description = listing.description or ""
    for phrase in phrases:
        if term_in_text(phrase, title) or term_in_text(phrase, description):
            return True
    return False


def _location_match(listing: JobListing, params: SearchParams) -> bool:
    """
    Return whether the listing matches Singapore, or remote when allowed.

    Args:
        listing: One company-site listing.
        params: Search parameters. ``remote`` means the profile allows remote.

    Returns:
        True when the listing should be kept for location.
    """
    requested = (
        [params.location.strip()]
        if params.location and params.location.strip()
        else ["Singapore"]
    )
    if listing_matches_requested_locations(listing, requested, include_missing=False):
        return True
    return bool(params.remote and listing_allows_remote(listing))


def filter_company_site_jobs(
    listings: list[JobListing], params: SearchParams
) -> list[JobListing]:
    """
    Keep listings that match a keyword and the location rule.

    Args:
        listings: Rows from one or more boards.
        params: Pipeline search parameters.

    Returns:
        Listings that pass both filters.
    """
    return [
        job
        for job in listings
        if _keyword_match(job, list(params.keywords)) and _location_match(job, params)
    ]
