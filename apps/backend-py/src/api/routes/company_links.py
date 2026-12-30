"""
Job Raider - Company Links API Route

Verified company site links for the jobs of the morning digest.

Author: Job Raider
Date: 2026-12-30
"""

import asyncio
import time
from typing import Dict, List

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ...submission.company_site_links import (
    MAX_LINK_JOBS,
    CompanyLinksResult,
    find_company_links,
)
from ...utils.logger import Components, get_logger
from . import jobs

router = APIRouter()
logger = get_logger(Components.SCRAPERS)


class CompanyLinksRequest(BaseModel):
    """Job ids of one digest, in the order of the message."""

    job_ids: List[str] = Field(..., min_length=1, max_length=MAX_LINK_JOBS)


def _find_links(job_ids: List[str]) -> CompanyLinksResult:
    """
    Load the stored jobs and find their links.

    Args:
        job_ids: Job ids; repeated and unknown ids are ignored.

    Returns:
        The links and the numbers for the log.
    """
    storage = jobs._listing_storage()
    stored = [storage.get_by_id(job_id) for job_id in dict.fromkeys(job_ids)]
    return find_company_links([listing for listing in stored if listing is not None])


@router.post("/company-links")
async def get_company_links(
    request: CompanyLinksRequest,
) -> Dict[str, List[Dict[str, str]]]:
    """
    Find company site links for up to 15 jobs, within a time limit.

    When the company site setting is off, no search runs.

    Args:
        request: Job ids of the digest.

    Returns:
        Dict with ``links``: one entry for each job with a link, with
        ``job_id``, ``url``, and ``kind`` (``job`` or ``careers``).
    """
    if not jobs._company_site_enabled():
        return {"links": []}
    started = time.monotonic()
    result = await asyncio.to_thread(_find_links, request.job_ids)
    logger.info(
        "Company links: %d of %d jobs, %d searches, %.1f s%s",
        len(result.links),
        len(request.job_ids),
        result.searches,
        time.monotonic() - started,
        ", time limit reached" if result.timed_out else "",
    )
    return {"links": result.links}
