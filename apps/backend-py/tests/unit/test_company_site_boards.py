"""
Unit tests for company-site board list (step 2): store, URLs, learned, discovery.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.scrapers.company_sites.board_discovery import (
    DEFAULT_DISCOVERY_HOSTS,
    DiscoveryCap,
    discover_boards,
    discovery_query,
)
from src.scrapers.company_sites.board_learned import boards_from_finder_cache
from src.scrapers.company_sites.board_models import (
    BoardSource,
    CompanySiteBoard,
    merge_board,
)
from src.scrapers.company_sites.board_store import BoardStore
from src.scrapers.company_sites.board_targets import target_board_from_url
from src.scrapers.company_sites.board_url import parse_ats_board_url
from src.scrapers.company_sites.types import AtsProvider
from src.submission.company_site_cache import CompanySiteCache


class TestParseAtsBoardUrl:
    """ATS career URLs map to provider and API slug."""

    @pytest.mark.parametrize(
        "url,provider,slug",
        [
            (
                "https://boards.greenhouse.io/acme/jobs/4012345001",
                AtsProvider.GREENHOUSE,
                "acme",
            ),
            (
                "https://jobs.lever.co/widget-co/abc-123",
                AtsProvider.LEVER,
                "widget-co",
            ),
            (
                "https://jobs.ashbyhq.com/stripe-api/software-engineer",
                AtsProvider.ASHBY,
                "stripe-api",
            ),
            (
                "https://careers.smartrecruiters.com/DemoCorp",
                AtsProvider.SMARTRECRUITERS,
                "DemoCorp",
            ),
            (
                "https://apply.workable.com/demo-co/",
                AtsProvider.WORKABLE,
                "demo-co",
            ),
        ],
    )
    def test_supported_board_urls(
        self, url: str, provider: AtsProvider, slug: str
    ) -> None:
        """Known ATS URL shapes yield provider and slug."""
        parsed = parse_ats_board_url(url)
        assert parsed is not None
        assert parsed.provider == provider
        assert parsed.slug == slug

    def test_parses_path_when_query_string_present(self) -> None:
        """Query strings do not block board extraction from the path."""
        gh = parse_ats_board_url("https://boards.greenhouse.io/acme/jobs/1?gh_jid=1")
        assert gh is not None
        assert gh.slug == "acme"
        lev = parse_ats_board_url(
            "https://jobs.lever.co/acme/x/apply?lever-origin=applied"
        )
        assert lev is not None
        assert lev.slug == "acme"

    def test_lever_eu_host_sets_eu_flag(self) -> None:
        """jobs.eu.lever.co rows carry eu=True for step 3 readers."""
        parsed = parse_ats_board_url("https://jobs.eu.lever.co/widget-co/posting")
        assert parsed is not None
        assert parsed.eu is True
        us = parse_ats_board_url("https://jobs.lever.co/widget-co/posting")
        assert us is not None
        assert us.eu is False

    def test_greenhouse_host_and_reserved_segments(self) -> None:
        """Only official Greenhouse hosts; reject embed/v1 and non-http(s)."""
        assert (
            parse_ats_board_url("https://boards.greenhouse.io/acme/jobs/1") is not None
        )
        assert (
            parse_ats_board_url("https://job-boards.greenhouse.io/acme/jobs/1")
            is not None
        )
        assert parse_ats_board_url("https://evil.greenhouse.io/acme/jobs/1") is None
        assert parse_ats_board_url("https://boards.greenhouse.io/embed/job") is None
        assert parse_ats_board_url("https://boards.greenhouse.io/v1/board") is None
        assert parse_ats_board_url("ftp://boards.greenhouse.io/acme/jobs/1") is None

    def test_rejects_workday_and_invalid_slug(self) -> None:
        """Unsupported hosts and invalid slugs are rejected."""
        assert parse_ats_board_url("https://acme.wd5.myworkdayjobs.com/careers") is None

    def test_board_key_is_lower_case_slug_preserved(self) -> None:
        """Key is lower case; slug keeps original casing."""
        parsed = parse_ats_board_url("https://careers.smartrecruiters.com/DemoCorp")
        assert parsed is not None
        assert parsed.slug == "DemoCorp"
        assert parsed.key == "smartrecruiters:democorp"


class TestBoardStore:
    """Persistent board list under a test directory only."""

    def test_upsert_and_list_unique_by_provider_slug(self, tmp_path: Path) -> None:
        """One record per provider and slug; upsert updates metadata."""
        store = BoardStore(tmp_path / "boards.json")
        first = CompanySiteBoard(
            provider=AtsProvider.GREENHOUSE,
            slug="acme",
            company="Acme",
            source=BoardSource.DISCOVERED,
            added_at=datetime(2026, 1, 1, tzinfo=UTC),
            source_url="https://boards.greenhouse.io/acme",
            discovered_keyword="engineer",
        )
        store.upsert(first)
        second = CompanySiteBoard(
            provider=AtsProvider.GREENHOUSE,
            slug="acme",
            company="Acme Pte",
            source=BoardSource.LEARNED,
            added_at=datetime(2026, 1, 2, tzinfo=UTC),
            source_url="https://boards.greenhouse.io/acme/jobs/1",
        )
        store.upsert(second)
        boards = store.list_boards()
        assert len(boards) == 1
        assert boards[0].company == "Acme Pte"
        assert boards[0].source == BoardSource.LEARNED

    def test_mark_last_read_persists(self, tmp_path: Path) -> None:
        """last_read_at is stored and reloaded."""
        path = tmp_path / "boards.json"
        store = BoardStore(path)
        store.upsert(
            CompanySiteBoard(
                provider=AtsProvider.LEVER,
                slug="demo",
                company="Demo",
                source=BoardSource.TARGET,
                added_at=datetime(2026, 1, 1, tzinfo=UTC),
            )
        )
        when = datetime(2026, 2, 1, 12, 0, tzinfo=UTC)
        store.mark_last_read(AtsProvider.LEVER, "demo", when)
        store2 = BoardStore(path)
        row = store2.list_boards()[0]
        assert row.last_read_at == when

    def test_corrupt_store_file_moved_aside(self, tmp_path: Path) -> None:
        """Unreadable boards.json is renamed; store starts empty and can save."""
        path = tmp_path / "boards.json"
        path.write_text("{not-json", encoding="utf-8")
        store = BoardStore(path)
        assert store.list_boards() == []
        corrupt = list(tmp_path.glob("boards.json.corrupt-*"))
        assert len(corrupt) == 1
        store.upsert(
            CompanySiteBoard(
                provider=AtsProvider.GREENHOUSE,
                slug="fresh",
                company="fresh",
                source=BoardSource.TARGET,
                added_at=datetime(2026, 1, 1, tzinfo=UTC),
            )
        )
        assert path.exists()
        assert json.loads(path.read_text(encoding="utf-8"))


class TestMergeBoard:
    """Merge rules for store upserts."""

    def test_last_read_at_uses_newer_timestamp(self) -> None:
        """Merging keeps the latest last_read_at when both sides have one."""
        older = datetime(2026, 1, 1, tzinfo=UTC)
        newer = datetime(2026, 6, 1, tzinfo=UTC)
        base = CompanySiteBoard(
            provider=AtsProvider.LEVER,
            slug="demo",
            company="Demo",
            source=BoardSource.LEARNED,
            added_at=older,
            last_read_at=older,
        )
        incoming = CompanySiteBoard(
            provider=AtsProvider.LEVER,
            slug="demo",
            company="Demo",
            source=BoardSource.DISCOVERED,
            added_at=newer,
            last_read_at=newer,
        )
        merged = merge_board(base, incoming)
        assert merged.last_read_at == newer


class TestLearnedBoards:
    """Finder cache files add learned boards without changing finder rules."""

    def test_imports_supported_ats_from_cache_files(self, tmp_path: Path) -> None:
        """Verified ATS URLs in cache JSON become learned boards."""
        cache = CompanySiteCache(tmp_path)
        cache.put(
            "mcf-100",
            {
                "level": "exact",
                "url": "https://boards.greenhouse.io/harbourline/jobs/99",
                "page_title": "Engineer - Harbourline",
                "search_failed": False,
                "pages_attempted": 1,
                "pages_loaded": 1,
            },
        )
        cache.put(
            "mcf-101",
            {
                "level": "none",
                "url": None,
                "search_failed": False,
                "pages_attempted": 0,
                "pages_loaded": 0,
            },
        )
        boards = boards_from_finder_cache(
            cache, company_names={"mcf-100": "Harbourline"}
        )
        assert len(boards) == 1
        assert boards[0].provider == AtsProvider.GREENHOUSE
        assert boards[0].slug == "harbourline"
        assert boards[0].company == "Harbourline"
        assert boards[0].source == BoardSource.LEARNED


class TestTargetBoards:
    """User target list rows (Settings wiring in step 4)."""

    def test_target_from_careers_url(self) -> None:
        """A workable board link becomes a TARGET row."""
        row = target_board_from_url(
            "https://apply.workable.com/my-co/",
            company="My Co",
        )
        assert row is not None
        assert row.source == BoardSource.TARGET
        assert row.slug == "my-co"
        assert row.company == "My Co"


class TestBoardDiscovery:
    """DuckDuckGo discovery is injected; no network in CI."""

    def test_discovery_query_limits_to_host(self) -> None:
        """Query uses site: for each ATS host."""
        q = discovery_query("data engineer", DEFAULT_DISCOVERY_HOSTS[0], "Singapore")
        assert "site:" in q
        assert "data engineer" in q
        assert "Singapore" in q

    def test_discover_boards_respects_per_run_cap(self) -> None:
        """Search is stopped after the per-run cap even when more keywords remain."""
        calls: list[str] = []

        def fake_search(query: str) -> list[dict[str, str]]:
            calls.append(query)
            n = len(calls)
            return [
                {
                    "url": f"https://boards.greenhouse.io/corp{n}/jobs/1",
                    "title": f"Engineer - Corp {n}",
                    "snippet": "",
                }
            ]

        cap = DiscoveryCap(max_searches=2)
        result = discover_boards(
            ["alpha", "beta", "gamma"],
            location="Singapore",
            search=fake_search,
            cap=cap,
            hosts=[DEFAULT_DISCOVERY_HOSTS[0]],
        )
        boards = result.boards
        assert len(calls) == 2
        assert len(boards) == 2
        assert all(b.source == BoardSource.DISCOVERED for b in boards)
        assert all(b.discovered_keyword in ("alpha", "beta") for b in boards)

    @pytest.mark.parametrize(
        "title,slug",
        [
            ("Job Application for X at Acme", "acme-corp"),
            ("Hewlett-Packard - Engineer", "hewlett-packard"),
            ("Software Engineer @ Acme", "acme"),
        ],
    )
    def test_discover_uses_slug_not_search_title(self, title: str, slug: str) -> None:
        """Company name on discovery rows is the slug until the reader supplies a name."""

        def fake_search(_query: str) -> list[dict[str, str]]:
            return [
                {
                    "url": f"https://boards.greenhouse.io/{slug}/jobs/1",
                    "title": title,
                    "snippet": "",
                }
            ]

        result = discover_boards(
            ["engineer"],
            search=fake_search,
            cap=DiscoveryCap(max_searches=1),
            hosts=[DEFAULT_DISCOVERY_HOSTS[0]],
        )
        boards = result.boards
        assert len(boards) == 1
        assert boards[0].company == slug

    def test_discover_round_robin_keywords_before_second_pass(self) -> None:
        """Each keyword is searched once per host round before any repeats."""
        calls: list[tuple[str, str]] = []
        keywords = ["k0", "k1", "k2", "k3"]
        hosts = [f"host{i}.example" for i in range(5)]

        def fake_search(query: str) -> list[dict[str, str]]:
            kw_match = re.search(r"^(k\d)\s", query)
            host_match = re.search(r"site:([\w.]+)", query)
            assert kw_match and host_match
            calls.append((kw_match.group(1), host_match.group(1)))
            slug = f"{kw_match.group(1)}-{host_match.group(1).split('.')[0]}"
            return [
                {
                    "url": f"https://boards.greenhouse.io/{slug}/jobs/1",
                    "title": "ignored",
                    "snippet": "",
                }
            ]

        discover_boards(
            keywords,
            search=fake_search,
            cap=DiscoveryCap(max_searches=10),
            hosts=hosts,
        )
        assert len(calls) == 10
        assert [c[0] for c in calls[:4]] == keywords
        assert [c[0] for c in calls[4:8]] == keywords
        assert calls[8][0] == "k0"
        assert calls[9][0] == "k1"
        assert calls[0][1] == "host0.example"
        assert calls[4][1] == "host1.example"

    def test_discover_never_repeats_a_search(self) -> None:
        """With fewer keyword and host pairs than the cap, each pair runs once."""
        calls: list[str] = []

        def fake_search(query: str) -> list[dict[str, str]]:
            calls.append(query)
            return []

        discover_boards(
            ["only"],
            search=fake_search,
            cap=DiscoveryCap(max_searches=10),
            hosts=list(DEFAULT_DISCOVERY_HOSTS),
        )

        assert len(calls) == len(DEFAULT_DISCOVERY_HOSTS)
        assert len(set(calls)) == len(calls)
