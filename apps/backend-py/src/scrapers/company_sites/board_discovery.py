"""
Discover ATS boards via web search (step 2).

Uses ``web_search`` (Tavily or DuckDuckGo) by default; tests inject a fake
search function.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ...generation.web_search import last_search_provider, web_search
from .board_models import BoardSource, CompanySiteBoard
from .board_url import parse_ats_board_url
from .types import CompanyNameOrigin

SearchFn = Callable[[str], list[dict[str, str]]]

DEFAULT_DISCOVERY_HOSTS: tuple[str, ...] = (
    "boards.greenhouse.io",
    "jobs.lever.co",
    "jobs.ashbyhq.com",
    "careers.smartrecruiters.com",
    "apply.workable.com",
)

DEFAULT_MAX_SEARCHES_PER_RUN = 10
DEFAULT_MAX_RESULTS_PER_SEARCH = 8

_HOST_FROM_QUERY = re.compile(r"site:([\w.-]+)")


@dataclass
class DiscoveryCap:
    """
    Per-run limits for discovery searches.

    Attributes:
        max_searches: Maximum DuckDuckGo queries per pipeline run.
        max_results_per_search: Maximum result rows per query.
    """

    max_searches: int = DEFAULT_MAX_SEARCHES_PER_RUN
    max_results_per_search: int = DEFAULT_MAX_RESULTS_PER_SEARCH


@dataclass
class DiscoverySearchRecord:
    """
    One discovery query and its outcome.

    Attributes:
        query: Full search query string.
        host: ATS host filter from the query.
        hit_count: Organic rows returned by the search.
        boards_found: New board rows parsed from this query.
        error: Error text when the search failed.
        provider: ``tavily`` or ``duckduckgo`` when the default searcher ran.
    """

    query: str
    host: str
    hit_count: int
    boards_found: int
    error: str | None = None
    provider: str = "duckduckgo"

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize for scrape metadata and the run record.

        Returns:
            Plain dict with query, host, counts, and optional error.
        """
        payload: dict[str, Any] = {
            "query": self.query,
            "host": self.host,
            "hit_count": self.hit_count,
            "boards_found": self.boards_found,
            "provider": self.provider,
        }
        if self.error is not None:
            payload["error"] = self.error
        return payload


@dataclass
class DiscoveryResult:
    """
    Outcome of a bounded discovery pass.

    Attributes:
        boards: Parsed board rows (not yet persisted).
        searches: One record per query attempted.
        error: When set, the pass stopped on this error.
    """

    boards: list[CompanySiteBoard]
    searches: list[DiscoverySearchRecord] = field(default_factory=list)
    error: str | None = None


def discovery_query(keyword: str, host: str, location: str) -> str:
    """
    Build a DuckDuckGo query limited to one ATS host.

    Args:
        keyword: Pipeline keyword.
        host: ATS host name (for example ``boards.greenhouse.io``).
        location: Location phrase (for example ``Singapore``).

    Returns:
        Query string for ``web_search``.
    """
    kw = keyword.strip()
    loc = location.strip()
    return f"{kw} {loc} site:{host}".strip()


def _host_from_query(query: str) -> str:
    """
    Extract the ``site:`` host from a discovery query.

    Args:
        query: Discovery query.

    Returns:
        Host name, or an empty string when missing.
    """
    match = _HOST_FROM_QUERY.search(query)
    return match.group(1) if match else ""


def discover_boards(
    keywords: Sequence[str],
    *,
    location: str = "Singapore",
    search: SearchFn | None = None,
    cap: DiscoveryCap | None = None,
    hosts: Sequence[str] | None = None,
    now: datetime | None = None,
) -> DiscoveryResult:
    """
    Run limited web searches and extract ATS board slugs.

    Searches round-robin across keywords (each keyword once per host round)
    until the per-run cap is reached or every keyword and host pair has been
    searched once. A search error stops the loop and is returned on the result.

    Args:
        keywords: Pipeline keywords.
        location: Location phrase appended to each query.
        search: Injected search; defaults to ``web_search``.
        cap: Per-run limits.
        hosts: ATS hosts for ``site:`` filters.
        now: Timestamp for new rows.

    Returns:
        Boards found so far, per-query records, and an error when stopped early.
    """
    searcher = search if search is not None else web_search
    # The scraper passes web_search itself, so compare the function.
    use_default_searcher = searcher is web_search
    limits = cap if cap is not None else DiscoveryCap()
    host_list = list(hosts) if hosts is not None else list(DEFAULT_DISCOVERY_HOSTS)
    kw_list = [k.strip() for k in keywords if k.strip()]
    if not kw_list or not host_list:
        return DiscoveryResult(boards=[])

    ts = now or datetime.now(tz=UTC)
    boards: list[CompanySiteBoard] = []
    seen: set[str] = set()
    search_records: list[DiscoverySearchRecord] = []
    searches = 0
    host_index = 0
    kw_index = 0
    max_searches = min(limits.max_searches, len(kw_list) * len(host_list))

    while searches < max_searches:
        keyword = kw_list[kw_index]
        host = host_list[host_index]
        query = discovery_query(keyword, host, location)
        boards_before = len(boards)
        try:
            hits = searcher(query)[: limits.max_results_per_search]
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
            provider = last_search_provider() if use_default_searcher else "duckduckgo"
            search_records.append(
                DiscoverySearchRecord(
                    query=query,
                    host=_host_from_query(query) or host,
                    hit_count=0,
                    boards_found=0,
                    error=err,
                    provider=provider,
                )
            )
            return DiscoveryResult(
                boards=boards,
                searches=search_records,
                error=err,
            )
        searches += 1
        for hit in hits:
            url = hit.get("url", "")
            if not isinstance(url, str):
                continue
            parsed = parse_ats_board_url(url)
            if parsed is None:
                continue
            if parsed.key in seen:
                continue
            seen.add(parsed.key)
            boards.append(
                CompanySiteBoard(
                    provider=parsed.provider,
                    slug=parsed.slug,
                    company=parsed.slug,
                    source=BoardSource.DISCOVERED,
                    added_at=ts,
                    source_url=url,
                    discovered_keyword=keyword,
                    eu=parsed.eu,
                    company_name_origin=CompanyNameOrigin.SLUG,
                )
            )
        provider = last_search_provider() if use_default_searcher else "duckduckgo"
        search_records.append(
            DiscoverySearchRecord(
                query=query,
                host=_host_from_query(query) or host,
                hit_count=len(hits),
                boards_found=len(boards) - boards_before,
                provider=provider,
            )
        )
        kw_index += 1
        if kw_index >= len(kw_list):
            kw_index = 0
            host_index = (host_index + 1) % len(host_list)

    return DiscoveryResult(boards=boards, searches=search_records)
