"""
Drop a company-site listing when a portal copy is already in the batch.
"""

from __future__ import annotations

from ...models.duplicates import normalize_company_name, normalize_title_or_location
from ...models.job_listing import JobListing
from ...utils.source_geography import is_singapore_query, source_value


def _same_portal_job(portal: JobListing, company_site: JobListing) -> bool:
    """
    Return whether a portal row and a company-site row are the same job.

    Company and title must match. Locations match when the text is the same,
    or when both locations are in Singapore.

    Args:
        portal: Listing from a source other than company site.
        company_site: Company-site listing.

    Returns:
        True when the company-site row is a copy of the portal row.
    """
    portal_company = normalize_company_name(portal.company)
    site_company = normalize_company_name(company_site.company)
    portal_title = normalize_title_or_location(portal.title)
    site_title = normalize_title_or_location(company_site.title)
    if not portal_company or not site_company or not portal_title or not site_title:
        return False
    if portal_company != site_company or portal_title != site_title:
        return False
    portal_location = normalize_title_or_location(portal.location)
    site_location = normalize_title_or_location(company_site.location)
    if portal_location and portal_location == site_location:
        return True
    return bool(
        is_singapore_query(portal.location)
        and is_singapore_query(company_site.location)
    )


def drop_company_site_portal_copies(listings: list[JobListing]) -> list[JobListing]:
    """
    Keep the portal listing when a company-site row is the same job.

    Args:
        listings: Listings that already have unique job ids.

    Returns:
        Listings with company-site copies of a portal job removed.
    """
    portals = [job for job in listings if source_value(job.source) != "company_site"]
    kept: list[JobListing] = []
    for job in listings:
        if source_value(job.source) == "company_site" and any(
            _same_portal_job(portal, job) for portal in portals
        ):
            continue
        kept.append(job)
    return kept
