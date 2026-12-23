"""
Company-site source: read stored ATS boards and filter the jobs (step 3).

The source is off unless the Settings switch is on. The env var
``COMPANY_SITES_ENABLED`` overrides that switch for tests and CI.
One pipeline run reads each board once. Keyword threads filter that read.
"""

from __future__ import annotations

import math
import os
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

import requests

from ...models.job_listing import JobListing, JobListingCollection, JobSource
from ..base import BaseScraper, SearchParams
from ._common import NOT_FOUND_ERROR
from .board_discovery import DiscoveryCap, discover_boards
from .board_models import BoardSource, CompanySiteBoard
from .board_store import DEFAULT_STORE_PATH, BoardStore
from .company_name import resolve_board_display_name
from .filter_jobs import filter_company_site_jobs
from .readers import read_board
from .types import AtsProvider, FetchFn

MAX_BOARDS_PER_RUN = 20
MAX_REQUESTS_PER_RUN = 40
REQUEST_DELAY_SECONDS = 1.0
NAME_DISCOVERY_CAP_FRACTION = 0.6

SleepFn = Callable[[float], None]
SearchFn = Callable[[str], list[dict[str, str]]]


def name_discovery_search_budget(total: int, *, has_run_keywords: bool) -> int:
    """
    Return how many discovery searches target names may use this run.

    When the run has pipeline keywords, names may use at most 60 percent of
    the cap (for example 6 of 10). With no keywords, names may use the cap.

    Args:
        total: Per-run discovery search cap.
        has_run_keywords: True when keyword discovery will run afterward.

    Returns:
        Maximum searches for ``resolve_waiting_names``.
    """
    if not has_run_keywords:
        return total
    return math.ceil(NAME_DISCOVERY_CAP_FRACTION * total)


def company_sites_enabled() -> bool:
    """
    Return whether the company-site source is enabled.

    ``COMPANY_SITES_ENABLED``, when set, overrides the Settings switch.
    With no env value, the switch in Settings decides. The default is off.

    Returns:
        True when this process should register the company-site scraper.
    """
    raw = os.environ.get("COMPANY_SITES_ENABLED")
    if raw is not None and raw.strip() != "":
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    from ...api.settings import get_storage

    return get_storage().load_settings().sources.company_sites_enabled


def _http_fetch(url: str) -> tuple[int, str]:
    """
    GET one public board URL.

    Args:
        url: Request URL.

    Returns:
        HTTP status and body text.
    """
    response = requests.get(url, timeout=20)
    return response.status_code, response.text


@dataclass
class _BoardBatch:
    """
    Unfiltered rows from one board read.

    Attributes:
        provider: ATS provider id.
        slug: Board slug.
        listings: Listings before the keyword filter.
        skipped_rows: Rows the reader skipped.
        error: Read error, or None.
    """

    provider: str
    slug: str
    listings: list[JobListing]
    skipped_rows: int
    error: str | None


@dataclass
class _ReadPayload:
    """
    One shared board read for a pipeline run.

    Attributes:
        boards: Boards read in this run.
        requests: HTTP calls counted for the run.
    """

    boards: list[_BoardBatch]
    requests: int


class _SharedRead:
    """Board read shared by the keyword threads of one run."""

    def __init__(self) -> None:
        """Create an empty shared read."""
        self.ready = threading.Event()
        self.payload: _ReadPayload | None = None
        self.error: BaseException | None = None


class CompanySitesScraper(BaseScraper):
    """
    Read company ATS boards from the board store.

    ``begin_run`` and ``end_run`` bracket one pipeline run. Keyword threads
    inside that run share one board read. A direct ``search`` call is its
    own run. Tests inject the store, fetch, and search function.
    """

    def __init__(
        self,
        *,
        store: BoardStore | None = None,
        fetch: FetchFn | None = None,
        search_fn: SearchFn | None = None,
        sleep: SleepFn | None = None,
        max_boards: int = MAX_BOARDS_PER_RUN,
        max_requests: int = MAX_REQUESTS_PER_RUN,
        delay_s: float = REQUEST_DELAY_SECONDS,
        **kwargs: Any,
    ) -> None:
        """
        Create the scraper.

        Args:
            store: Board list. The default file is under ``data/``.
            fetch: HTTP ``(url) -> (status, body)``. Default uses requests.
            search_fn: Discovery search. Default is DuckDuckGo HTML search.
            sleep: Delay between board requests.
            max_boards: Boards read in one run.
            max_requests: Board HTTP calls in one run.
            delay_s: Seconds between board HTTP calls.
            **kwargs: Forwarded to ``BaseScraper``.
        """
        kwargs.setdefault("rate_limit", delay_s)
        super().__init__(**kwargs)
        self._store = store if store is not None else BoardStore(DEFAULT_STORE_PATH)
        self._fetch = fetch if fetch is not None else _http_fetch
        self._search_fn = search_fn
        self._sleep = sleep if sleep is not None else time.sleep
        self._max_boards = max_boards
        self._max_requests = max_requests
        self._delay_s = delay_s
        self._lock = threading.Lock()
        self._run_depth = 0
        self._shared: _SharedRead | None = None
        self._discovered = False
        self._requests = 0
        self._run_keywords: list[str] | None = None
        self._discovery_payload: dict[str, Any] | None = None
        self._board_name_cache: dict[str, str] = {}

    @property
    def source_name(self) -> JobSource:
        """Return the company-site source id."""
        return JobSource.COMPANY_SITE

    @property
    def base_url(self) -> str:
        """Return an empty base URL. Boards have their own hosts."""
        return ""

    def build_search_url(self, params: SearchParams) -> str:
        """
        Return an empty URL. This source does not use one search page.

        Args:
            params: Search parameters.

        Returns:
            An empty string.
        """
        del params
        return ""

    def parse_job_listings(self, html: str) -> list[JobListing]:
        """
        Return no listings. Parsing is done by the ATS readers.

        Args:
            html: Unused.

        Returns:
            An empty list.
        """
        del html
        return []

    def get_job_details(self, job_id: str) -> JobListing | None:
        """
        Return no extra detail. The board read is the listing.

        Args:
            job_id: Unused.

        Returns:
            None.
        """
        del job_id
        return None

    def begin_run(self, keywords: list[str] | None = None) -> None:
        """
        Open one pipeline run.

        Keyword threads inside the run share one board read. The board cap,
        the request cap, and discovery apply to the run.

        Args:
            keywords: Every keyword of the run. Discovery searches with all of
                them; without them, it uses the keyword of the reading thread.

        Returns:
            None.
        """
        with self._lock:
            self._run_depth += 1
            if self._run_depth == 1:
                self._shared = None
                self._requests = 0
                self._discovered = False
                self._discovery_payload = None
                self._run_keywords = list(keywords) if keywords else None

    def end_run(self) -> None:
        """
        Close one pipeline run and drop the shared board read.

        Returns:
            None.
        """
        with self._lock:
            if self._run_depth > 0:
                self._run_depth -= 1
            if self._run_depth == 0:
                self._shared = None
                self._discovered = False
                self._discovery_payload = None
                self._run_keywords = None

    def search(self, params: SearchParams) -> JobListingCollection:
        """
        Read the oldest boards once per run and filter jobs for this keyword.

        Args:
            params: Keywords, location, and remote flag.

        Returns:
            Kept listings and per-board metadata.
        """
        shared, leader = self._claim_read()
        if shared is None:
            return self._filter_payload(self._read_boards(params), params)
        if leader:
            try:
                shared.payload = self._read_boards(params)
            except Exception as exc:
                shared.error = exc
                raise
            finally:
                shared.ready.set()
        else:
            shared.ready.wait()
            if shared.error is not None:
                raise shared.error
        if shared.payload is None:
            raise RuntimeError("company-site board read did not finish")
        return self._filter_payload(shared.payload, params)

    def _claim_read(self) -> tuple[_SharedRead | None, bool]:
        """
        Claim the shared board read, or start a standalone read.

        Returns:
            The shared read and whether this thread performs it. A standalone
            search returns ``(None, True)``.
        """
        with self._lock:
            if self._run_depth == 0:
                self._discovered = False
                self._requests = 0
                return None, True
            if self._shared is None:
                self._shared = _SharedRead()
                return self._shared, True
            return self._shared, False

    def _read_boards(self, params: SearchParams) -> _ReadPayload:
        """
        Discover once, then read boards up to the run caps.

        Args:
            params: Search parameters. Discovery uses these keywords.

        Returns:
            Unfiltered board rows and the request count.
        """
        self._requests = 0
        self._board_name_cache = {}
        self._maybe_discover(params)
        batches: list[_BoardBatch] = []
        for board in self._boards_to_read():
            if self._requests >= self._max_requests:
                break
            display_name, updated_row = resolve_board_display_name(
                board,
                fetch=self._limited_fetch,
                run_cache=self._board_name_cache,
            )
            if updated_row is not None:
                self._store.upsert(updated_row)
            result = read_board(
                board.provider,
                board.slug,
                company=display_name,
                fetch=self._limited_fetch,
                **({"eu": board.eu} if board.provider == AtsProvider.LEVER else {}),
            )
            batches.append(
                _BoardBatch(
                    provider=board.provider.value,
                    slug=board.slug,
                    listings=result.listings,
                    skipped_rows=result.skipped_rows,
                    error=result.error,
                )
            )
            if result.error is None:
                self._store.mark_last_read(board.provider, board.slug)
            else:
                self._store.mark_failed(
                    board.provider,
                    board.slug,
                    not_found=result.error == NOT_FOUND_ERROR,
                )
        return _ReadPayload(boards=batches, requests=self._requests)

    def _filter_payload(
        self, payload: _ReadPayload, params: SearchParams
    ) -> JobListingCollection:
        """
        Apply the keyword and location filter to one shared read.

        Args:
            payload: Unfiltered board rows.
            params: Keyword and location for this thread.

        Returns:
            Kept listings and per-board metadata.
        """
        kept: list[JobListing] = []
        rows: list[dict[str, Any]] = []
        for batch in payload.boards:
            matched = filter_company_site_jobs(batch.listings, params)
            kept.extend(matched)
            rows.append(
                {
                    "provider": batch.provider,
                    "slug": batch.slug,
                    "count": len(matched),
                    "skipped_rows": batch.skipped_rows,
                    "error": batch.error,
                }
            )
        metadata: dict[str, Any] = {
            "boards": rows,
            "requests": payload.requests,
            "totals": {"kept": len(kept), "boards_read": len(rows)},
        }
        if self._discovery_payload is not None:
            metadata["discovery"] = self._discovery_payload
        return JobListingCollection(
            listings=kept,
            source=JobSource.COMPANY_SITE,
            metadata=metadata,
        )

    def _maybe_discover(self, params: SearchParams) -> None:
        """
        Run discovery once per run.

        Args:
            params: Search parameters of the reading thread. The run keywords
                from ``begin_run`` are used when they are known.
        """
        if self._discovered:
            return
        self._discovered = True
        search = self._search_fn
        if search is None:
            from ...generation.web_search import web_search

            search = web_search
        from ...api.settings import get_storage
        from .target_settings import resolve_waiting_names

        cap = DiscoveryCap()
        location = params.location or "Singapore"
        run_keywords = self._run_keywords or list(params.keywords)
        name_budget = name_discovery_search_budget(
            cap.max_searches,
            has_run_keywords=bool(run_keywords),
        )
        name_outcome = resolve_waiting_names(
            search=search,
            location=location,
            store=self._store,
            settings_store=get_storage(),
            max_searches=name_budget,
        )
        discovery_records = list(name_outcome.searches)
        discovery_error = name_outcome.error
        remaining = cap.max_searches - name_outcome.searches_used
        if discovery_error is None and remaining > 0:
            keyword_outcome = discover_boards(
                self._run_keywords or list(params.keywords),
                location=location,
                search=search,
                cap=DiscoveryCap(
                    max_searches=remaining,
                    max_results_per_search=cap.max_results_per_search,
                ),
            )
            discovery_records.extend(keyword_outcome.searches)
            if keyword_outcome.error:
                discovery_error = keyword_outcome.error
            # Keep boards found before a block as well.
            if keyword_outcome.boards:
                self._store.upsert_many(keyword_outcome.boards)
        self._discovery_payload = {
            "searches": [row.to_dict() for row in discovery_records],
            "error": discovery_error,
        }

    def _boards_to_read(self) -> list[CompanySiteBoard]:
        """
        Return the boards to read this run, up to the board cap.

        Target boards (from the user's target companies) come first, so new
        discovered boards cannot push them past the cap. Within each group,
        boards that were never tried come first, then the oldest try. A
        failed read counts as a try, so a broken board does not keep its
        place. Boards that are gone (``is_gone``) are left out.

        Returns:
            Boards in read order.
        """
        boards = [b for b in self._store.list_boards() if not b.is_gone]

        def sort_key(board: CompanySiteBoard) -> tuple[bool, int, str]:
            not_target = board.source != BoardSource.TARGET
            if board.last_tried_at is None:
                return (not_target, 0, board.added_at.isoformat())
            return (not_target, 1, board.last_tried_at.isoformat())

        boards.sort(key=sort_key)
        return boards[: self._max_boards]

    def _limited_fetch(self, url: str) -> tuple[int, str]:
        """
        Fetch one URL, count it, and wait between calls.

        Args:
            url: Request URL.

        Returns:
            Status and body. A cap hit returns HTTP 429 without a request.
        """
        if self._requests >= self._max_requests:
            return 429, ""
        if self._requests > 0 and self._delay_s > 0:
            self._sleep(self._delay_s)
        self._requests += 1
        return self._fetch(url)
