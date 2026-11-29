"""
Settings switch and target companies for the company-site source (step 4).

The settings file in these tests is always under tmp_path.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from src.api.routes.settings import update_settings
from src.api.settings import SettingsStorage, UserSettings
from src.models.job_listing import JobSource
from src.scrapers.base import SearchParams
from src.scrapers.company_sites.board_models import BoardSource
from src.scrapers.company_sites.board_store import BoardStore
from src.scrapers.company_sites.company_sites_scraper import (
    CompanySitesScraper,
    company_sites_enabled,
)
from src.scrapers.company_sites.target_settings import resolve_waiting_names
from src.scrapers.manager import ScraperManager

GREENHOUSE = "https://boards.greenhouse.io/acme"
UNSUPPORTED = "https://example.com/careers"


def _save_sources(
    storage: SettingsStorage, *, enabled: bool, targets: list[dict[str, str]]
) -> UserSettings:
    """Write a sources section into a temp settings file."""
    raw = storage.load_settings().model_dump()
    raw["sources"] = {
        "company_sites_enabled": enabled,
        "company_site_targets": targets,
    }
    storage.save_settings(UserSettings.model_validate(raw))
    return storage.load_settings()


def test_env_forces_the_source_on_when_the_setting_is_off(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """COMPANY_SITES_ENABLED overrides a saved off switch."""
    storage = SettingsStorage(tmp_path / "settings")
    monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
    _save_sources(storage, enabled=False, targets=[])
    monkeypatch.setenv("COMPANY_SITES_ENABLED", "1")
    assert company_sites_enabled() is True


def test_env_false_overrides_a_saved_on_switch(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A false env value keeps the source off even when the setting is on."""
    storage = SettingsStorage(tmp_path / "settings")
    monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
    _save_sources(storage, enabled=True, targets=[])
    monkeypatch.setenv("COMPANY_SITES_ENABLED", "false")
    assert company_sites_enabled() is False


def test_saved_switch_turns_the_source_on_for_the_next_manager(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A manager built after the save sees the switch. An older one does not."""
    monkeypatch.delenv("COMPANY_SITES_ENABLED", raising=False)
    storage = SettingsStorage(tmp_path / "settings")
    monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
    first = ScraperManager(output_dir=str(tmp_path / "out1"))
    assert JobSource.COMPANY_SITE not in first.scrapers
    _save_sources(storage, enabled=True, targets=[])
    assert company_sites_enabled() is True
    second = ScraperManager(output_dir=str(tmp_path / "out2"))
    assert JobSource.COMPANY_SITE in second.scrapers


def test_switch_and_targets_survive_a_new_storage(tmp_path) -> None:
    """A saved switch and target list load again from the same file."""
    directory = tmp_path / "settings"
    storage = SettingsStorage(directory)
    _save_sources(
        storage,
        enabled=True,
        targets=[{"text": "Acme", "kind": "name", "status": "waiting"}],
    )
    loaded = SettingsStorage(directory).load_settings()
    sources = getattr(loaded, "sources", None)
    assert sources is not None
    assert sources.company_sites_enabled is True
    assert sources.company_site_targets[0].text == "Acme"
    assert sources.company_site_targets[0].status == "waiting"


def test_save_stores_a_board_link_and_skips_the_network(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A supported link becomes a TARGET row. Save does not search or fetch."""
    storage = SettingsStorage(tmp_path / "settings")
    calls: list[str] = []
    monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
    monkeypatch.setattr("src.api.routes.settings.get_storage", lambda: storage)
    monkeypatch.setattr(
        "src.scrapers.company_sites.board_store.DEFAULT_STORE_PATH",
        tmp_path / "boards.json",
    )

    def fail_search(*_args: object, **_kwargs: object) -> list[dict[str, str]]:
        calls.append("search")
        return []

    monkeypatch.setattr(
        "src.scrapers.company_sites.board_discovery.discover_boards",
        fail_search,
    )
    monkeypatch.setattr(
        "src.scrapers.company_sites.company_sites_scraper._http_fetch",
        lambda _url: calls.append("fetch") or (500, ""),
    )
    body = storage.load_settings().model_dump()
    body["sources"] = {
        "company_sites_enabled": False,
        "company_site_targets": [
            {"text": GREENHOUSE},
            {"text": UNSUPPORTED},
            {"text": "Harbourline"},
        ],
    }
    updated = asyncio.run(update_settings(UserSettings.model_validate(body)))
    assert calls == []
    boards = BoardStore(tmp_path / "boards.json").list_boards()
    keys = {board.key for board in boards}
    assert "greenhouse:acme" in keys
    assert all(board.source == BoardSource.TARGET for board in boards)
    texts = {item.text: item for item in updated.sources.company_site_targets}
    assert "Harbourline" in texts
    assert texts["Harbourline"].status == "waiting"
    assert UNSUPPORTED in texts
    assert texts[UNSUPPORTED].message == "not a supported job board link"
    assert texts[GREENHOUSE].status == "found"
    assert texts[GREENHOUSE].provider == "greenhouse"
    assert texts[GREENHOUSE].slug == "acme"


def test_removing_a_target_keeps_its_board(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A removed target leaves the TARGET row in the store."""
    storage = SettingsStorage(tmp_path / "settings")
    store_path = tmp_path / "boards.json"
    monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
    monkeypatch.setattr("src.api.routes.settings.get_storage", lambda: storage)
    monkeypatch.setattr(
        "src.scrapers.company_sites.board_store.DEFAULT_STORE_PATH",
        store_path,
    )
    body = storage.load_settings().model_dump()
    body["sources"] = {
        "company_sites_enabled": True,
        "company_site_targets": [{"text": GREENHOUSE}],
    }
    asyncio.run(update_settings(UserSettings.model_validate(body)))
    assert "greenhouse:acme" in {
        board.key for board in BoardStore(store_path).list_boards()
    }
    body["sources"] = {"company_sites_enabled": True, "company_site_targets": []}
    asyncio.run(update_settings(UserSettings.model_validate(body)))
    assert "greenhouse:acme" in {
        board.key for board in BoardStore(store_path).list_boards()
    }


def test_unresolved_name_is_one_search_before_keywords(tmp_path, monkeypatch) -> None:
    """One discovery search per waiting name, then keywords, inside the cap."""
    storage = SettingsStorage(tmp_path / "settings")
    monkeypatch.setattr("src.api.settings.get_storage", lambda: storage)
    monkeypatch.delenv("COMPANY_SITES_ENABLED", raising=False)
    _save_sources(
        storage,
        enabled=True,
        targets=[{"text": "Harbourline", "kind": "name", "status": "waiting"}],
    )
    queries: list[str] = []

    def search_fn(query: str) -> list[dict[str, str]]:
        queries.append(query)
        if query.startswith("Harbourline"):
            return [
                {
                    "url": "https://boards.greenhouse.io/harbourline/jobs/1",
                    "title": "ignored",
                    "snippet": "",
                }
            ]
        return []

    scraper = CompanySitesScraper(
        store=BoardStore(tmp_path / "boards.json"),
        fetch=lambda _url: (200, json.dumps({"jobs": []})),
        search_fn=search_fn,
        sleep=lambda _s: None,
        rate_limit=0,
    )
    scraper.begin_run(keywords=["python", "data"])
    scraper.search(SearchParams(keywords=["python"], location="Singapore"))
    assert queries
    assert queries[0].startswith("Harbourline")
    assert sum(1 for query in queries if query.startswith("Harbourline")) == 1
    assert any(query.startswith("python") for query in queries)
    assert any(query.startswith("data") for query in queries)
    assert len(queries) == 10
    boards = BoardStore(tmp_path / "boards.json").list_boards()
    matched = [board for board in boards if board.slug == "harbourline"]
    assert matched
    assert matched[0].source == BoardSource.TARGET
    assert matched[0].company == "Harbourline"
    loaded = storage.load_settings()
    assert loaded.sources.company_site_targets[0].status == "found"
    assert loaded.sources.company_site_targets[0].provider == "greenhouse"
    assert loaded.sources.company_site_targets[0].slug == "harbourline"


def test_waiting_name_found_on_the_third_host(tmp_path) -> None:
    """A waiting name is found only after earlier hosts had no matching slug."""
    storage = SettingsStorage(tmp_path / "settings")
    store = BoardStore(tmp_path / "boards.json")
    _save_sources(
        storage,
        enabled=True,
        targets=[{"text": "Grab", "kind": "name", "status": "waiting"}],
    )

    def search_fn(query: str) -> list[dict[str, str]]:
        if "site:jobs.ashbyhq.com" in query:
            return [
                {
                    "url": "https://jobs.ashbyhq.com/grab/jobs/1",
                    "title": "ignored",
                    "snippet": "",
                }
            ]
        return []

    outcome = resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=10,
    )
    assert outcome.searches_used == 3
    loaded = storage.load_settings()
    row = loaded.sources.company_site_targets[0]
    assert row.status == "found"
    assert row.provider == "ashby"
    assert row.slug == "grab"
    keys = {board.key for board in store.list_boards()}
    assert keys == {"ashby:grab"}


def test_cap_during_name_leaves_waiting_and_resumes_next_host(tmp_path) -> None:
    """When the cap ends mid-name, the next run continues at the next host."""
    storage = SettingsStorage(tmp_path / "settings")
    store = BoardStore(tmp_path / "boards.json")
    _save_sources(
        storage,
        enabled=True,
        targets=[{"text": "Grab", "kind": "name", "status": "waiting"}],
    )
    queries: list[str] = []

    def search_fn(query: str) -> list[dict[str, str]]:
        queries.append(query)
        return []

    outcome1 = resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=2,
    )
    assert outcome1.searches_used == 2
    paused = storage.load_settings().sources.company_site_targets[0]
    assert paused.status == "waiting"
    assert paused.next_host_index == 2
    assert "site:jobs.ashbyhq.com" not in " ".join(queries)

    queries.clear()
    outcome2 = resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=10,
    )
    assert outcome2.searches_used >= 1
    assert queries[0].startswith("Grab")
    assert "site:jobs.ashbyhq.com" in queries[0]


def test_non_matching_hits_are_not_stored_as_target(tmp_path) -> None:
    """Only a slug that matches the name becomes a TARGET row."""
    storage = SettingsStorage(tmp_path / "settings")
    store = BoardStore(tmp_path / "boards.json")
    _save_sources(
        storage,
        enabled=True,
        targets=[{"text": "Grab", "kind": "name", "status": "waiting"}],
    )

    def search_fn(query: str) -> list[dict[str, str]]:
        if "site:boards.greenhouse.io" in query:
            return [
                {
                    "url": "https://boards.greenhouse.io/stripe/jobs/1",
                    "title": "ignored",
                    "snippet": "",
                },
                {
                    "url": "https://boards.greenhouse.io/grab/jobs/1",
                    "title": "ignored",
                    "snippet": "",
                },
            ]
        return []

    resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=10,
    )
    keys = {board.key for board in store.list_boards()}
    assert keys == {"greenhouse:grab"}
    row = storage.load_settings().sources.company_site_targets[0]
    assert row.slug == "grab"
    assert row.provider == "greenhouse"


def test_settings_save_during_name_resolution_is_not_lost(tmp_path) -> None:
    """A concurrent save is kept when name resolution writes status only."""
    storage = SettingsStorage(tmp_path / "settings")
    store = BoardStore(tmp_path / "boards.json")
    _save_sources(
        storage,
        enabled=True,
        targets=[{"text": "Grab", "kind": "name", "status": "waiting"}],
    )
    calls = 0

    def search_fn(query: str) -> list[dict[str, str]]:
        nonlocal calls
        calls += 1
        if calls == 1:
            _save_sources(
                storage,
                enabled=False,
                targets=[
                    {"text": "Grab", "kind": "name", "status": "waiting"},
                    {"text": "Extra", "kind": "name", "status": "waiting"},
                ],
            )
        return []

    resolve_waiting_names(
        search=search_fn,
        location="Singapore",
        store=store,
        settings_store=storage,
        max_searches=10,
    )
    loaded = storage.load_settings()
    assert loaded.sources.company_sites_enabled is False
    texts = {row.text for row in loaded.sources.company_site_targets}
    assert texts == {"Grab", "Extra"}
    grab = next(
        row for row in loaded.sources.company_site_targets if row.text == "Grab"
    )
    assert grab.status == "not_found"
