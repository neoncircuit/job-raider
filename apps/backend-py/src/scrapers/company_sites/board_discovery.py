"""
Discover ATS boards via DuckDuckGo (step 2).

Uses ``search_duckduckgo_html`` from company mission search by default; tests
inject a fake search function.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from ...generation.company_mission_search import search_duckduckgo_html
from .board_models import BoardSource, CompanySiteBoard
from .board_url import parse_ats_board_url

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


def discovery_query(keyword: str, host: str, location: str) -> str:
    """
    Build a DuckDuckGo query limited to one ATS host.

    Args:
        keyword: Pipeline keyword.
        host: ATS host name (for example ``boards.greenhouse.io``).
        location: Location phrase (for example ``Singapore``).

    Returns:
        Query string for ``search_duckduckgo_html``.
    """
    kw = keyword.strip()
    loc = location.strip()
    return f"{kw} {loc} site:{host}".strip()


def discover_boards(
    keywords: Sequence[str],
    *,
    location: str = "Singapore",
    search: SearchFn | None = None,
    cap: DiscoveryCap | None = None,
    hosts: Sequence[str] | None = None,
    now: datetime | None = None,
) -> list[CompanySiteBoard]:
    """
    Run limited DuckDuckGo searches and extract ATS board slugs.

    Searches round-robin across keywords (each keyword once per host round)
    until the per-run cap is reached or every keyword and host pair has been
    searched once.

    Args:
        keywords: Pipeline keywords.
        location: Location phrase appended to each query.
        search: Injected search; defaults to ``search_duckduckgo_html``.
        cap: Per-run limits.
        hosts: ATS hosts for ``site:`` filters.
        now: Timestamp for new rows.

    Returns:
        New board rows (not yet persisted).
    """
    searcher = search if search is not None else search_duckduckgo_html
    limits = cap if cap is not None else DiscoveryCap()
    host_list = list(hosts) if hosts is not None else list(DEFAULT_DISCOVERY_HOSTS)
    kw_list = [k.strip() for k in keywords if k.strip()]
    if not kw_list or not host_list:
        return []

    ts = now or datetime.now(tz=UTC)
    boards: list[CompanySiteBoard] = []
    seen: set[str] = set()
    searches = 0
    host_index = 0
    kw_index = 0
    # Each keyword and host pair is searched at most once per run.
    max_searches = min(limits.max_searches, len(kw_list) * len(host_list))

    while searches < max_searches:
        keyword = kw_list[kw_index]
        host = host_list[host_index]
        query = discovery_query(keyword, host, location)
        try:
            hits = searcher(query)[: limits.max_results_per_search]
        except Exception:  # noqa: BLE001 — recorded as empty result set
            hits = []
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
                )
            )
        kw_index += 1
        if kw_index >= len(kw_list):
            kw_index = 0
            host_index = (host_index + 1) % len(host_list)

    return boards
