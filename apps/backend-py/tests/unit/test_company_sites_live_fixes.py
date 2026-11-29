"""
Step 5 fixes from live check 1: metadata, discovery share, slug match.
"""

from __future__ import annotations

import pytest

from src.api.settings import SettingsStorage
from src.models.job_listing import JobListingCollection, JobSource
from src.scrapers.base import SearchParams
from src.scrapers.company_sites.board_store import BoardStore
from src.scrapers.company_sites.company_sites_scraper import (
    CompanySitesScraper,
    name_discovery_search_budget,
)
from src.scrapers.company_sites.target_settings import (
    resolve_waiting_names,
    slug_matches_company_name,
)
from src.scrapers.manager import ScraperManager


def _save_waiting_names(storage: SettingsStorage, count: int) -> None:
    """Store many waiting target names."""
    raw = storage.load_settings().model_dump()
    raw["sources"] = {
        "company_sites_enabled": True,
        "company_site_targets": [
            {"text": f"Co{i}", "kind": "name", "status": "waiting"}
            for i in range(count)
        ],
    }
    from src.api.settings import UserSettings

    storage.save_settings(UserSettings.model_validate(raw))


class TestSlugMatchShortNames:
    """Finding 4: stricter match for short company names."""

    @pytest.mark.parametrize(
        "slug,name,expected",
        [
            ("lincsgroup", "NCS", False),
            ("ncs", "NCS", True),
            ("ncs-group", "NCS", True),
            ("shopback-2", "ShopBack", True),
            ("hudsonrivertrading", "Hudson River Trading", True),
        ],
    )
    def test_slug_matches_company_name(
        self, slug: str, name: str, expected: bool
    ) -> None:
        """Short names reject substring slugs; long names keep the loose rule."""
        assert slug_matches_company_name(slug, name) is expected


class TestNameDiscoveryShare:
    """Finding 3: target names use at most 60 percent of the discovery cap."""

    def test_budget_splits_when_keywords_run(self) -> None:
        """Six searches go to names and four to keywords when the cap is 10."""
        assert name_discovery_search_budget(10, has_run_keywords=True) == 6
        assert name_discovery_search_budget(10, has_run_keywords=False) == 10

    def test_ten_waiting_names_use_six_searches_before_keywords(
        self,
        tmp_path,
    ) -> None:
        """Ten waiting names leave four discovery searches for keywords."""
        storage = SettingsStorage(tmp_path / "settings")
        store = BoardStore(tmp_path / "boards.json")
        _save_waiting_names(storage, 10)
        queries: list[str] = []

        def search_fn(query: str) -> list[dict[str, str]]:
            queries.append(query)
            return []

        scraper = CompanySitesScraper(
            store=store,
            fetch=lambda _url: (200, '{"jobs": []}'),
            search_fn=search_fn,
            sleep=lambda _s: None,
            rate_limit=0,
        )
        scraper.begin_run(["python", "data"])
        scraper.search(SearchParams(keywords=["python"], location="Singapore"))
        name_queries = [query for query in queries if query.startswith("Co")]
        keyword_queries = [
            query for query in queries if query.split()[0] in {"python", "data"}
        ]
        assert len(name_queries) == 6
        assert len(keyword_queries) == 4

    def test_no_keywords_gives_names_the_full_cap(self, tmp_path) -> None:
        """When the run has no keywords, names may use every search."""
        storage = SettingsStorage(tmp_path / "settings")
        store = BoardStore(tmp_path / "boards.json")
        _save_waiting_names(storage, 3)
        used = 0

        def search_fn(_query: str) -> list[dict[str, str]]:
            nonlocal used
            used += 1
            return []

        scraper = CompanySitesScraper(
            store=store,
            fetch=lambda _url: (200, '{"jobs": []}'),
            search_fn=search_fn,
            sleep=lambda _s: None,
            rate_limit=0,
        )
        scraper.begin_run([])
        scraper.search(SearchParams(keywords=[], location="Singapore"))
        assert used == 10


def test_search_all_keeps_company_site_board_metadata(tmp_path) -> None:
    """Finding 2: search records include boards and requests for company_site."""
    boards = [
        {
            "provider": "lever",
            "slug": "demo",
            "count": 0,
            "skipped_rows": 0,
            "error": None,
        }
    ]

    class StubCompanySites(CompanySitesScraper):
        """Returns fixed scrape metadata without reading boards."""

        def search(self, params: SearchParams) -> JobListingCollection:
            """Return empty listings and per-board metadata."""
            _ = params
            return JobListingCollection(
                listings=[],
                source=JobSource.COMPANY_SITE,
                metadata={"boards": boards, "requests": 2},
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
        SearchParams(keywords=["python"], location="Singapore"),
        sources=[JobSource.COMPANY_SITE],
    )
    row = result.metadata["searches"][0]
    assert row["source"] == "company_site"
    assert row["boards"] == boards
    assert row["requests"] == 2


def test_name_share_pause_continues_next_host(tmp_path) -> None:
    """A name paused by the name share continues at next_host_index next run."""
    storage = SettingsStorage(tmp_path / "settings")
    store = BoardStore(tmp_path / "boards.json")
    _save_waiting_names(storage, 1)
    targets = storage.load_settings().sources.company_site_targets
    targets[0] = targets[0].model_copy(update={"text": "Grab"})
    raw = storage.load_settings().model_dump()
    raw["sources"]["company_site_targets"] = [target.model_dump() for target in targets]
    from src.api.settings import UserSettings

    storage.save_settings(UserSettings.model_validate(raw))
    queries: list[str] = []

    def search_fn(query: str) -> list[dict[str, str]]:
        queries.append(query)
        return []

    resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=2,
    )
    paused = storage.load_settings().sources.company_site_targets[0]
    assert paused.status == "waiting"
    assert paused.next_host_index == 2
    queries.clear()
    resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=6,
    )
    assert queries[0].startswith("Grab")
    assert "site:jobs.ashbyhq.com" in queries[0]
