"""
Tests for scripts/sources_check.py with fake scrapers.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from scripts.sources_check import run_checks
from src.models.job_listing import JobListingCollection, JobSource
from src.scrapers.base import SearchParams
from src.scrapers.manager import ScraperManager


class OkFake:
    """Returns two listings."""

    def search(self, params: SearchParams) -> JobListingCollection:
        """Ignore params and return a fixed count."""
        del params
        return JobListingCollection(
            listings=[],
            total_count=2,
        )


class FailFake:
    """Raises with an HTTP-style error."""

    def search(self, params: SearchParams) -> JobListingCollection:
        """Simulate a blocked response."""
        del params
        raise RuntimeError("ScrapingException: HTTP 403 forbidden")


def test_sources_check_prints_ok_and_error_lines(tmp_path: Path) -> None:
    """Each source gets one line; failures use a short error."""
    manager = ScraperManager(output_dir=str(tmp_path / "out"))
    manager.scrapers = {
        JobSource.LINKEDIN: OkFake(),
        JobSource.JSEARCH: FailFake(),
    }

    def factory() -> ScraperManager:
        return manager

    with patch(
        "scripts.sources_check.available_sources",
        lambda: [JobSource.LINKEDIN, JobSource.JSEARCH],
    ):
        lines = run_checks(manager_factory=factory)
    assert any("LinkedIn: OK" in line for line in lines)
    assert any("JSearch: HTTP 403" in line for line in lines)
    assert any("JSearch line uses 1 call" in line for line in lines)
