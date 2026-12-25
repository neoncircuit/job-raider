"""
Tests for the company-sites pipeline source (step 3).

Rule R1 fixtures are in tests/fixtures/company_sites/filter_jobs.json
(25 constructed jobs, written before the filter).
"""

from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import BackgroundTasks

from src.api.models.requests import JobSearchRequest, PipelineStartRequest
from src.api.routes.jobs import search_jobs
from src.models.job_listing import (
    JobListing,
    JobListingCollection,
    JobSource,
    WorkMode,
)
from src.pipeline.shortlist import _apply_method
from src.pipeline.stages import PipelineContext, PipelineStages
from src.scrapers.base import SearchParams
from src.scrapers.company_sites.board_models import BoardSource, CompanySiteBoard
from src.scrapers.company_sites.board_store import BoardStore
from src.scrapers.company_sites.company_sites_scraper import (
    MAX_BOARDS_PER_RUN,
    CompanySitesScraper,
    company_sites_enabled,
)
from src.scrapers.company_sites.filter_jobs import filter_company_site_jobs
from src.scrapers.company_sites.types import AtsProvider
from src.scrapers.manager import ScraperManager, available_sources
from src.scrapers.storage import JobListingStorage

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "company_sites"
    / "filter_jobs.json"
)


def _listing_from_row(row: dict) -> JobListing:
    """Build a company-site listing from one fixture row."""
    return JobListing(
        title=row["title"],
        company="Fixture Co",
        job_id=f"cs-fixture-{row['id']}",
        source=JobSource.COMPANY_SITE,
        location=row["location"],
        is_remote=row["is_remote"],
        work_mode=WorkMode.REMOTE if row["is_remote"] else WorkMode.ON_SITE,
        description=row["description"],
    )


class TestCompanySitesEnabled:
    """The source is off unless COMPANY_SITES_ENABLED is set."""

    def test_off_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Missing env does not register the source."""
        monkeypatch.delenv("COMPANY_SITES_ENABLED", raising=False)
        assert company_sites_enabled() is False
        assert JobSource.COMPANY_SITE not in available_sources()

    def test_on_when_env_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A true env value registers the source."""
        monkeypatch.setenv("COMPANY_SITES_ENABLED", "1")
        assert company_sites_enabled() is True
        assert JobSource.COMPANY_SITE in available_sources()


def test_apply_method_is_external_site() -> None:
    """Company-site jobs use the external apply method."""
    assert _apply_method(JobSource.COMPANY_SITE.value, False) == "external_site"


class TestRuleR1Filter:
    """Location and keyword filter on the 25-job fixture."""

    def test_keeps_matching_jobs_and_drops_outside_location(self) -> None:
        """Zero jobs outside the location; at least 90 percent of matches kept."""
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        rows = payload["jobs"]
        assert len(rows) >= 25
        listings = [_listing_from_row(row) for row in rows]
        params = SearchParams(
            keywords=[payload["keyword"]],
            location="Singapore",
            remote=True,
        )
        kept = filter_company_site_jobs(listings, params)
        kept_ids = {job.job_id for job in kept}
        outside = [
            row
            for row in rows
            if not row["keep"] and f"cs-fixture-{row['id']}" in kept_ids
        ]
        assert outside == []
        expected = [row for row in rows if row["keep"]]
        matched = [row for row in expected if f"cs-fixture-{row['id']}" in kept_ids]
        assert len(matched) / len(expected) >= 0.9


def _board(slug: str, when: datetime | None) -> CompanySiteBoard:
    """One greenhouse board row for scraper tests."""
    return CompanySiteBoard(
        provider=AtsProvider.GREENHOUSE,
        slug=slug,
        company=slug,
        source=BoardSource.TARGET,
        added_at=datetime(2026, 1, 1, tzinfo=UTC),
        last_read_at=when,
    )


def _gh_body(title: str, location: str, description: str, job_id: int) -> str:
    """One Greenhouse jobs payload."""
    return json.dumps(
        {
            "jobs": [
                {
                    "id": job_id,
                    "title": title,
                    "location": {"name": location},
                    "absolute_url": f"https://boards.greenhouse.io/x/jobs/{job_id}",
                    "updated_at": "2026-01-10T08:30:00Z",
                    "content": f"<p>{description}</p>",
                }
            ]
        }
    )


class TestCompanySitesScraper:
    """Board reads, caps, and metadata. HTTP is injected."""

    def test_oldest_unread_boards_first_and_marks_success(self, tmp_path: Path) -> None:
        """Never-read boards come first. last_read_at updates only on success."""
        store = BoardStore(tmp_path / "boards.json")
        store.upsert(_board("old", datetime(2020, 1, 1, tzinfo=UTC)))
        store.upsert(_board("new", datetime(2026, 1, 1, tzinfo=UTC)))
        store.upsert(_board("never", None))
        calls: list[str] = []

        def fetch(url: str) -> tuple[int, str]:
            calls.append(url)
            slug = url.split("/boards/")[1].split("/")[0]
            if slug == "old":
                return 500, "no"
            return 200, _gh_body("Python Engineer", "Singapore", "APIs", 100)

        scraper = CompanySitesScraper(
            store=store,
            fetch=fetch,
            search_fn=lambda _q: [],
            sleep=lambda _s: None,
            rate_limit=0,
        )
        result = scraper.search(
            SearchParams(keywords=["python"], location="Singapore", remote=False)
        )
        order = [url.split("/boards/")[1].split("/")[0] for url in calls]
        assert order[0] == "never"
        assert "old" in order
        assert result.metadata["boards"][0]["slug"] == "never"
        by_slug = {row["slug"]: row for row in result.metadata["boards"]}
        assert by_slug["old"]["error"]
        assert by_slug["old"]["count"] == 0
        reloaded = {
            row.slug: row for row in BoardStore(tmp_path / "boards.json").list_boards()
        }
        assert reloaded["old"].last_read_at == datetime(2020, 1, 1, tzinfo=UTC)
        assert reloaded["never"].last_read_at is not None
        assert any(job.title == "Python Engineer" for job in result.listings)

    def test_target_boards_are_read_before_new_discovered_boards(
        self, tmp_path: Path
    ) -> None:
        """A target board read last run still beats never-read discovered boards."""
        store = BoardStore(tmp_path / "boards.json")
        store.upsert(_board("target", datetime(2026, 6, 1, tzinfo=UTC)))
        for slug in ("found1", "found2", "found3"):
            store.upsert(replace(_board(slug, None), source=BoardSource.DISCOVERED))
        calls: list[str] = []

        def fetch(url: str) -> tuple[int, str]:
            calls.append(url.split("/boards/")[1].split("/")[0])
            return 200, json.dumps({"jobs": []})

        scraper = CompanySitesScraper(
            store=store,
            fetch=fetch,
            search_fn=lambda _q: [],
            sleep=lambda _s: None,
            rate_limit=0,
            max_boards=2,
        )
        scraper.search(SearchParams(keywords=["python"], location="Singapore"))
        assert calls[0] == "target"
        # Each board needs a metadata call and a jobs call.
        assert len(calls) == 4
        assert calls[:2] == ["target", "target"]

    def test_one_failing_board_does_not_stop_the_run(self, tmp_path: Path) -> None:
        """Rule R2: a board error is recorded and the next board is still read."""
        store = BoardStore(tmp_path / "boards.json")
        store.upsert(_board("bad", None))
        store.upsert(_board("good", datetime(2026, 6, 1, tzinfo=UTC)))

        def fetch(url: str) -> tuple[int, str]:
            slug = url.split("/boards/")[1].split("/")[0]
            if slug == "bad":
                return 500, ""
            return 200, _gh_body("Python Engineer", "Singapore", "Work", 7)

        scraper = CompanySitesScraper(
            store=store,
            fetch=fetch,
            search_fn=lambda _q: [],
            sleep=lambda _s: None,
            rate_limit=0,
        )
        result = scraper.search(SearchParams(keywords=["python"], location="Singapore"))
        assert len(result.listings) == 1
        errors = [row for row in result.metadata["boards"] if row["error"]]
        assert len(errors) == 1
        assert errors[0]["slug"] == "bad"

    def test_request_cap_stops_further_boards(self, tmp_path: Path) -> None:
        """Pages count toward the request cap. Later boards are not fetched."""
        store = BoardStore(tmp_path / "boards.json")
        store.upsert(_board("first", None))
        store.upsert(_board("second", datetime(2026, 1, 2, tzinfo=UTC)))
        calls: list[str] = []

        def fetch(url: str) -> tuple[int, str]:
            calls.append(url)
            return 200, _gh_body("Python Engineer", "Singapore", "Work", 9)

        scraper = CompanySitesScraper(
            store=store,
            fetch=fetch,
            search_fn=lambda _q: [],
            sleep=lambda _s: None,
            rate_limit=0,
            max_requests=1,
        )
        result = scraper.search(SearchParams(keywords=["python"], location="Singapore"))
        assert len(calls) == 1
        assert result.metadata["requests"] == 1
        assert len(result.listings) == 0

    def test_discovery_runs_once_per_run(self, tmp_path: Path) -> None:
        """Each direct search() is its own run, so discovery runs again."""
        store = BoardStore(tmp_path / "boards.json")
        searches: list[str] = []

        def search_fn(query: str) -> list[dict[str, str]]:
            searches.append(query)
            return [
                {
                    "url": "https://boards.greenhouse.io/foundco/jobs/1",
                    "title": "ignored",
                    "snippet": "",
                }
            ]

        def fetch(url: str) -> tuple[int, str]:
            return 200, _gh_body("Python Engineer", "Singapore", "Work", 3)

        scraper = CompanySitesScraper(
            store=store,
            fetch=fetch,
            search_fn=search_fn,
            sleep=lambda _s: None,
            rate_limit=0,
            max_boards=MAX_BOARDS_PER_RUN,
        )
        params = SearchParams(keywords=["python"], location="Singapore")
        scraper.search(params)
        first = len(searches)
        assert first >= 1
        scraper.search(params)
        assert len(searches) == first * 2


def test_company_site_and_mcf_copy_become_one_job(
    sample_user_profile, tmp_path: Path
) -> None:
    """Rule R3: the dedupe stage keeps one job for the portal copy pair."""
    shared = dict(
        title="Python Engineer",
        company="Harbourline",
        location="Singapore",
        description="Build services",
    )
    portal = JobListing(
        job_id="mcf-1",
        source=JobSource.MYCAREERSFUTURE,
        source_url="https://www.mycareersfuture.gov.sg/job/1",
        **shared,
    )
    company = JobListing(
        job_id="cs-greenhouse-harbourline-1",
        source=JobSource.COMPANY_SITE,
        source_url="https://boards.greenhouse.io/harbourline/jobs/1",
        **shared,
    )
    context = PipelineContext(
        user_profile=sample_user_profile,
        storage=JobListingStorage(storage_dir=str(tmp_path / "listings")),
        results_dir=tmp_path / "results",
        config={"dry_run": True},
    )
    result = PipelineStages(context).stage_deduplicate([portal, company])
    assert result.success
    assert len(result.data) == 1
    assert result.data[0].source == JobSource.MYCAREERSFUTURE


def _dedupe(
    sample_user_profile, tmp_path: Path, listings: list[JobListing]
) -> list[JobListing]:
    """Run the pipeline dedupe stage and return the kept listings."""
    context = PipelineContext(
        user_profile=sample_user_profile,
        storage=JobListingStorage(storage_dir=str(tmp_path / "listings")),
        results_dir=tmp_path / "results",
        config={"dry_run": True},
    )
    result = PipelineStages(context).stage_deduplicate(listings)
    assert result.success
    return list(result.data)


def _copy(
    source: JobSource, job_id: str, company: str, title: str, location: str
) -> JobListing:
    """One listing for a portal-copy case."""
    return JobListing(
        job_id=job_id,
        source=source,
        title=title,
        company=company,
        location=location,
        description="Build services",
        source_url=f"https://example.test/{job_id}",
    )


def test_one_employer_has_one_name_after_the_dedupe_stage(
    sample_user_profile, tmp_path: Path
) -> None:
    """A name with its own initials in brackets equals the name without them."""
    full = "Centre for Strategic Infocomm Technologies"
    title = "Software Engineer"
    listings = [
        _copy(JobSource.LINKEDIN, "li-1", f"{full} (CSIT)", title, "Singapore"),
        _copy(JobSource.CAREERSATGOV, "gov-1", full, "Data Engineer", "Singapore"),
        _copy(JobSource.COMPANY_SITE, "cs-lever-csit-1", full, title, "Singapore"),
    ]
    kept = _dedupe(sample_user_profile, tmp_path, listings)
    assert [(job.job_id, job.company) for job in kept] == [
        ("li-1", full),
        ("gov-1", full),
    ]
    assert listings[0].company == f"{full} (CSIT)"


def test_portal_copy_matches_when_both_locations_are_singapore(
    sample_user_profile, tmp_path: Path
) -> None:
    """A district location and a country location are the same Singapore job."""
    kept = _dedupe(
        sample_user_profile,
        tmp_path,
        [
            _copy(
                JobSource.MYCAREERSFUTURE,
                "mcf-central",
                "Acme Pte. Ltd.",
                "Python Engineer",
                "Central, Singapore",
            ),
            _copy(
                JobSource.COMPANY_SITE,
                "cs-central",
                "Acme",
                "Python Engineer",
                "Singapore",
            ),
        ],
    )
    assert len(kept) == 1
    assert kept[0].source == JobSource.MYCAREERSFUTURE


def test_portal_copy_matches_slug_company_name(
    sample_user_profile, tmp_path: Path
) -> None:
    """A board slug matches the portal company after suffix cleanup."""
    kept = _dedupe(
        sample_user_profile,
        tmp_path,
        [
            _copy(
                JobSource.MYCAREERSFUTURE,
                "mcf-slug",
                "Acme Analytics Pte. Ltd.",
                "Python Engineer",
                "Singapore",
            ),
            _copy(
                JobSource.COMPANY_SITE,
                "cs-slug",
                "acme-analytics",
                "Python Engineer",
                "Singapore",
            ),
        ],
    )
    assert len(kept) == 1
    assert kept[0].source == JobSource.MYCAREERSFUTURE


def test_different_title_stays_two_jobs(sample_user_profile, tmp_path: Path) -> None:
    """The same company in Singapore with a different title stays two jobs."""
    kept = _dedupe(
        sample_user_profile,
        tmp_path,
        [
            _copy(
                JobSource.MYCAREERSFUTURE,
                "mcf-title",
                "Acme Pte. Ltd.",
                "Python Engineer",
                "Central, Singapore",
            ),
            _copy(
                JobSource.COMPANY_SITE,
                "cs-title",
                "Acme",
                "Data Engineer",
                "Singapore",
            ),
        ],
    )
    assert len(kept) == 2


def test_pipeline_start_accepts_company_site() -> None:
    """PipelineStartRequest accepts the company_site source id."""
    request = PipelineStartRequest(
        keywords=["python"],
        locations=["Singapore"],
        sources=["linkedin", "company_site"],
    )
    assert request.sources is not None
    assert "company_site" in request.sources


def test_job_search_request_accepts_company_site() -> None:
    """JobSearchRequest accepts the company_site source id."""
    request = JobSearchRequest(
        keywords=["python"],
        locations=["Singapore"],
        sources=["company_site"],
    )
    assert request.sources == ["company_site"]


def test_stage_scrape_keeps_company_site_source(
    sample_user_profile, tmp_path: Path
) -> None:
    """stage_scrape maps company_site to JobSource.COMPANY_SITE."""
    context = PipelineContext(
        user_profile=sample_user_profile,
        storage=JobListingStorage(storage_dir=str(tmp_path / "listings")),
        results_dir=tmp_path / "results",
        config={"dry_run": True},
    )
    stages = PipelineStages(context)
    stages.scraper_manager.search_all = MagicMock(
        return_value=JobListingCollection(listings=[], source=JobSource.COMPANY_SITE)
    )
    result = stages.stage_scrape(
        keywords=["python"],
        locations=["Singapore"],
        sources=["company_site"],
    )
    assert result.success
    called = stages.scraper_manager.search_all.call_args.kwargs["sources"]
    assert called == [JobSource.COMPANY_SITE]


def test_jobs_search_keeps_company_site_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Jobs search route maps company_site to JobSource.COMPANY_SITE."""
    captured: dict[str, object] = {}

    class _Manager:
        """Stand-in manager that records the sources it was given."""

        def __init__(self, *args: object, **kwargs: object) -> None:
            self.scrapers: dict[JobSource, object] = {}

        def search_all(
            self,
            params: SearchParams,
            sources: list[JobSource] | None = None,
        ) -> JobListingCollection:
            del params
            captured["sources"] = sources
            return JobListingCollection(listings=[], source=JobSource.COMPANY_SITE)

    monkeypatch.setattr("src.api.routes.jobs.ScraperManager", _Manager)
    monkeypatch.setattr(
        "src.api.routes.jobs._listing_storage",
        lambda: MagicMock(upsert_listings=lambda _rows: None),
    )
    monkeypatch.setattr("src.api.routes.jobs._active_profile", lambda: None)
    monkeypatch.setattr(
        "src.api.routes.jobs.AppliedGuard",
        lambda: MagicMock(annotate_listings=lambda rows: rows),
    )
    request = JobSearchRequest(
        keywords=["python"],
        locations=["Singapore"],
        sources=["company_site"],
    )
    asyncio.run(search_jobs(request, BackgroundTasks()))
    assert captured["sources"] == [JobSource.COMPANY_SITE]


def test_parallel_saves_do_not_lose_the_store(tmp_path: Path) -> None:
    """Concurrent last-read writes keep a readable boards file."""
    path = tmp_path / "boards.json"
    store = BoardStore(path)
    for slug in ("a", "b", "c"):
        store.upsert(_board(slug, None))

    def mark(index: int) -> bool:
        slug = ("a", "b", "c")[index % 3]
        return store.mark_last_read(AtsProvider.GREENHOUSE, slug)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(mark, range(24)))
    assert all(results)
    reloaded = BoardStore(path)
    assert len(reloaded.list_boards()) == 3
    assert all(row.last_read_at is not None for row in reloaded.list_boards())


def test_search_all_reads_each_board_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Three keyword threads share one board read and keep each keyword's jobs."""
    monkeypatch.delenv("COMPANY_SITES_ENABLED", raising=False)
    store = BoardStore(tmp_path / "boards.json")
    titles = {
        "alpha": ("Python Engineer", 1),
        "beta": ("Data Analyst", 2),
        "gamma": ("ML Engineer", 3),
    }
    for slug in titles:
        store.upsert(_board(slug, None))
    calls: list[str] = []
    searches: list[str] = []

    def fetch(url: str) -> tuple[int, str]:
        calls.append(url)
        slug = url.split("/boards/")[1].split("/")[0]
        title, job_id = titles[slug]
        return 200, _gh_body(title, "Singapore", title, job_id)

    def search_fn(query: str) -> list[dict[str, str]]:
        searches.append(query)
        return []

    scraper = CompanySitesScraper(
        store=store,
        fetch=fetch,
        search_fn=search_fn,
        sleep=lambda _s: None,
        rate_limit=0,
    )
    manager = ScraperManager(
        output_dir=str(tmp_path / "out"),
        deduplicate=False,
    )
    manager.scrapers = {JobSource.COMPANY_SITE: scraper}
    result = manager.search_all(
        SearchParams(
            keywords=["python", "data", "ml"],
            location="Singapore",
            remote=False,
        ),
        sources=[JobSource.COMPANY_SITE],
    )
    rows = result.metadata["searches"]
    assert len(rows) == 3
    assert all(row["error"] is None for row in rows)
    assert {row["keyword"] for row in rows} == {"python", "data", "ml"}
    assert len(calls) == 6
    # Discovery uses every keyword of the run, up to the cap of 10 searches.
    assert len(searches) == 10
    found = {job.title for job in result.listings}
    assert found == {"Python Engineer", "Data Analyst", "ML Engineer"}


def test_discovery_uses_every_keyword_of_the_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Discovery in a shared run searches with all run keywords, not one thread's."""
    monkeypatch.delenv("COMPANY_SITES_ENABLED", raising=False)
    searches: list[str] = []

    def search_fn(query: str) -> list[dict[str, str]]:
        searches.append(query)
        return []

    scraper = CompanySitesScraper(
        store=BoardStore(tmp_path / "boards.json"),
        fetch=lambda _url: (200, '{"jobs": []}'),
        search_fn=search_fn,
        sleep=lambda _s: None,
        rate_limit=0,
    )
    manager = ScraperManager(output_dir=str(tmp_path / "out"), deduplicate=False)
    manager.scrapers = {JobSource.COMPANY_SITE: scraper}

    manager.search_all(
        SearchParams(keywords=["k0", "k1"], location="Singapore", remote=False),
        sources=[JobSource.COMPANY_SITE],
    )

    assert {query.split()[0] for query in searches} == {"k0", "k1"}
    assert len(searches) == len(set(searches)) == 10
