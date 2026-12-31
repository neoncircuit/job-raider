"""
Job Raider - MyCareersFuture scraper

Public JSON HTTP adapter for Singapore's MyCareersFuture portal.
No login, no Playwright. Cap pages aggressively; disable with MCF_ENABLED=0.

Author: Job Raider
Date: 2026-08-14
"""

from __future__ import annotations

import logging
import os
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests

from ..models.job_listing import (
    ExperienceLevel,
    JobListing,
    JobListingCollection,
    JobRequirement,
    JobSource,
    JobType,
    SalaryRange,
    Skill,
    WorkMode,
)
from ..utils.source_geography import singapore_board_applies
from .base import BaseScraper, ScrapingException, SearchParams

logger = logging.getLogger(__name__)

MCF_API_BASE = "https://api.mycareersfuture.gov.sg/v2"
MCF_PUBLIC_JOB_BASE = "https://www.mycareersfuture.gov.sg/job"

# Careful caps: never unbounded dump of the portal inventory. Search rows
# have no description, so each one costs a detail call: keep one page.
DEFAULT_PAGE_SIZE = 20
MAX_PAGES = 1
MAX_RESULTS = 20

# The extra entry-level search (fresh graduate mode). These jobs are few (37 of
# 1,003 for "Software Engineer"), so the usual page almost never has them.
ENTRY_LEVEL_POSITION = "Fresh/entry level"
ENTRY_LEVEL_MAX_PAGES = 2
ENTRY_LEVEL_MAX_RESULTS = 40

# Detail rows kept for the life of the scraper, so a job that two keywords
# find is fetched once. The backend starts fresh for each morning run.
DETAIL_CACHE_MAX = 500


def mcf_enabled() -> bool:
    """
    Return whether the MyCareersFuture adapter is enabled.

    Args:
        None.

    Returns:
        True unless ``MCF_ENABLED`` is set to a falsey value
        (``0``, ``false``, ``no``, ``off``).
    """
    raw = os.environ.get("MCF_ENABLED", "true").strip().lower()
    return raw not in {"0", "false", "no", "off"}


class MyCareersFutureScraper(BaseScraper):
    """
    Search MyCareersFuture via its public JSON jobs endpoint.

    Uses ``api.mycareersfuture.gov.sg/v2/jobs``. This is not a formally
    documented developer API; treat as personal-use tooling with rate
    limits and hard result caps.
    """

    def __init__(self, **kwargs: Any):
        """
        Initialize the MCF scraper.

        Args:
            **kwargs: Forwarded to ``BaseScraper`` (rate_limit, timeout, …).
        """
        kwargs.setdefault("rate_limit", 1.5)
        kwargs.setdefault("timeout", 30)
        super().__init__(**kwargs)
        self._detail_cache: Dict[str, Dict[str, Any]] = {}
        # A failed search can take about 100 seconds, so one failure is enough.
        self._entry_level_failed = False
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": "JobRaider/1.0 (personal-use; MyCareersFuture adapter)",
            }
        )

    @property
    def source_name(self) -> JobSource:
        """Return the JobSource enum for MyCareersFuture."""
        return JobSource.MYCAREERSFUTURE

    @property
    def base_url(self) -> str:
        """Return the MCF API base URL."""
        return MCF_API_BASE

    def build_search_url(self, params: SearchParams) -> str:
        """
        Not used for JSON API scrapers.

        Args:
            params: Search parameters (ignored).

        Raises:
            NotImplementedError: Always.
        """
        raise NotImplementedError(
            "MyCareersFutureScraper uses search() directly, not build_search_url()"
        )

    def parse_job_listings(self, html: str) -> List[JobListing]:
        """
        Not used for JSON API scrapers.

        Args:
            html: Raw HTML (ignored).

        Raises:
            NotImplementedError: Always.
        """
        raise NotImplementedError(
            "MyCareersFutureScraper parses JSON responses, not HTML"
        )

    def search(self, params: SearchParams) -> JobListingCollection:
        """
        Search MyCareersFuture for jobs matching the keywords.

        With ``include_entry_level``, a second search reads the jobs that the
        board marks "Fresh/entry level". An error there keeps the first jobs.

        Args:
            params: Keywords, optional location, and result limit.

        Returns:
            JobListingCollection of mapped MCF listings.

        Raises:
            ScrapingException: When the adapter is disabled or the HTTP call fails.
        """
        if not mcf_enabled():
            raise ScrapingException(
                "MyCareersFuture adapter is disabled (MCF_ENABLED=0)"
            )

        if not singapore_board_applies(params.location, remote=params.remote):
            logger.info(
                "Skipping MyCareersFuture: location %r is outside Singapore/remote",
                params.location,
            )
            return JobListingCollection(
                listings=[],
                source=self.source_name,
                metadata={
                    "search_params": params.model_dump(),
                    "skipped": True,
                    "skip_reason": "location_outside_singapore",
                    "searched_at": datetime.now().isoformat(),
                },
            )

        query = " ".join(params.keywords).strip() or "software"
        limit = max(1, min(params.limit or MAX_RESULTS, MAX_RESULTS))
        page_size = min(DEFAULT_PAGE_SIZE, limit)
        max_pages = min(MAX_PAGES, (limit + page_size - 1) // page_size)

        listings, total, pages_fetched = self._search_pages(
            query, limit=limit, page_size=page_size, max_pages=max_pages
        )

        logger.info(
            "MyCareersFuture returned %d jobs for query=%r (total=%s)",
            len(listings),
            query,
            total,
        )
        if params.include_entry_level and not self._entry_level_failed:
            listings = self._with_entry_level(query, listings)
        return JobListingCollection(
            listings=listings,
            source=self.source_name,
            metadata={
                "search_params": params.model_dump(),
                "mcf_query": query,
                "searched_at": datetime.now().isoformat(),
                "total_results": total,
                "pages_fetched": pages_fetched,
            },
        )

    def _search_pages(
        self,
        query: str,
        *,
        limit: int,
        page_size: int,
        max_pages: int,
        entry_level: bool = False,
    ) -> Tuple[List[JobListing], Optional[int], int]:
        """
        Read the result pages of one search.

        Args:
            query: Keyword search string.
            limit: Maximum number of jobs.
            page_size: Results per page.
            max_pages: Maximum number of pages.
            entry_level: Whether to ask only for entry-level jobs.

        Returns:
            The jobs, the total that the board reports, and the pages read.

        Raises:
            ScrapingException: When a page fails.
        """
        listings: List[JobListing] = []
        total: Optional[int] = None
        pages_fetched = 0

        for page in range(max_pages):
            if len(listings) >= limit:
                break
            self._rate_limit_wait()
            payload = self._fetch_page(
                query=query, page=page, page_size=page_size, entry_level=entry_level
            )
            pages_fetched += 1
            if total is None:
                total = payload.get("total")
            results = payload.get("results") or []
            if not results:
                break
            for raw in results:
                if len(listings) >= limit:
                    break
                try:
                    listings.append(self._parse_job(self._with_details(raw)))
                except Exception as exc:  # noqa: BLE001 — skip bad rows
                    logger.warning("Skipping MCF job parse error: %s", exc)
            if len(results) < page_size:
                break
        return listings, total, pages_fetched

    def _with_entry_level(
        self, query: str, listings: List[JobListing]
    ) -> List[JobListing]:
        """
        Add the entry-level jobs of a search to its usual jobs.

        Args:
            query: Keyword search string.
            listings: The jobs of the usual search.

        Returns:
            The usual jobs, then the entry-level jobs that are not in them.
            The usual jobs alone when the entry-level search fails.
        """
        try:
            entry, total, _ = self._search_pages(
                query,
                limit=ENTRY_LEVEL_MAX_RESULTS,
                page_size=DEFAULT_PAGE_SIZE,
                max_pages=ENTRY_LEVEL_MAX_PAGES,
                entry_level=True,
            )
        except ScrapingException as exc:
            self._entry_level_failed = True
            logger.warning(
                "MCF entry-level search failed for %r; no more in this run: %s",
                query,
                exc,
            )
            return listings
        known = {job.job_id for job in listings}
        added = [job for job in entry if job.job_id not in known]
        logger.info(
            "MyCareersFuture entry-level search added %d jobs for query=%r (total=%s)",
            len(added),
            query,
            total,
        )
        return [*listings, *added]

    def _with_details(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """
        Return a search row with the fields of its detail page.

        ``POST /v2/search`` rows have no description, experience or working
        hours. Rows that already have a description are kept as they are.

        Args:
            raw: One search row.

        Returns:
            The detail row, or ``raw`` when the detail call fails.
        """
        if raw.get("description"):
            return raw
        uuid = str(raw.get("uuid") or "")
        if not uuid:
            return raw
        if uuid not in self._detail_cache:
            detail = self._fetch_job_raw(uuid)
            if detail is None:
                return raw
            if len(self._detail_cache) >= DETAIL_CACHE_MAX:
                self._detail_cache.clear()
            self._detail_cache[uuid] = detail
        return self._detail_cache[uuid]

    def _fetch_job_raw(self, uuid: str) -> Optional[Dict[str, Any]]:
        """
        Fetch the JSON of one job with ``GET /v2/jobs/{uuid}``.

        Args:
            uuid: MCF job uuid.

        Returns:
            The job object, or None when it is not found or the call fails.
        """
        self._rate_limit_wait()
        try:
            response = self._session.get(
                f"{MCF_API_BASE}/jobs/{uuid}",
                timeout=self.timeout,
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
        except requests.exceptions.RequestException as exc:
            logger.warning("MCF job-details failed for %s: %s", uuid, exc)
            return None
        body = response.json()
        # Detail endpoint may return the job object directly or wrapped.
        raw = body.get("result") or body.get("data") or body
        if not isinstance(raw, dict) or not raw.get("uuid"):
            return None
        return raw

    def get_job_details(self, job_id: str) -> Optional[JobListing]:
        """
        Fetch one job by MCF uuid when available.

        Args:
            job_id: MCF job uuid (or ``mcf-<uuid>`` prefixed id).

        Returns:
            JobListing or None when not found / disabled.
        """
        if not mcf_enabled():
            return None
        raw = self._fetch_job_raw(job_id.removeprefix("mcf-"))
        return self._parse_job(raw) if raw is not None else None

    def _fetch_page(
        self, *, query: str, page: int, page_size: int, entry_level: bool = False
    ) -> Dict[str, Any]:
        """
        Fetch one page of MCF search results.

        Retries HTTP 504 and client time-outs at most twice with a short
        back-off. Other HTTP errors are not retried.

        Args:
            query: Keyword search string.
            page: Zero-based page index.
            page_size: Results per page.
            entry_level: Whether to ask only for entry-level jobs.

        Returns:
            Parsed JSON body.

        Raises:
            ScrapingException: On HTTP or network failure.
        """
        delays = (0.0, 3.0, 6.0)
        last_exc: ScrapingException | None = None
        for attempt, delay in enumerate(delays):
            if delay > 0:
                time.sleep(delay)
            try:
                return self._fetch_page_once(
                    query=query,
                    page=page,
                    page_size=page_size,
                    entry_level=entry_level,
                )
            except ScrapingException as exc:
                last_exc = exc
                if (
                    not self._mcf_page_error_retryable(str(exc))
                    or attempt >= len(delays) - 1
                ):
                    raise
        if last_exc is not None:
            raise last_exc
        raise ScrapingException("MyCareersFuture page fetch failed")

    @staticmethod
    def _mcf_page_error_retryable(message: str) -> bool:
        """
        Return whether an MCF page error may be retried.

        Args:
            message: Exception text from ``_fetch_page_once``.

        Returns:
            True for time-outs, HTTP 504, and HTTP 503 (a database time-out).
        """
        text = message.lower()
        if "http 504" in text or "http 503" in text:
            return True
        return "timed out" in text or "timeout" in text

    def _fetch_page_once(
        self, *, query: str, page: int, page_size: int, entry_level: bool = False
    ) -> Dict[str, Any]:
        """
        Perform one GET for a page of MCF search results.

        Args:
            query: Keyword search string.
            page: Zero-based page index.
            page_size: Results per page.
            entry_level: Whether to ask only for entry-level jobs.

        Returns:
            Parsed JSON body.

        Raises:
            ScrapingException: On HTTP or network failure.
        """
        body: Dict[str, Any] = {"search": query}
        if entry_level:
            body["positionLevels"] = [ENTRY_LEVEL_POSITION]
        # The site's own search. ``GET /v2/jobs?search=`` runs a slow database
        # query (6 to 9 s a page) that times out (HTTP 503) in the morning.
        try:
            response = self._session.post(
                f"{MCF_API_BASE}/search",
                params={"limit": page_size, "page": page},
                json=body,
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.exceptions.ConnectionError as exc:
            raise ScrapingException(f"MyCareersFuture API unreachable: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            raise ScrapingException(
                f"MyCareersFuture API request timed out: {exc}"
            ) from exc
        except requests.exceptions.HTTPError as exc:
            status = getattr(exc.response, "status_code", "?")
            text = exc.response.text[:200] if exc.response is not None else ""
            raise ScrapingException(
                f"MyCareersFuture API returned HTTP {status}: {text}"
            ) from exc
        return response.json()

    def _parse_job(self, raw: Dict[str, Any]) -> JobListing:
        """
        Map one MCF JSON job into a JobListing.

        Args:
            raw: One object from ``results``.

        Returns:
            Populated JobListing.
        """
        uuid = str(raw.get("uuid") or "")
        if not uuid:
            raise ValueError("MCF job missing uuid")

        metadata = raw.get("metadata") or {}
        company_obj = raw.get("postedCompany") or {}
        title = (raw.get("title") or "Unknown").strip() or "Unknown"
        company = (company_obj.get("name") or "Unknown").strip() or "Unknown"

        source_url = metadata.get("jobDetailsUrl")
        if not source_url:
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "job"
            source_url = f"{MCF_PUBLIC_JOB_BASE}/{slug}/{uuid}"

        address = raw.get("address") or {}
        location = self._format_location(address)
        description = raw.get("description") or ""
        other_req = (raw.get("otherRequirements") or "").strip()
        description_parts: List[str] = []
        if description:
            cleaned = self._clean_description(description)
            if cleaned:
                description_parts.append(cleaned)
        if other_req:
            cleaned_req = self._clean_description(other_req)
            if cleaned_req:
                description_parts.append("Requirements:\n\n" + cleaned_req)
        description = "\n\n".join(description_parts)
        if description:
            description = self._clean_description(description)
        if len(description) > 10000:
            description = description[:10000]

        requirements: List[JobRequirement] = []
        if other_req:
            cleaned = self._clean_description(other_req)
            if cleaned:
                requirements.append(
                    JobRequirement(category="Requirements", text=cleaned[:2000])
                )

        skills = [
            Skill(name=item["skill"], is_required=bool(item.get("isKeySkill")))
            for item in (raw.get("skills") or [])
            if isinstance(item, dict) and item.get("skill")
        ][:30]

        salary_range = self._parse_salary(raw.get("salary") or {})
        job_type = self._map_employment_types(raw.get("employmentTypes") or [])
        experience_level = self._map_position_levels(raw.get("positionLevels") or [])
        years = raw.get("minimumYearsExperience")
        if experience_level is None and isinstance(years, (int, float)):
            experience_level = self._years_to_level(float(years))
        # Keep the minimum years also when a position level is given: MCF maps
        # "Professional" to Mid Level for jobs that ask for 4 or more years.
        if (
            isinstance(years, (int, float))
            and not isinstance(years, bool)
            and years > 0
        ):
            requirements.append(
                JobRequirement(
                    category="Experience",
                    text=f"At least {float(years):g} years of experience",
                    years_of_experience=float(years),
                )
            )
        if job_type is None:
            job_type = JobType.FULL_TIME
        if experience_level is None:
            experience_level = ExperienceLevel.NOT_SPECIFIED

        posted_date = self._parse_date(
            metadata.get("newPostingDate") or metadata.get("originalPostingDate")
        )
        application_deadline = self._parse_date(metadata.get("expiryDate"))

        work_mode = WorkMode.ON_SITE
        fwa = raw.get("flexibleWorkArrangements") or []
        fwa_text = " ".join(
            str(item.get("flexibleWorkArrangement") or item) for item in fwa if item
        ).lower()
        is_remote = "remote" in fwa_text or "work from home" in fwa_text
        if is_remote:
            work_mode = WorkMode.REMOTE
        elif "hybrid" in fwa_text:
            work_mode = WorkMode.HYBRID

        job_post_id = metadata.get("jobPostId")
        return JobListing(
            title=title,
            company=company,
            job_id=f"mcf-{uuid}",
            source=self.source_name,
            source_url=source_url,
            location=location or "Singapore",
            work_mode=work_mode,
            is_remote=is_remote,
            job_type=job_type,
            experience_level=experience_level,
            salary_range=salary_range,
            description=description or None,
            requirements=requirements,
            skills=skills,
            posted_date=posted_date,
            application_deadline=application_deadline,
            scraped_at=datetime.now(),
            last_seen_at=datetime.now(),
            metadata={
                "mcf_uuid": uuid,
                "mcf_job_post_id": job_post_id,
                "mcf_status": (raw.get("status") or {}).get("jobStatus"),
                "mcf_categories": [
                    c.get("category")
                    for c in (raw.get("categories") or [])
                    if isinstance(c, dict) and c.get("category")
                ],
                "mcf_uen": company_obj.get("uen"),
                "mcf_agency": self._is_agency(company_obj, metadata),
                "sg_board_overseas": bool(address.get("isOverseas")),
                **self._posting_age_metadata(metadata),
            },
        )

    @staticmethod
    def _is_agency(company: Dict[str, Any], metadata: Dict[str, Any]) -> bool:
        """
        Tell whether a recruitment agency posted the job for another employer.

        Group 78 of the Singapore industry codes (SSIC) is employment
        activities, such as employment agencies and labour supply.

        Args:
            company: The ``postedCompany`` object of one MCF result row.
            metadata: The ``metadata`` object of the same row.

        Returns:
            True for an agency, or a job that is posted on behalf of a company.
        """
        code = str(company.get("ssicCode2020") or company.get("ssicCode") or "")
        return code.startswith("78") or metadata.get("isPostedOnBehalf") is True

    @classmethod
    def _posting_age_metadata(cls, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Keep the values that show how long a posting has been open.

        ``posted_date`` uses the new posting date, which a repost resets. These
        values keep the first posting date and the repost count, so that the
        job card can show the real age. Contact fields (for example
        ``emailRecipient``) are not kept.

        Args:
            metadata: The ``metadata`` object of one MCF result row.

        Returns:
            ``mcf_original_posting_date`` (ISO date or None),
            ``mcf_repost_count`` and ``mcf_applications`` (int or None).
        """
        original = cls._parse_date(metadata.get("originalPostingDate"))
        return {
            "mcf_original_posting_date": (
                original.date().isoformat() if original else None
            ),
            "mcf_repost_count": cls._parse_count(metadata.get("repostCount")),
            "mcf_applications": cls._parse_count(
                metadata.get("totalNumberJobApplication")
            ),
        }

    @staticmethod
    def _parse_count(value: Any) -> Optional[int]:
        """
        Parse a non-negative whole-number count from the MCF API.

        Args:
            value: Raw value.

        Returns:
            The count, or None when the value is missing, not a whole number,
            or negative.
        """
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        return value

    @staticmethod
    def _with_singapore(text: str) -> str:
        """
        Append Singapore for display. Geography matching uses source
        policy (Singapore-scoped boards), not this suffix.

        MCF districts are local names (``Islandwide``, ``D01 Marina...``).

        Args:
            text: District or street location.

        Returns:
            Location string that includes Singapore when missing.
        """
        cleaned = text.strip()
        if "singapore" in cleaned.lower():
            return cleaned
        return f"{cleaned}, Singapore"

    @staticmethod
    def _format_location(address: Dict[str, Any]) -> Optional[str]:
        """
        Build a short Singapore location string from MCF address.

        Args:
            address: MCF address object.

        Returns:
            Location string or None.
        """
        if address.get("isOverseas"):
            country = address.get("overseasCountry")
            return str(country) if country else "Overseas"
        districts = address.get("districts") or []
        if districts and isinstance(districts[0], dict):
            loc = districts[0].get("location")
            if loc:
                return MyCareersFutureScraper._with_singapore(str(loc))
        parts = [
            p
            for p in [
                address.get("building"),
                address.get("street"),
                address.get("postalCode"),
            ]
            if p
        ]
        if parts:
            return MyCareersFutureScraper._with_singapore(
                ", ".join(str(p) for p in parts)
            )
        return None

    @staticmethod
    def _parse_salary(salary: Dict[str, Any]) -> Optional[SalaryRange]:
        """
        Map MCF salary object to SalaryRange (SGD).

        Args:
            salary: MCF salary dict.

        Returns:
            SalaryRange or None when empty.
        """
        minimum = salary.get("minimum")
        maximum = salary.get("maximum")
        if minimum is None and maximum is None:
            return None
        salary_type = ((salary.get("type") or {}).get("salaryType") or "").lower()
        period = "monthly"
        if "annual" in salary_type or "year" in salary_type:
            period = "annual"
        elif "hour" in salary_type:
            period = "hourly"
        return SalaryRange(
            min_amount=float(minimum) if minimum is not None else None,
            max_amount=float(maximum) if maximum is not None else None,
            currency="SGD",
            period=period,
        )

    @staticmethod
    def _map_employment_types(types: List[Any]) -> Optional[JobType]:
        """
        Map MCF employment type list to JobType.

        Args:
            types: MCF employmentTypes array.

        Returns:
            Best-effort JobType or None.
        """
        labels = " ".join(
            str(item.get("employmentType") or "")
            for item in types
            if isinstance(item, dict)
        ).lower()
        if "intern" in labels:
            return JobType.INTERNSHIP
        if "part" in labels:
            return JobType.PART_TIME
        if "contract" in labels or "temporary" in labels:
            return JobType.CONTRACT
        if "full" in labels or "permanent" in labels:
            return JobType.FULL_TIME
        return None

    @staticmethod
    def _map_position_levels(levels: List[Any]) -> Optional[ExperienceLevel]:
        """
        Map MCF position levels to ExperienceLevel.

        The entry-level labels ("Fresh/entry level", "Junior Executive",
        "Non-executive") are checked before "executive", because they contain
        that word.

        Args:
            levels: MCF positionLevels array.

        Returns:
            ExperienceLevel or None.
        """
        labels = " ".join(
            str(item.get("position") or "") for item in levels if isinstance(item, dict)
        ).lower()
        if "intern" in labels:
            return ExperienceLevel.INTERNSHIP
        if "senior management" in labels or "director" in labels:
            return ExperienceLevel.EXECUTIVE
        if "senior manager" in labels or "manager" in labels:
            return ExperienceLevel.LEAD
        if "senior" in labels:
            return ExperienceLevel.SENIOR
        if any(
            term in labels for term in ("fresh", "entry", "non-executive", "junior")
        ):
            return ExperienceLevel.ENTRY
        if "professional" in labels or "executive" in labels:
            return ExperienceLevel.MID
        return None

    @staticmethod
    def _years_to_level(years: float) -> ExperienceLevel:
        """
        Infer experience level from minimum years.

        Args:
            years: Minimum years of experience.

        Returns:
            ExperienceLevel band.
        """
        if years < 1:
            return ExperienceLevel.ENTRY
        if years < 3:
            return ExperienceLevel.MID
        if years < 7:
            return ExperienceLevel.SENIOR
        return ExperienceLevel.LEAD

    @staticmethod
    def _parse_date(value: Any) -> Optional[datetime]:
        """
        Parse MCF date strings (``YYYY-MM-DD`` or ISO datetime).

        Args:
            value: Raw date string or None.

        Returns:
            datetime or None.
        """
        if not value or not isinstance(value, str):
            return None
        text = value.strip()
        try:
            if len(text) == 10 and text[4] == "-":
                return datetime.fromisoformat(text)
            return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(
                tzinfo=None
            )
        except ValueError:
            return None
