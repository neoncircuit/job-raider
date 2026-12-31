"""
Job Raider - Company Site Links

Finds verified company site links for the jobs of one morning digest. Nobody
checks these links before they are sent, so the rules are stricter than for the
"Find company site" button: a doubtful page gives no link. The number of web
searches and the total time are limited, so the digest is never held up.

Author: Job Raider
Date: 2026-12-30
"""

from __future__ import annotations

import re
import threading
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Dict, List, Optional, Sequence

from ..generation.company_mission_search import fetch_page
from ..generation.web_search import web_search
from ..models.job_listing import JobListing, JobSource
from ..utils.logger import Components, get_logger
from .company_site import (
    LEVEL_CAREERS,
    LEVEL_EXACT,
    FetchFn,
    SearchFn,
    find_company_site,
    is_official_url,
    is_singapore_host,
)
from .company_site_cache import CompanySiteCache, get_company_site

logger = get_logger(Components.SCRAPERS)

MAX_LINK_JOBS = 15
MAX_SEARCHES = 20
MAX_WORKERS = 3
TIME_LIMIT_S = 90.0
# The finder sends at most two queries for one job.
SEARCHES_PER_JOB = 2

KIND_JOB = "job"
KIND_CAREERS = "careers"

# Singapore law makes an agency show its licence number (99C4599) or the
# registration number of its consultant (R2197058) in a job ad.
_AGENCY_LICENCE = re.compile(r"\b(?:\d{2}[CS]\d{4}|R\d{7})\b")
_AGENCY_NAME = re.compile(
    r"\b(?:recruit(?:ment|ers?|ing)?|personnel|staffing|manpower|headhunt(?:ers?|ing)?"
    r"|human resources?|executive search|employment agency)\b",
    re.IGNORECASE,
)

_OFFICIAL_SOURCES = frozenset({JobSource.COMPANY_SITE, JobSource.CAREERSATGOV})


class SearchStoppedError(Exception):
    """
    The time limit is over, so no new search may start.

    This is not a ``RequestException``: the finder must not take it for a
    failed search, because a job that was cut short has no result to cache.
    """


@dataclass
class CompanyLinksResult:
    """
    Links for one digest, with the numbers for the log.

    Attributes:
        links: One dict for each job with a link: ``job_id``, ``url``, ``kind``.
        searches: Number of web searches that were sent.
        timed_out: True when the time limit stopped at least one job.
    """

    links: List[Dict[str, str]] = field(default_factory=list)
    searches: int = 0
    timed_out: bool = False


class _SearchBudget:
    """Shared count of web searches for one call. Safe for threads."""

    def __init__(self, limit: int, search: SearchFn) -> None:
        """
        Start with a full budget.

        Args:
            limit: Maximum number of searches.
            search: Function that does one web search.
        """
        self._left = limit
        self._search = search
        self._lock = threading.Lock()
        self._stopped = threading.Event()
        self.used = 0

    def reserve(self) -> bool:
        """
        Keep enough searches for one job.

        Returns:
            True when the job may start.
        """
        with self._lock:
            if self._stopped.is_set() or self._left < SEARCHES_PER_JOB:
                return False
            self._left -= SEARCHES_PER_JOB
            return True

    def give_back(self, used: int) -> None:
        """
        Return the reserved searches that a job did not use.

        Args:
            used: Number of searches that the job sent.
        """
        with self._lock:
            self._left += SEARCHES_PER_JOB - used

    def search(self, query: str) -> List[Dict[str, str]]:
        """
        Send one search and count it.

        Args:
            query: Search query.

        Returns:
            Search result rows.

        Raises:
            SearchStoppedError: When the time limit is over.
        """
        with self._lock:
            if self._stopped.is_set():
                raise SearchStoppedError
            self.used += 1
        return self._search(query)

    def stop(self) -> None:
        """Refuse all later searches."""
        self._stopped.set()


def _is_official(listing: JobListing) -> bool:
    """
    Tell whether the job link already opens an official site.

    Args:
        listing: Stored job.

    Returns:
        True for an official source, or a link on the company site or its ATS.
    """
    if listing.source in _OFFICIAL_SOURCES:
        return True
    url = str(listing.source_url or "")
    return bool(url) and is_official_url(url, listing.company)


def _is_agency(listing: JobListing) -> bool:
    """
    Tell whether a recruitment agency posted the job for another employer.

    The site of an agency is not the site of the employer, so such a job gets
    no link. The job board mark is the best sign; the licence number and the
    name cover the other job boards.

    Args:
        listing: Stored job.

    Returns:
        True when one of the signs is present.
    """
    return bool(
        (listing.metadata or {}).get("mcf_agency") is True
        or _AGENCY_LICENCE.search(listing.description or "")
        or _AGENCY_NAME.search(listing.company)
    )


def _link_from_payload(
    job_id: str, payload: Dict[str, Any]
) -> Optional[Dict[str, str]]:
    """
    Apply the digest rules to one finder result.

    An exact job page must be in Singapore. A careers page must be on a
    Singapore host, because a company abroad can have the same name.

    Args:
        job_id: Job ID.
        payload: Finder result, new or from the cache.

    Returns:
        The link dict, or None when the page is not certain enough.
    """
    url = str(payload.get("url") or "")
    if not url.startswith(("https://", "http://")):
        return None
    level = payload.get("level")
    if level == LEVEL_EXACT and payload.get("in_singapore") is True:
        return {"job_id": job_id, "url": url, "kind": KIND_JOB}
    if level == LEVEL_CAREERS and is_singapore_host(url):
        return {"job_id": job_id, "url": url, "kind": KIND_CAREERS}
    return None


def _find_one(
    listing: JobListing,
    cache: CompanySiteCache,
    budget: _SearchBudget,
    fetch: FetchFn,
) -> Optional[Dict[str, str]]:
    """
    Find the link of one job, from the cache when possible.

    Args:
        listing: Stored job.
        cache: Finder result cache.
        budget: Shared search budget.
        fetch: Function that loads one page.

    Returns:
        The link dict, or None.
    """
    cached = cache.get(listing.job_id)
    if cached is not None:
        return _link_from_payload(listing.job_id, cached)
    if not budget.reserve():
        return None
    used = 0

    def counted_search(query: str) -> List[Dict[str, str]]:
        nonlocal used
        used += 1
        return budget.search(query)

    try:
        payload = get_company_site(
            listing.job_id,
            listing.company,
            listing.title,
            cache=cache,
            finder=partial(find_company_site, search=counted_search, fetch=fetch),
        )
    except SearchStoppedError:
        return None
    except Exception as exc:
        logger.warning("Company link search failed: %s", type(exc).__name__)
        return None
    finally:
        budget.give_back(used)
    return _link_from_payload(listing.job_id, payload)


def find_company_links(
    listings: Sequence[JobListing],
    *,
    cache: Optional[CompanySiteCache] = None,
    search: SearchFn = web_search,
    fetch: FetchFn = fetch_page,
    max_searches: int = MAX_SEARCHES,
    max_workers: int = MAX_WORKERS,
    time_limit_s: float = TIME_LIMIT_S,
) -> CompanyLinksResult:
    """
    Find the company site links for the jobs of one digest.

    Jobs that are already on an official site, and jobs from recruitment
    agencies, are left out. A job that is not
    ready at the time limit has no link.

    Args:
        listings: Jobs in digest order.
        cache: Finder result cache; the default folder when None.
        search: Function that does one web search.
        fetch: Function that loads one page.
        max_searches: Maximum web searches for the call.
        max_workers: Maximum jobs at the same time.
        time_limit_s: Maximum seconds for the call.

    Returns:
        The links in the order of ``listings``, and the numbers for the log.
    """
    store = cache if cache is not None else CompanySiteCache()
    budget = _SearchBudget(max_searches, search)
    pool = ThreadPoolExecutor(max_workers=max_workers)
    futures = [
        pool.submit(_find_one, listing, store, budget, fetch)
        for listing in listings
        if not _is_official(listing) and not _is_agency(listing)
    ]
    done, late = wait(futures, timeout=time_limit_s)
    budget.stop()
    pool.shutdown(wait=False, cancel_futures=True)
    found = [future.result() for future in futures if future in done]
    return CompanyLinksResult(
        links=[link for link in found if link is not None],
        searches=budget.used,
        timed_out=bool(late),
    )
