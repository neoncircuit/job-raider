"""
Company display names for ATS board rows and digest day wording.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.scrapers.company_sites.board_models import BoardSource, CompanySiteBoard
from src.scrapers.company_sites.company_name import (
    board_has_learned_name,
    fetch_greenhouse_board_name,
    resolve_board_display_name,
    tidy_board_slug,
)
from src.scrapers.company_sites.company_sites_scraper import CompanySitesScraper
from src.scrapers.company_sites.types import AtsProvider, CompanyNameOrigin

_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _board(
    *,
    provider: AtsProvider = AtsProvider.GREENHOUSE,
    slug: str = "wehrtyou",
    company: str = "wehrtyou",
    source: BoardSource = BoardSource.DISCOVERED,
    origin: CompanyNameOrigin | None = CompanyNameOrigin.SLUG,
) -> CompanySiteBoard:
    """
    Build a minimal board row for name tests.

    Args:
        provider: ATS type.
        slug: Board slug.
        company: Stored company field.
        source: Board source enum.
        origin: Name origin metadata.

    Returns:
        A ``CompanySiteBoard`` instance.
    """
    return CompanySiteBoard(
        provider=provider,
        slug=slug,
        company=company,
        source=source,
        added_at=_NOW,
        company_name_origin=origin,
    )


def test_merge_takes_the_name_with_the_better_origin() -> None:
    """The name and its origin come from the same row when rows merge."""
    from src.scrapers.company_sites.board_models import merge_board

    existing = _board(
        company="wehrtyou",
        source=BoardSource.LEARNED,
        origin=CompanyNameOrigin.SLUG,
    )
    incoming = _board(
        company="Hudson River Trading",
        source=BoardSource.DISCOVERED,
        origin=CompanyNameOrigin.PROVIDER,
    )
    merged = merge_board(existing, incoming)
    assert merged.company == "Hudson River Trading"
    assert merged.company_name_origin == CompanyNameOrigin.PROVIDER
    assert merged.source == BoardSource.LEARNED

    user_row = _board(
        company="HRT", source=BoardSource.TARGET, origin=CompanyNameOrigin.USER
    )
    merged = merge_board(user_row, incoming)
    assert merged.company == "HRT"
    assert merged.company_name_origin == CompanyNameOrigin.USER


def test_tidy_slug_rules() -> None:
    """Handoff tidy cases map slugs to readable labels."""
    assert tidy_board_slug("kpler") == "Kpler"
    assert tidy_board_slug("my-co_labs") == "My Co Labs"
    assert tidy_board_slug("OpenAI") == "OpenAI"


def test_known_board_shows_the_full_employer_name() -> None:
    """A slug that is only initials shows the name that other sources use."""
    fetch = MagicMock()
    board = _board(provider=AtsProvider.LEVER, slug="csit", company="csit")
    name, updated = resolve_board_display_name(board, fetch=fetch, run_cache={})
    assert name == "Centre for Strategic Infocomm Technologies"
    assert updated is None
    fetch.assert_not_called()


def test_user_name_wins_over_the_known_board_name() -> None:
    """The name that the user typed stays, also for a known board."""
    board = _board(
        provider=AtsProvider.LEVER,
        slug="csit",
        company="My CSIT",
        source=BoardSource.TARGET,
        origin=CompanyNameOrigin.USER,
    )
    name, _ = resolve_board_display_name(board, fetch=MagicMock(), run_cache={})
    assert name == "My CSIT"


def test_known_name_is_only_for_that_service() -> None:
    """The same slug on another service can be another employer."""
    fetch = MagicMock(return_value=(404, ""))
    board = _board(provider=AtsProvider.GREENHOUSE, slug="csit", company="csit")
    name, _ = resolve_board_display_name(board, fetch=fetch, run_cache={})
    assert name == "Csit"


def test_resolve_user_name_without_provider_fetch() -> None:
    """Case 1: a user target name never calls the provider."""
    board = _board(
        slug="wehrtyou",
        company="HRT",
        source=BoardSource.TARGET,
        origin=CompanyNameOrigin.USER,
    )
    fetch = MagicMock()
    cache: dict[str, str] = {}
    name, updated = resolve_board_display_name(board, fetch=fetch, run_cache=cache)
    assert name == "HRT"
    assert updated is None
    fetch.assert_not_called()


def test_resolve_stored_provider_name() -> None:
    """Case 2: a stored provider name needs no HTTP call."""
    board = _board(
        company="Hudson River Trading",
        origin=CompanyNameOrigin.PROVIDER,
    )
    fetch = MagicMock()
    name, updated = resolve_board_display_name(board, fetch=fetch, run_cache={})
    assert name == "Hudson River Trading"
    assert updated is None
    fetch.assert_not_called()


def test_resolve_greenhouse_provider_and_store() -> None:
    """Case 3: Greenhouse returns a name and the row is updated."""
    board = _board(company="wehrtyou", origin=CompanyNameOrigin.SLUG)

    def fetch(url: str) -> tuple[int, str]:
        body = json.dumps({"name": "Hudson River Trading", "jobs": []})
        return 200, body

    cache: dict[str, str] = {}
    name, updated = resolve_board_display_name(board, fetch=fetch, run_cache=cache)
    assert name == "Hudson River Trading"
    assert updated is not None
    assert updated.company == "Hudson River Trading"
    assert updated.company_name_origin == CompanyNameOrigin.PROVIDER


def test_resolve_lever_uses_tidied_slug() -> None:
    """Case 4: Lever has no provider name source."""
    board = _board(
        provider=AtsProvider.LEVER,
        slug="kpler",
        company="kpler",
        origin=CompanyNameOrigin.SLUG,
    )
    calls: list[str] = []

    def fetch(url: str) -> tuple[int, str]:
        calls.append(url)
        return 200, "[]"

    name, updated = resolve_board_display_name(board, fetch=fetch, run_cache={})
    assert name == "Kpler"
    assert updated is None
    assert calls == []


def test_resolve_provider_failure_keeps_reading_slug() -> None:
    """Case 5: a failed name request yields the tidied slug."""
    board = _board(company="wehrtyou", origin=CompanyNameOrigin.SLUG)

    def fetch(url: str) -> tuple[int, str]:
        return 500, "error"

    name, updated = resolve_board_display_name(board, fetch=fetch, run_cache={})
    assert name == "Wehrtyou"
    assert updated is None


def test_resolve_one_provider_call_per_board_per_run() -> None:
    """Case 6: the run cache shares one provider call across two reads."""
    board = _board(company="wehrtyou", origin=CompanyNameOrigin.SLUG)
    calls = 0

    def fetch(url: str) -> tuple[int, str]:
        nonlocal calls
        calls += 1
        return 200, json.dumps({"name": "Hudson River Trading"})

    cache: dict[str, str] = {}
    resolve_board_display_name(board, fetch=fetch, run_cache=cache)
    resolve_board_display_name(board, fetch=fetch, run_cache=cache)
    assert calls == 1


def test_resolve_request_cap_skips_provider_fetch() -> None:
    """Case 7: a cap response uses the tidied slug without a provider call."""
    board = _board(company="wehrtyou", origin=CompanyNameOrigin.SLUG)

    def fetch(url: str) -> tuple[int, str]:
        return 429, ""

    name, updated = resolve_board_display_name(board, fetch=fetch, run_cache={})
    assert name == "Wehrtyou"
    assert updated is None


def test_board_has_learned_name() -> None:
    """Learned names are detected from origin or stored text."""
    assert board_has_learned_name(_board(company="HRT", origin=CompanyNameOrigin.USER))
    assert board_has_learned_name(
        _board(
            company="Hudson River Trading",
            origin=CompanyNameOrigin.PROVIDER,
        )
    )
    assert not board_has_learned_name(
        _board(company="wehrtyou", origin=CompanyNameOrigin.SLUG)
    )


def test_fetch_greenhouse_board_name_from_fixture() -> None:
    """Greenhouse board JSON exposes a ``name`` field."""
    body = json.dumps({"name": "Hudson River Trading", "jobs": []})

    def fetch(url: str) -> tuple[int, str]:
        return 200, body

    assert fetch_greenhouse_board_name("wehrtyou", fetch) == "Hudson River Trading"


def test_scraper_upserts_learned_name_before_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scraper stores a provider name before it reads the board jobs."""
    from src.scrapers.base import SearchParams
    from src.scrapers.company_sites.board_discovery import DiscoveryResult
    from src.scrapers.company_sites.board_store import BoardStore
    from src.scrapers.company_sites.target_settings import NameResolutionOutcome

    monkeypatch.setenv("COMPANY_SITES_ENABLED", "true")
    monkeypatch.setattr(
        "src.scrapers.company_sites.company_sites_scraper.discover_boards",
        lambda *args, **kwargs: DiscoveryResult(boards=[]),
    )
    monkeypatch.setattr(
        "src.scrapers.company_sites.target_settings.resolve_waiting_names",
        lambda **kwargs: NameResolutionOutcome(searches_used=0),
    )

    store_path = tmp_path / "boards.json"
    store = BoardStore(store_path)
    store.upsert(
        _board(company="wehrtyou", origin=CompanyNameOrigin.SLUG),
    )
    gh_jobs = json.dumps(
        {
            "jobs": [
                {
                    "id": 1,
                    "title": "Engineer",
                    "location": {"name": "Singapore"},
                    "absolute_url": "https://boards.greenhouse.io/wehrtyou/jobs/1",
                }
            ]
        }
    )

    def fetch(url: str) -> tuple[int, str]:
        if url.endswith("/wehrtyou"):
            return 200, json.dumps({"name": "Hudson River Trading"})
        if "jobs" in url:
            return 200, gh_jobs
        return 404, ""

    scraper = CompanySitesScraper(
        store=store,
        fetch=fetch,
        search_fn=lambda query: [],
        max_boards=1,
        max_requests=5,
        delay_s=0,
    )
    result = scraper.search(SearchParams(keywords=["engineer"], location="Singapore"))
    assert result.listings
    assert result.listings[0].company == "Hudson River Trading"
    stored = store.list_boards()[0]
    assert stored.company == "Hudson River Trading"
    assert stored.company_name_origin == CompanyNameOrigin.PROVIDER
    # A provider name does not change where the board came from.
    assert stored.source == BoardSource.DISCOVERED
