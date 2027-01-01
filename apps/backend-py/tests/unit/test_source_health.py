"""
Tests for scrape source health aggregation and scraper-manager behaviour.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, List, Optional
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.api.auth import verify_api_key
from src.api.main import app
from src.api.routes.pipeline import pipeline_runs
from src.models.job_listing import JobListingCollection, JobSource
from src.pipeline.source_health import build_source_health, sanitize_first_error
from src.pipeline.stages import StageResult
from src.scrapers.base import SearchParams
from src.scrapers.manager import (
    ScraperManager,
    available_sources,
    default_search_sources,
)


class TestSourceHealthAggregation:
    """Tests for build_source_health and sanitize_first_error."""

    def test_build_source_health_counts_failures_and_skips(self) -> None:
        """Each source gets searches, failed, skipped, and listings totals."""
        rows = [
            {"source": "linkedin", "keyword": "a", "count": 0, "error": "HTTP 500"},
            {"source": "linkedin", "keyword": "b", "count": 2, "error": None},
            {
                "source": "jsearch",
                "keyword": "a",
                "count": 0,
                "error": None,
                "skip_reason": "stopped after HTTP 429",
            },
        ]
        health = build_source_health(rows)
        by_id = {row["source"]: row for row in health}
        assert by_id["linkedin"]["searches"] == 2
        assert by_id["linkedin"]["failed"] == 1
        assert by_id["linkedin"]["listings"] == 2
        assert by_id["linkedin"]["first_error"] == "HTTP 500"
        assert by_id["jsearch"]["skipped"] == 1
        assert by_id["jsearch"]["failed"] == 0

    def test_sanitize_strips_html_and_query_strings(self) -> None:
        """first_error text has no HTML or URL query parameters."""
        raw = (
            "ScrapingException: HTTP 403 at https://x.test/path?api_key=secret"
            "<html><body>blocked</body></html>"
        )
        cleaned = sanitize_first_error(raw)
        assert cleaned is not None
        assert "api_key" not in cleaned
        assert "<" not in cleaned
        assert len(cleaned) <= 120


class ConcurrencyTrackingFake:
    """Tracks how many concurrent search calls run."""

    def __init__(self, sample_job_listing: Any) -> None:
        """Store a listing template."""
        self._listing = sample_job_listing
        self.active = 0
        self.max_active = 0
        self.lock = threading.Lock()

    def search(self, params: SearchParams) -> JobListingCollection:
        """Sleep briefly and track concurrency."""
        with self.lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        time.sleep(0.05)
        with self.lock:
            self.active -= 1
        keyword = params.keywords[0] if params.keywords else "x"
        own = self._listing.model_copy(update={"job_id": f"mcf-{keyword}"})
        return JobListingCollection(listings=[own])


class JSearchQuotaFake:
    """Fails the first call with HTTP 429."""

    def __init__(self, sample_job_listing: Any) -> None:
        """Store a listing template."""
        self._listing = sample_job_listing
        self.calls = 0

    def search(self, params: SearchParams) -> JobListingCollection:
        """Raise on the first call only."""
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("ScrapingException: JSearch HTTP 429 Too many requests")
        own = self._listing.model_copy(update={"job_id": "jsearch-ok"})
        return JobListingCollection(listings=[own])


@pytest.fixture
def manager_path(tmp_path: Path) -> ScraperManager:
    """
    Return a manager that writes under a temporary folder.

    Args:
        tmp_path: Pytest temporary directory.

    Returns:
        A ``ScraperManager`` instance.
    """
    return ScraperManager(output_dir=str(tmp_path / "listings"))


def test_mcf_searches_run_serially(
    manager_path: ScraperManager, sample_job_listing: Any
) -> None:
    """MyCareersFuture keyword searches do not overlap."""
    fake = ConcurrencyTrackingFake(sample_job_listing)
    manager_path.scrapers = {JobSource.MYCAREERSFUTURE: fake}
    params = SearchParams(keywords=["Python", "Go", "Rust"], limit=30)
    manager_path.search_all(params, sources=[JobSource.MYCAREERSFUTURE])
    assert fake.max_active == 1


def test_jsearch_stops_after_http_429(
    manager_path: ScraperManager, sample_job_listing: Any
) -> None:
    """After HTTP 429, later JSearch searches are skipped."""
    fake = JSearchQuotaFake(sample_job_listing)
    manager_path.scrapers = {JobSource.JSEARCH: fake}
    params = SearchParams(keywords=["a", "b", "c"], limit=10)
    collection = manager_path.search_all(params, sources=[JobSource.JSEARCH])
    rows = collection.metadata["searches"]
    assert fake.calls == 1
    assert len(rows) == 3
    assert rows[0]["error"] is not None
    assert rows[1].get("skip_reason")
    assert rows[2].get("skip_reason")
    assert collection.listings == []


class ScriptedFake:
    """Fails or answers each call in turn, and records call times."""

    def __init__(
        self,
        sample_job_listing: Any,
        failures: List[bool],
        tracker: Optional["OverlapTracker"] = None,
    ) -> None:
        """
        Store the plan of failures.

        Args:
            sample_job_listing: Listing template.
            failures: True for a call that raises HTTP 504, False for a result.
            tracker: Optional shared tracker for overlap checks.
        """
        self._listing = sample_job_listing
        self._failures = list(failures)
        self._tracker = tracker
        self.calls = 0

    def search(self, params: SearchParams) -> JobListingCollection:
        """Raise or answer by the plan; hold the call briefly for overlap."""
        index = self.calls
        self.calls += 1
        if self._tracker is not None:
            self._tracker.enter()
            time.sleep(0.1)
            self._tracker.leave()
        if index < len(self._failures) and self._failures[index]:
            raise RuntimeError("ScrapingException: API returned HTTP 504")
        own = self._listing.model_copy(update={"job_id": f"ok-{index}-{id(self)}"})
        return JobListingCollection(listings=[own])


class OverlapTracker:
    """Counts how many searches run at the same time across fakes."""

    def __init__(self) -> None:
        """Start with no active searches."""
        self.active = 0
        self.max_active = 0
        self.lock = threading.Lock()

    def enter(self) -> None:
        """Record the start of one search."""
        with self.lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)

    def leave(self) -> None:
        """Record the end of one search."""
        with self.lock:
            self.active -= 1


def test_mcf_stops_after_two_failed_searches_in_a_row(
    manager_path: ScraperManager, sample_job_listing: Any
) -> None:
    """A slow MyCareersFuture day does not hold the run for every keyword."""
    fake = ScriptedFake(sample_job_listing, failures=[True] * 5)
    manager_path.scrapers = {JobSource.MYCAREERSFUTURE: fake}
    params = SearchParams(keywords=["a", "b", "c", "d", "e"], limit=50)
    rows = manager_path.search_all(params, sources=[JobSource.MYCAREERSFUTURE])
    searches = rows.metadata["searches"]
    assert fake.calls == 2
    assert [bool(row["error"]) for row in searches] == [True, True, False, False, False]
    assert all(row.get("skip_reason") for row in searches[2:])
    assert "2 failed searches" in searches[2]["skip_reason"]


def test_mcf_success_resets_the_failure_count(
    manager_path: ScraperManager, sample_job_listing: Any
) -> None:
    """Only failures in a row stop MyCareersFuture."""
    fake = ScriptedFake(sample_job_listing, failures=[True, False, True, True, False])
    manager_path.scrapers = {JobSource.MYCAREERSFUTURE: fake}
    params = SearchParams(keywords=["a", "b", "c", "d", "e"], limit=50)
    rows = manager_path.search_all(params, sources=[JobSource.MYCAREERSFUTURE])
    searches = rows.metadata["searches"]
    assert fake.calls == 4
    assert searches[4].get("skip_reason")


def test_mcf_and_jsearch_run_side_by_side(
    manager_path: ScraperManager, sample_job_listing: Any
) -> None:
    """The two one-at-a-time sources do not wait for each other."""
    tracker = OverlapTracker()
    mcf = ScriptedFake(sample_job_listing, failures=[], tracker=tracker)
    jsearch = ScriptedFake(sample_job_listing, failures=[], tracker=tracker)
    manager_path.scrapers = {
        JobSource.MYCAREERSFUTURE: mcf,
        JobSource.JSEARCH: jsearch,
    }
    params = SearchParams(keywords=["a", "b", "c"], limit=30)
    manager_path.search_all(
        params, sources=[JobSource.MYCAREERSFUTURE, JobSource.JSEARCH]
    )
    assert mcf.calls == 3
    assert jsearch.calls == 3
    assert tracker.max_active == 2


def test_default_search_sources_excludes_linkedin_and_jobstreet(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LinkedIn and JobStreet are registered but not in the default run set."""
    monkeypatch.setenv("JOBSTREET_ENABLED", "true")
    monkeypatch.setenv("CAREERSATGOV_ENABLED", "true")
    defaults = {source.value for source in default_search_sources()}
    assert "jobstreet" not in defaults
    assert "linkedin" not in defaults
    assert {"jsearch", "careersatgov"} <= defaults
    assert JobSource.LINKEDIN in available_sources()


class CallLogFake:
    """Records each search call."""

    def __init__(self) -> None:
        """Create an empty call log."""
        self.calls: list[SearchParams] = []

    def search(self, params: SearchParams) -> JobListingCollection:
        """Record the params and return no listings."""
        self.calls.append(params)
        return JobListingCollection(listings=[])


def test_search_all_uses_default_sources_without_jobstreet(
    manager_path: ScraperManager,
) -> None:
    """A run with no sources list does not search JobStreet."""
    linkedin_fake = CallLogFake()
    jobstreet_fake = CallLogFake()
    manager_path.scrapers = {
        JobSource.LINKEDIN: linkedin_fake,
        JobSource.JOBSTREET: jobstreet_fake,
    }
    with patch(
        "src.scrapers.manager.default_search_sources",
        lambda: [JobSource.LINKEDIN],
    ):
        manager_path.search_all(
            SearchParams(keywords=["Python"], limit=10), sources=None
        )
    assert len(linkedin_fake.calls) == 1
    assert len(jobstreet_fake.calls) == 0


@pytest.fixture
def api_client() -> Any:
    """
    API client without the API key guard.

    Yields:
        A FastAPI test client.
    """
    app.dependency_overrides[verify_api_key] = lambda: None
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
    pipeline_runs.clear()


def test_pipeline_status_includes_source_health(api_client: TestClient) -> None:
    """GET /api/pipeline/status returns source_health from scrape metadata."""
    from datetime import datetime

    from src.pipeline.orchestrator import PipelineResult

    run_id = "run_source_health"
    now = datetime.now()
    result = PipelineResult(
        success=True,
        stages_completed=["scrape"],
        stage_results={
            "scrape": StageResult(
                stage_name="scrape",
                success=True,
                data=[],
                metadata={
                    "searches": [
                        {
                            "source": "linkedin",
                            "keyword": "Python",
                            "count": 0,
                            "error": "RuntimeError: HTTP 500",
                        }
                    ]
                },
                timestamp=now,
            )
        },
        start_time=now,
        end_time=now,
    )
    pipeline_runs[run_id] = {
        "run_id": run_id,
        "status": "completed",
        "result": result,
        "jobs_scraped": 0,
    }
    data = api_client.get(f"/api/pipeline/status/{run_id}").json()
    assert len(data["source_health"]) == 1
    row = data["source_health"][0]
    assert row["source"] == "linkedin"
    assert row["failed"] == 1
    assert row["first_error"]


def test_get_sources_marks_linkedin_and_jobstreet_not_default(
    api_client: TestClient,
) -> None:
    """LinkedIn and JobStreet are listed, but the website does not select them."""
    with patch.dict("os.environ", {"JOBSTREET_ENABLED": "true"}, clear=False):
        data = api_client.get("/api/jobs/sources").json()
    options = {row["id"]: row["default"] for row in data["sources"]}
    assert "jobstreet" in options
    assert options["jobstreet"] is False
    assert options.get("linkedin") is False
