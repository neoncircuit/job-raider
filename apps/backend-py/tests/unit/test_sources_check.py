"""
Tests for scripts/sources_check.py with fake scrapers.
"""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts import sources_check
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


def test_main_loads_backend_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The check reads the backend ``.env``, as the API service does."""
    env_file = tmp_path / ".env"
    env_file.write_text("SOURCES_CHECK_TEST_KEY=from-file\n", encoding="utf-8")
    monkeypatch.delenv("SOURCES_CHECK_TEST_KEY", raising=False)
    seen: dict[str, str | None] = {}

    def fake_run_checks(**_: object) -> list[str]:
        seen["key"] = os.environ.get("SOURCES_CHECK_TEST_KEY")
        return []

    monkeypatch.setattr("scripts.sources_check.ENV_FILE", env_file)
    monkeypatch.setattr("scripts.sources_check.run_checks", fake_run_checks)
    try:
        assert sources_check.main([]) == 0
    finally:
        os.environ.pop("SOURCES_CHECK_TEST_KEY", None)
    assert seen["key"] == "from-file"


def test_main_keeps_values_already_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A value set in the shell wins over the ``.env`` file."""
    env_file = tmp_path / ".env"
    env_file.write_text("SOURCES_CHECK_TEST_KEY=from-file\n", encoding="utf-8")
    monkeypatch.setenv("SOURCES_CHECK_TEST_KEY", "from-shell")
    seen: dict[str, str | None] = {}

    def fake_run_checks(**_: object) -> list[str]:
        seen["key"] = os.environ.get("SOURCES_CHECK_TEST_KEY")
        return []

    monkeypatch.setattr("scripts.sources_check.ENV_FILE", env_file)
    monkeypatch.setattr("scripts.sources_check.run_checks", fake_run_checks)
    assert sources_check.main([]) == 0
    assert seen["key"] == "from-shell"
