"""
Tests for the JSearch scraper with a fake HTTP session (no RapidAPI calls).
"""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from src.scrapers.base import SearchParams
from src.scrapers.jsearch_scraper import JSEARCH_API_BASE, JSearchScraper

_JOB: Dict[str, Any] = {
    "job_id": "abc123",
    "job_title": "Software Engineer",
    "employer_name": "Tencent",
    "job_apply_link": "https://example.test/jobs/abc123",
    "job_description": "Build payment systems.",
    "job_city": None,
    "job_country": "SG",
    "job_is_remote": False,
    "job_employment_type": "Full-time",
}


class FakeResponse:
    """A minimal ``requests`` response."""

    def __init__(self, body: Dict[str, Any], status_code: int = 200) -> None:
        """
        Store the body and status.

        Args:
            body: JSON body to return.
            status_code: HTTP status code.
        """
        self._body = body
        self.status_code = status_code
        self.text = str(body)

    def raise_for_status(self) -> None:
        """Do nothing for the 200 answers used here."""

    def json(self) -> Dict[str, Any]:
        """Return the JSON body."""
        return self._body


class FakeSession:
    """Records GET calls and returns one fixed response."""

    def __init__(self, body: Dict[str, Any]) -> None:
        """
        Store the response body.

        Args:
            body: JSON body every call returns.
        """
        self._body = body
        self.urls: List[str] = []

    def get(self, url: str, **_: Any) -> FakeResponse:
        """Record the URL and answer with the fixed body."""
        self.urls.append(url)
        return FakeResponse(self._body)


@pytest.fixture
def scraper(monkeypatch: pytest.MonkeyPatch) -> JSearchScraper:
    """A JSearch scraper with a test key."""
    monkeypatch.setenv("RAPIDAPI_KEY", "test-key")
    return JSearchScraper()


def test_search_calls_search_v2(scraper: JSearchScraper) -> None:
    """JSearch moved its search endpoint to ``/search-v2``."""
    session = FakeSession({"status": "OK", "data": {"jobs": [], "cursor": "x"}})
    scraper._session = session  # type: ignore[assignment]
    scraper.search(SearchParams(keywords=["Software Engineer"], location="Singapore"))
    assert session.urls == [f"{JSEARCH_API_BASE}/search-v2"]


def test_search_reads_jobs_under_data_jobs(scraper: JSearchScraper) -> None:
    """The v2 answer holds the jobs in ``data.jobs``."""
    session = FakeSession({"status": "OK", "data": {"jobs": [_JOB], "cursor": "x"}})
    scraper._session = session  # type: ignore[assignment]
    result = scraper.search(SearchParams(keywords=["Software Engineer"], limit=5))
    assert [job.title for job in result.listings] == ["Software Engineer"]
    assert result.metadata["total_results"] == 1


def test_search_still_reads_a_plain_job_list(scraper: JSearchScraper) -> None:
    """An answer with a list in ``data`` (the old shape) still parses."""
    session = FakeSession({"status": "OK", "data": [_JOB]})
    scraper._session = session  # type: ignore[assignment]
    result = scraper.search(SearchParams(keywords=["Software Engineer"], limit=5))
    assert len(result.listings) == 1
