"""
Blocked DuckDuckGo search handling (findings 6 and 7).

All HTML comes from recorded fixtures. Tests do not call DuckDuckGo.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.api.settings import SettingsStorage, UserSettings
from src.generation.company_mission_search import (
    SearchBlockedError,
    duckduckgo_html_search_response,
    resolve_company_mission,
)
from src.models.job_listing import JobListingCollection, JobSource
from src.scrapers.base import SearchParams
from src.scrapers.company_sites.board_discovery import DiscoveryCap, discover_boards
from src.scrapers.company_sites.board_store import BoardStore
from src.scrapers.company_sites.company_sites_scraper import CompanySitesScraper
from src.scrapers.company_sites.target_settings import resolve_waiting_names
from src.scrapers.manager import ScraperManager
from src.submission.company_site import find_company_site

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "duckduckgo"


def _fixture(name: str) -> str:
    """Load a recorded DuckDuckGo HTML fixture."""
    return (FIXTURES / name).read_text(encoding="utf-8")


class TestSearchBlockedDetection:
    """Finding 6: bot check pages raise SearchBlockedError."""

    def test_bot_check_fixture_raises(self) -> None:
        """HTTP 202 bot check text raises SearchBlockedError."""
        html = _fixture("bot_check.html")
        with pytest.raises(SearchBlockedError):
            duckduckgo_html_search_response(202, html)

    def test_zero_result_fixture_returns_empty(self) -> None:
        """A normal page with no organic rows returns an empty list."""
        html = _fixture("zero_results.html")
        assert duckduckgo_html_search_response(200, html) == []

    def test_resolve_company_mission_reports_block(self) -> None:
        """Mission search reports status error when search is blocked."""
        with patch(
            "src.generation.company_mission_search.search_duckduckgo_html",
            side_effect=SearchBlockedError("blocked"),
        ):
            result = resolve_company_mission("Acme", enabled=True)
        assert result.status == "error"
        assert "blocked" in (result.skip_reason or "").lower()

    def test_finder_reports_search_failed(self) -> None:
        """Find company site sets search_failed on RequestException."""

        def blocked(_query: str) -> list[dict[str, str]]:
            raise SearchBlockedError("blocked")

        result = find_company_site(
            "Acme",
            "Engineer",
            search=blocked,
            fetch=lambda _url: ("", ""),
        )
        assert result.search_failed is True


class TestDiscoverBoardsBlocked:
    """Finding 7: discovery stops and records the error."""

    def test_second_search_error_stops_with_first_boards(self) -> None:
        """A failing second query keeps the first boards and makes no third call."""
        calls = 0

        def search_fn(query: str) -> list[dict[str, str]]:
            nonlocal calls
            calls += 1
            if calls == 1:
                return [
                    {
                        "url": "https://boards.greenhouse.io/acme/jobs/1",
                        "title": "Engineer",
                        "snippet": "",
                    }
                ]
            raise SearchBlockedError("blocked")

        result = discover_boards(
            ["alpha", "beta"],
            search=search_fn,
            cap=DiscoveryCap(max_searches=3),
            hosts=["boards.greenhouse.io"],
        )
        assert calls == 2
        assert len(result.boards) == 1
        assert result.error is not None
        assert "SearchBlockedError" in result.error
        assert len(result.searches) == 2
        assert result.searches[1].error is not None

    def test_all_hosts_empty_without_error_still_not_found(self, tmp_path) -> None:
        """Empty hits on every host still mark a name not_found."""
        storage = SettingsStorage(tmp_path / "settings")
        store = BoardStore(tmp_path / "boards.json")
        raw = storage.load_settings().model_dump()
        raw["sources"] = {
            "company_sites_enabled": True,
            "company_site_targets": [
                {"text": "Nobody", "kind": "name", "status": "waiting"}
            ],
        }
        storage.save_settings(UserSettings.model_validate(raw))

        outcome = resolve_waiting_names(
            search=lambda _q: [],
            location="Singapore",
            store=store,
            settings_store=storage,
            max_searches=10,
        )
        assert outcome.error is None
        row = storage.load_settings().sources.company_site_targets[0]
        assert row.status == "not_found"

    def test_blocked_name_stays_waiting_and_skips_keywords(
        self, tmp_path, monkeypatch
    ) -> None:
        """A blocked name search leaves waiting, skips the next name and keywords."""
        storage = SettingsStorage(tmp_path / "settings")
        monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
        raw = storage.load_settings().model_dump()
        raw["sources"] = {
            "company_sites_enabled": True,
            "company_site_targets": [
                {"text": "Alpha", "kind": "name", "status": "waiting"},
                {"text": "Beta", "kind": "name", "status": "waiting"},
            ],
        }
        storage.save_settings(UserSettings.model_validate(raw))
        store = BoardStore(tmp_path / "boards.json")
        queries: list[str] = []

        def search_fn(query: str) -> list[dict[str, str]]:
            queries.append(query)
            if query.startswith("Alpha"):
                raise SearchBlockedError("blocked")
            return []

        scraper = CompanySitesScraper(
            store=store,
            fetch=lambda _url: (200, '{"jobs": []}'),
            search_fn=search_fn,
            sleep=lambda _s: None,
            rate_limit=0,
        )
        scraper.begin_run(["python"])
        collection = scraper.search(
            SearchParams(keywords=["python"], location="Singapore")
        )
        assert len(queries) == 1
        loaded = storage.load_settings()
        alpha = loaded.sources.company_site_targets[0]
        beta = loaded.sources.company_site_targets[1]
        assert alpha.status == "waiting"
        assert alpha.next_host_index == 0
        assert beta.status == "waiting"
        discovery = collection.metadata.get("discovery") or {}
        assert discovery.get("error") is not None
        assert not any(query.startswith("python") for query in queries)


def test_run_record_carries_discovery_on_first_company_site_row(tmp_path) -> None:
    """The first company_site search record carries discovery searches and error."""

    class StubCompanySites(CompanySitesScraper):
        """Returns fixed metadata for the manager test."""

        def search(self, params: SearchParams) -> JobListingCollection:
            """Return discovery payload once per shared run."""
            _ = params
            return JobListingCollection(
                listings=[],
                source=JobSource.COMPANY_SITE,
                metadata={
                    "boards": [],
                    "requests": 0,
                    "discovery": {
                        "searches": [
                            {
                                "query": "python Singapore site:boards.greenhouse.io",
                                "host": "boards.greenhouse.io",
                                "hit_count": 0,
                                "boards_found": 0,
                                "error": "SearchBlockedError: blocked",
                            }
                        ],
                        "error": "SearchBlockedError: blocked",
                    },
                },
            )

    manager = ScraperManager(output_dir=str(tmp_path / "out"), deduplicate=False)
    manager.scrapers = {
        JobSource.COMPANY_SITE: StubCompanySites(
            store=BoardStore(tmp_path / "boards.json"),
            fetch=lambda _url: (200, "[]"),
            sleep=lambda _s: None,
            rate_limit=0,
        )
    }
    result = manager.search_all(
        SearchParams(keywords=["python", "data"], location="Singapore"),
        sources=[JobSource.COMPANY_SITE],
    )
    rows = [
        row for row in result.metadata["searches"] if row["source"] == "company_site"
    ]
    assert rows[0]["discovery"]["error"] == "SearchBlockedError: blocked"
    assert rows[1].get("discovery") is None
    assert all("_discovery_payload" not in row for row in rows)


def _save_targets(storage: SettingsStorage, names: list[str]) -> None:
    """
    Save waiting target names to a temp settings file.

    Args:
        storage: Temp settings storage.
        names: Company names to store as waiting.
    """
    raw = storage.load_settings().model_dump()
    raw["sources"] = {
        "company_sites_enabled": True,
        "company_site_targets": [
            {"text": name, "kind": "name", "status": "waiting"} for name in names
        ],
    }
    storage.save_settings(UserSettings.model_validate(raw))


def test_block_keeps_name_results_from_earlier_in_the_run(tmp_path) -> None:
    """Names resolved before a block keep their result; the blocked name keeps its host."""
    storage = SettingsStorage(tmp_path / "settings")
    _save_targets(storage, ["Alpha", "Beta"])
    store = BoardStore(tmp_path / "boards.json")

    def search_fn(query: str) -> list[dict[str, str]]:
        if query.startswith("Alpha"):
            return [
                {
                    "url": "https://boards.greenhouse.io/alpha",
                    "title": "",
                    "snippet": "",
                }
            ]
        if "site:boards.greenhouse.io" in query:
            return []
        raise SearchBlockedError("blocked")

    outcome = resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=10,
    )

    assert outcome.error is not None
    alpha, beta = storage.load_settings().sources.company_site_targets
    assert (alpha.status, alpha.provider, alpha.slug) == (
        "found",
        "greenhouse",
        "alpha",
    )
    assert (beta.status, beta.next_host_index) == ("waiting", 1)
    assert [b.slug for b in store.list_boards()] == ["alpha"]


def test_block_during_keyword_discovery_keeps_earlier_boards(
    tmp_path, monkeypatch
) -> None:
    """Boards found by keyword discovery before a block are stored."""
    storage = SettingsStorage(tmp_path / "settings")
    monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
    store = BoardStore(tmp_path / "boards.json")
    calls: list[str] = []

    def search_fn(query: str) -> list[dict[str, str]]:
        calls.append(query)
        if len(calls) == 1:
            return [
                {"url": "https://boards.greenhouse.io/acme", "title": "", "snippet": ""}
            ]
        raise SearchBlockedError("blocked")

    scraper = CompanySitesScraper(
        store=store,
        fetch=lambda _url: (200, '{"jobs": []}'),
        search_fn=search_fn,
        sleep=lambda _s: None,
        rate_limit=0,
    )
    scraper.begin_run(["python", "data"])
    collection = scraper.search(SearchParams(keywords=["python"], location="Singapore"))

    assert len(calls) == 2
    assert "acme" in [b.slug for b in store.list_boards()]
    assert (collection.metadata.get("discovery") or {}).get("error") is not None
