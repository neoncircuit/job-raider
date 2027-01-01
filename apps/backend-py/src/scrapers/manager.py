"""
Job Raider - Scraper Manager

This module provides a manager for orchestrating multiple scrapers
with parallel execution and rate limiting.

Author: Job Raider
Date: 2026-04-20
"""

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Type

from ..models.job_listing import JobListing, JobListingCollection, JobSource
from ..utils.logger import Components, get_logger
from .base import BaseScraper, RateLimitError, SearchParams
from .careersatgov_scraper import CareersAtGovScraper, careersatgov_enabled
from .company_sites.company_sites_scraper import (
    CompanySitesScraper,
    company_sites_enabled,
)
from .jobstreet_scraper import JobStreetScraper, jobstreet_enabled
from .jsearch_scraper import JSearchScraper
from .linkedin_scraper import LINKEDIN_REFUSAL_WAIT_SEC, LinkedInScraper
from .mycareersfuture_scraper import MyCareersFutureScraper, mcf_enabled

# Sources that a run searches only when the user selects them. LinkedIn refuses
# most searches and its rules do not allow automated access without permission.
OPT_IN_SOURCES = frozenset({JobSource.LINKEDIN, JobSource.JOBSTREET})


def default_search_sources() -> List[JobSource]:
    """
    Return the sources a pipeline run uses when the request lists none.

    The sources in ``OPT_IN_SOURCES`` are registered but are not part of the
    default run set. Careers@Gov follows ``careersatgov_enabled()``.

    Returns:
        Sources to search by default.
    """
    return [source for source in available_sources() if source not in OPT_IN_SOURCES]


def available_sources() -> List[JobSource]:
    """List the job sources that the scraper manager registers.

    LinkedIn and JSearch are always available. MyCareersFuture, JobStreet,
    and Careers@Gov are available only when their environment kill switch
    allows them. The CLI and ``ScraperManager`` both use this list, so the
    sources a user can pick match the scrapers that exist.

    Returns:
        Available sources in registration order.
    """
    sources: List[JobSource] = [JobSource.LINKEDIN, JobSource.JSEARCH]
    if mcf_enabled():
        sources.append(JobSource.MYCAREERSFUTURE)
    if jobstreet_enabled():
        sources.append(JobSource.JOBSTREET)
    if careersatgov_enabled():
        sources.append(JobSource.CAREERSATGOV)
    if company_sites_enabled():
        sources.append(JobSource.COMPANY_SITE)
    return sources


# Sources whose searches run one at a time: MyCareersFuture times out under
# load, JSearch has a small plan with a rate limit, and LinkedIn refuses
# many requests at the same time.
SERIAL_SOURCES = frozenset(
    {JobSource.MYCAREERSFUTURE, JobSource.JSEARCH, JobSource.LINKEDIN}
)

# MyCareersFuture stops for the run after this many failed searches in a row.
MCF_MAX_FAILURES_IN_ROW = 2

# A refused LinkedIn search is tried once more after
# ``LINKEDIN_REFUSAL_WAIT_SEC``. This limit on waits keeps a run short.
LINKEDIN_MAX_WAITS = 3

# Wait between two LinkedIn searches. LinkedIn refuses search pages that
# follow each other too fast.
LINKEDIN_SEARCH_GAP_SEC = 15

# Each keyword search gets at least this many results, so a long keyword
# list does not shrink every search to almost nothing.
MIN_RESULTS_PER_KEYWORD = 10


def keyword_searches(params: SearchParams) -> List[SearchParams]:
    """
    Split a search into one search per keyword phrase.

    The total ``limit`` is shared between the keywords (at least
    ``MIN_RESULTS_PER_KEYWORD`` each), so more keywords do not multiply the
    number of listings that the later stages must score.

    Args:
        params: The search, with one or more keyword phrases.

    Returns:
        One search per non-empty keyword phrase, in order. With no keyword,
        the search as given (the scrapers use their own default).
    """
    phrases: List[str] = []
    for keyword in params.keywords:
        phrase = (keyword or "").strip()
        if phrase and phrase.lower() not in {p.lower() for p in phrases}:
            phrases.append(phrase)
    if len(phrases) <= 1:
        return [params.model_copy(update={"keywords": phrases})]
    per_search = max(MIN_RESULTS_PER_KEYWORD, math.ceil(params.limit / len(phrases)))
    return [
        params.model_copy(update={"keywords": [phrase], "limit": per_search})
        for phrase in phrases
    ]


class ScraperManager:
    """
    Manager for running multiple scrapers in parallel.

    Handles rate limiting, deduplication, and storage of results.
    """

    def __init__(
        self,
        output_dir: str = "data/listings",
        max_workers: int = 3,
        deduplicate: bool = True,
    ):
        """
        Initialize the scraper manager.

        Args:
            output_dir: Directory to store scraped listings
            max_workers: Maximum number of concurrent scrapers
            deduplicate: Whether to deduplicate results across sources
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.max_workers = max_workers
        self.deduplicate = deduplicate

        # Initialize scrapers (MCF / JobStreet / CAG are kill-switched via env)
        scraper_classes: Dict[JobSource, Type[BaseScraper]] = {
            JobSource.LINKEDIN: LinkedInScraper,
            JobSource.JSEARCH: JSearchScraper,
            JobSource.MYCAREERSFUTURE: MyCareersFutureScraper,
            JobSource.JOBSTREET: JobStreetScraper,
            JobSource.CAREERSATGOV: CareersAtGovScraper,
            JobSource.COMPANY_SITE: CompanySitesScraper,
        }
        self.scrapers: Dict[JobSource, BaseScraper] = {
            source: scraper_classes[source]() for source in available_sources()
        }

        self.logger = get_logger(Components.SCRAPERS)

    def search_all(
        self,
        params: SearchParams,
        sources: Optional[List[JobSource]] = None,
    ) -> JobListingCollection:
        """
        Search across multiple job boards in parallel, one search per keyword.

        Each keyword is its own search phrase ("python engineer" is one
        phrase), so each source is searched once for each keyword and the
        results are merged. A single search with all keywords would match
        only postings that contain every keyword (often none). Company-site
        boards are read once for the call; each keyword thread filters that
        read.

        Args:
            params: Search parameters
            sources: List of sources to search (all if None)

        Returns:
            Combined JobListingCollection with results from all sources. Its
            metadata ``searches`` lists each source and keyword with the
            count found, or the error of a failed search.
        """
        if sources is None:
            sources = [
                source for source in default_search_sources() if source in self.scrapers
            ]

        company_scraper = self.scrapers.get(JobSource.COMPANY_SITE)
        share_company_run = (
            isinstance(company_scraper, CompanySitesScraper)
            and JobSource.COMPANY_SITE in sources
        )
        if share_company_run and isinstance(company_scraper, CompanySitesScraper):
            company_scraper.begin_run(list(params.keywords))
        try:
            return self._collect_searches(params, sources)
        finally:
            if share_company_run and isinstance(company_scraper, CompanySitesScraper):
                company_scraper.end_run()

    def _collect_searches(
        self,
        params: SearchParams,
        sources: List[JobSource],
    ) -> JobListingCollection:
        """
        Run one search per keyword and source, then merge the listings.

        Args:
            params: Search parameters.
            sources: Sources to search.

        Returns:
            Combined listings and per-search records.
        """
        searches = keyword_searches(params)
        self.logger.info(
            f"Searching {len(sources)} sources x {len(searches)} keyword searches "
            f"with params: {params}"
        )

        all_listings: List[JobListing] = []
        records: List[Dict[str, Any]] = []

        active = [source for source in sources if source in self.scrapers]
        serial_sources = [source for source in active if source in SERIAL_SOURCES]
        parallel_sources = [source for source in active if source not in SERIAL_SOURCES]

        # Each one-at-a-time source gets its own worker, so they run side by
        # side and do not take workers from the rest.
        workers = self.max_workers + len(serial_sources)
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(self._run_serial_source, source, searches)
                for source in serial_sources
            ]
            futures += [
                executor.submit(self._run_one_search, source, search)
                for source in parallel_sources
                for search in searches
            ]
            for future in as_completed(futures):
                rows, listings = future.result()
                records.extend(rows)
                all_listings.extend(listings)

        order = {" ".join(s.keywords): i for i, s in enumerate(searches)}
        records.sort(key=lambda r: (r["source"], order.get(r["keyword"], 0)))

        discovery_payload: Dict[str, Any] | None = None
        for row in records:
            if row.get("source") != JobSource.COMPANY_SITE.value:
                continue
            # Pop from every company-site row so the private key never
            # reaches the run record; keep the first payload.
            payload = row.pop("_discovery_payload", None)
            if discovery_payload is None and isinstance(payload, dict):
                discovery_payload = payload
        if discovery_payload is not None:
            for row in records:
                if row.get("source") == JobSource.COMPANY_SITE.value:
                    row["discovery"] = discovery_payload
                    break

        # Create combined collection
        combined = JobListingCollection(
            listings=all_listings,
            metadata={
                "sources_searched": [s.value for s in sources],
                "search_params": params.model_dump(),
                "scraped_at": datetime.now().isoformat(),
                "searches": records,
            },
        )

        # Deduplicate if enabled
        if self.deduplicate:
            combined = combined.deduplicate()
            self.logger.info(
                f"After deduplication: {combined.total_count} unique listings"
            )

        # Save results
        self._save_results(combined)

        return combined

    @staticmethod
    def _jsearch_quota_error(error: str | None) -> bool:
        """
        Return whether a JSearch failure should stop further JSearch calls.

        Args:
            error: Error text on a search record.

        Returns:
            True for HTTP 403 or 429 in the message.
        """
        if not error:
            return False
        text = str(error)
        return "HTTP 403" in text or "HTTP 429" in text

    @staticmethod
    def _jsearch_stop_reason(error: str) -> str:
        """
        Build the skip reason text after a JSearch quota error.

        Args:
            error: Raw error on the first failing JSearch row.

        Returns:
            A short reason such as ``stopped after HTTP 429``.
        """
        if "HTTP 403" in error:
            return "stopped after HTTP 403"
        if "HTTP 429" in error:
            return "stopped after HTTP 429"
        return "stopped after JSearch HTTP error"

    @staticmethod
    def _linkedin_refused(source: JobSource, error: str | None) -> bool:
        """
        Return whether LinkedIn refused a search.

        Args:
            source: The source that ran the search.
            error: Error text on the search record, or None.

        Returns:
            True for a ``RateLimitError`` of LinkedIn.
        """
        return source == JobSource.LINKEDIN and str(error).startswith(
            RateLimitError.__name__
        )

    @classmethod
    def _serial_stop_reason(
        cls, source: JobSource, error: str | None, failures_in_row: int
    ) -> str | None:
        """
        Decide if a one-at-a-time source stops for the rest of the run.

        JSearch stops after its first HTTP 403 or 429 (plan or rate limit).
        LinkedIn stops after a refused search; ``_run_serial_source`` has
        already tried that search again by then.
        MyCareersFuture stops after ``MCF_MAX_FAILURES_IN_ROW`` failed
        searches in a row, because each failed search costs about 100 s of
        time-outs and retries.

        Args:
            source: The source that ran the search.
            error: Error text of the last search, or None.
            failures_in_row: Failed searches in a row, the last one included.

        Returns:
            The skip reason for the remaining searches, or None to go on.
        """
        if source == JobSource.JSEARCH and cls._jsearch_quota_error(error):
            return cls._jsearch_stop_reason(str(error))
        if cls._linkedin_refused(source, error):
            return "stopped after LinkedIn refused a request"
        if (
            source == JobSource.MYCAREERSFUTURE
            and failures_in_row >= MCF_MAX_FAILURES_IN_ROW
        ):
            return f"stopped after {failures_in_row} failed searches in a row"
        return None

    @staticmethod
    def _skipped_record(
        source: JobSource, search: SearchParams, reason: str
    ) -> Dict[str, Any]:
        """
        Build the row of a search that did not run.

        Args:
            source: The source of the search.
            search: The keyword search that was not run.
            reason: Why the search was skipped.

        Returns:
            A metadata row with ``skip_reason`` set.
        """
        return {
            "source": source.value,
            "keyword": " ".join(search.keywords),
            "count": 0,
            "error": None,
            "skip_reason": reason,
        }

    def _run_serial_source(
        self, source: JobSource, searches: List[SearchParams]
    ) -> tuple[List[Dict[str, Any]], List[JobListing]]:
        """
        Run the searches of one source one at a time, with an early stop.

        A search that LinkedIn refuses is tried once more after
        ``LINKEDIN_REFUSAL_WAIT_SEC``, at most ``LINKEDIN_MAX_WAITS`` times
        in a run. LinkedIn searches also have ``LINKEDIN_SEARCH_GAP_SEC``
        between them.

        Args:
            source: A source in ``SERIAL_SOURCES``.
            searches: The keyword searches of the run.

        Returns:
            One record for each search (run or skipped) and the listings.
        """
        records: List[Dict[str, Any]] = []
        listings: List[JobListing] = []
        stop_reason: str | None = None
        failures_in_row = 0
        waits = 0
        for index, search in enumerate(searches):
            if stop_reason:
                records.append(self._skipped_record(source, search, stop_reason))
                continue
            if source == JobSource.LINKEDIN and index > 0:
                time.sleep(LINKEDIN_SEARCH_GAP_SEC)
            record, found = self._run_search_record(source, search)
            if (
                self._linkedin_refused(source, record["error"])
                and waits < LINKEDIN_MAX_WAITS
            ):
                waits += 1
                self.logger.warning(
                    "%s refused a search; try it again in %d s",
                    source.value,
                    LINKEDIN_REFUSAL_WAIT_SEC,
                )
                time.sleep(LINKEDIN_REFUSAL_WAIT_SEC)
                record, found = self._run_search_record(source, search)
            records.append(record)
            listings.extend(found)
            failures_in_row = failures_in_row + 1 if record.get("error") else 0
            stop_reason = self._serial_stop_reason(
                source, record.get("error"), failures_in_row
            )
            if stop_reason:
                self.logger.error(
                    "%s stopped for this run: %s", source.value, stop_reason
                )
        return records, listings

    def _run_one_search(
        self, source: JobSource, search: SearchParams
    ) -> tuple[List[Dict[str, Any]], List[JobListing]]:
        """
        Run one search of a parallel source.

        Args:
            source: Job board to query.
            search: Keyword parameters.

        Returns:
            A one-row record list and the listings, in the same shape as
            ``_run_serial_source``.
        """
        record, listings = self._run_search_record(source, search)
        return [record], listings

    def _run_search_record(
        self, source: JobSource, search: SearchParams
    ) -> tuple[Dict[str, Any], List[JobListing]]:
        """
        Run one source search and build its metadata row.

        Args:
            source: Job board to query.
            search: Keyword parameters.

        Returns:
            The search record and any listings returned.
        """
        keyword = " ".join(search.keywords)
        record: Dict[str, Any] = {
            "source": source.value,
            "keyword": keyword,
            "count": 0,
            "error": None,
        }
        listings: List[JobListing] = []
        try:
            collection = self._search_source(source, search)
            listings = list(collection.listings)
            record["count"] = len(listings)
            meta = collection.metadata or {}
            if source == JobSource.COMPANY_SITE:
                if "boards" in meta:
                    record["boards"] = meta["boards"]
                if "requests" in meta:
                    record["requests"] = meta["requests"]
                if "discovery" in meta:
                    record["_discovery_payload"] = meta["discovery"]
            self.logger.info(
                f"{source.value} [{keyword}]: found {len(listings)} listings"
            )
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"[:300]
            self.logger.error(
                f"{source.value} [{keyword}]: scraping failed - {str(exc)}"
            )
        return record, listings

    def _search_source(
        self,
        source: JobSource,
        params: SearchParams,
    ) -> JobListingCollection:
        """
        Search a single job source.

        Args:
            source: Job board to search
            params: Search parameters

        Returns:
            JobListingCollection with results
        """
        scraper = self.scrapers[source]
        return scraper.search(params)

    def _save_results(self, collection: JobListingCollection) -> None:
        """
        Save scraping results to file.

        Args:
            collection: Job listing collection to save
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"listings_{timestamp}.json"
        filepath = self.output_dir / filename

        try:
            # Convert to dict for JSON serialization
            data = {
                "total_count": collection.total_count,
                "scraped_at": collection.scraped_at.isoformat(),
                "metadata": collection.metadata,
                "listings": [listing.model_dump() for listing in collection.listings],
            }

            with open(filepath, "w") as f:
                json.dump(data, f, indent=2, default=str)

            self.logger.info(f"Saved results to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save results: {str(e)}")

    def load_recent_results(
        self,
        hours: int = 24,
    ) -> List[JobListingCollection]:
        """
        Load recent scraping results from files.

        Args:
            hours: Only load results from last N hours

        Returns:
            List of JobListingCollections
        """
        collections = []
        cutoff_time = datetime.now().timestamp() - (hours * 3600)

        for filepath in self.output_dir.glob("listings_*.json"):
            try:
                # Check file modification time
                if filepath.stat().st_mtime < cutoff_time:
                    continue

                with open(filepath, "r") as f:
                    data = json.load(f)

                # Convert back to JobListing objects
                listings = [JobListing(**listing) for listing in data["listings"]]

                collection = JobListingCollection(
                    listings=listings,
                    total_count=data["total_count"],
                    metadata=data.get("metadata", {}),
                )

                collections.append(collection)

            except Exception as e:
                self.logger.error(f"Failed to load {filepath}: {str(e)}")
                continue

        return collections

    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about scraper performance.

        Returns:
            Dictionary with scraper stats
        """
        stats = {
            "available_scrapers": list(self.scrapers.keys()),
            "scraper_stats": {},
        }

        for source, scraper in self.scrapers.items():
            stats["scraper_stats"][source.value] = scraper.stats

        return stats
