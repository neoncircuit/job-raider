"""
Tests for scrape source health aggregation and scraper-manager behaviour.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any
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
from src.scrapers.manager import ScraperManager, default_search_sources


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


def test_default_search_sources_excludes_jobstreet(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D1: JobStreet is registered but not in the default run set."""
    monkeypatch.setenv("JOBSTREET_ENABLED", "true")
    monkeypatch.setenv("CAREERSATGOV_ENABLED", "true")
    defaults = {source.value for source in default_search_sources()}
    assert "jobstreet" not in defaults
    assert "linkedin" in defaults
    assert "careersatgov" in defaults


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


def test_get_sources_marks_jobstreet_not_default(api_client: TestClient) -> None:
    """JobStreet is listed but default is false when enabled."""
    with patch.dict("os.environ", {"JOBSTREET_ENABLED": "true"}, clear=False):
        data = api_client.get("/api/jobs/sources").json()
    options = {row["id"]: row["default"] for row in data["sources"]}
    assert "jobstreet" in options
    assert options["jobstreet"] is False
    assert options.get("linkedin") is True
