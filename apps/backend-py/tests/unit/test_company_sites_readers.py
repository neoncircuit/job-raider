"""
Unit tests for company-site ATS board readers (step 1).

Uses recorded JSON fixtures only; no network.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from src.models.job_listing import JobSource, WorkMode
from src.scrapers.company_sites import AtsProvider, read_board
from src.scrapers.company_sites.types import FetchFn

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "company_sites"


def _load(name: str) -> str:
    """Read a fixture file as UTF-8 text."""
    return (FIXTURES / name).read_text(encoding="utf-8")


def _map_fetch(responses: dict[str, tuple[int, str]]) -> FetchFn:
    """
    Build a fetch function that serves canned replies by exact URL.

    Args:
        responses: URL to (status, body).

    Returns:
        Injected fetch for readers.
    """

    def fetch(url: str) -> tuple[int, str]:
        if url in responses:
            return responses[url]
        return 404, ""

    return fetch


class TestGreenhouseReader:
    """Greenhouse Job Board API."""

    URL = "https://boards-api.greenhouse.io/v1/boards/demo/jobs?content=true"

    def test_maps_jobs_from_fixture(self) -> None:
        """Happy path maps titles, ids, and metadata."""
        body = _load("greenhouse_jobs.json")
        result = read_board(
            AtsProvider.GREENHOUSE,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.error is None
        assert len(result.listings) == 2
        first = result.listings[0]
        assert first.title == "Backend Engineer"
        assert first.company == "Demo Co"
        assert first.source == JobSource.COMPANY_SITE
        assert first.location == "Singapore"
        assert first.job_id.startswith("cs-greenhouse-demo-")
        assert first.metadata["ats_provider"] == "greenhouse"
        assert first.description is not None
        assert "reliable services" in first.description

    @pytest.mark.parametrize(
        "status,body,expected_substr",
        [
            (404, "", "HTTP 404"),
            (200, "", "empty response body"),
            (200, "not json", "response is not JSON"),
            (200, "{}", "missing jobs array"),
            (200, '{"jobs": "nope"}', "jobs is not a list"),
        ],
    )
    def test_malformed_reply_rule_r2(
        self, status: int, body: str, expected_substr: str
    ) -> None:
        """Malformed or empty replies yield zero jobs and an error."""
        result = read_board(
            AtsProvider.GREENHOUSE,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (status, body)}),
        )
        assert result.listings == []
        assert result.error is not None
        assert expected_substr in result.error


class TestLeverReader:
    """Lever postings API."""

    URL = "https://api.lever.co/v0/postings/demo?mode=json&limit=100&skip=0"

    def test_maps_postings(self) -> None:
        """Maps Lever fields and remote workplace type."""
        body = _load("lever_postings.json")
        result = read_board(
            AtsProvider.LEVER,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.error is None
        assert len(result.listings) == 2
        assert result.listings[0].work_mode == WorkMode.ON_SITE
        assert result.listings[1].is_remote is True
        assert result.listings[1].work_mode == WorkMode.REMOTE

    def test_includes_lists_and_additional_in_description(self) -> None:
        """List reply text includes responsibilities and additional sections."""
        body = _load("lever_postings.json")
        result = read_board(
            AtsProvider.LEVER,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        description = result.listings[0].description or ""
        assert "Ship features for our platform." in description
        assert "Build APIs and platform services." in description
        assert "We offer flexible hours." in description

    @pytest.mark.parametrize(
        "status,body,expected_substr",
        [
            (500, "error", "HTTP 500"),
            (200, "[]", ""),
            (200, "{}", "expected JSON array"),
            (200, "", "empty response body"),
        ],
    )
    def test_malformed_reply_rule_r2(
        self, status: int, body: str, expected_substr: str
    ) -> None:
        """Empty array is valid (zero jobs); bad shapes record errors."""
        result = read_board(
            AtsProvider.LEVER,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (status, body)}),
        )
        if expected_substr:
            assert result.listings == []
            assert result.error is not None
            assert expected_substr in result.error
        else:
            assert result.listings == []
            assert result.error is None


class TestAshbyReader:
    """Ashby public job board API."""

    URL = "https://api.ashbyhq.com/posting-api/job-board/demo"

    def test_skips_unlisted_jobs(self) -> None:
        """Only listed jobs map to listings."""
        body = _load("ashby_jobs.json")
        result = read_board(
            AtsProvider.ASHBY,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.error is None
        assert len(result.listings) == 1
        assert result.listings[0].title == "Data Analyst"

    @pytest.mark.parametrize(
        "body,expected_substr",
        [
            ("", "empty response body"),
            ("{", "response is not JSON"),
            ('{"jobs": null}', "missing jobs array"),
        ],
    )
    def test_malformed_reply_rule_r2(self, body: str, expected_substr: str) -> None:
        """Bad payloads never crash the reader."""
        result = read_board(
            AtsProvider.ASHBY,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.listings == []
        assert result.error is not None
        assert expected_substr in result.error


class TestSmartRecruitersReader:
    """SmartRecruiters posting list API."""

    URL = (
        "https://api.smartrecruiters.com/v1/companies/demo/postings"
        "?limit=100&offset=0"
    )

    def test_maps_page(self) -> None:
        """Maps company name, location, and apply URL."""
        body = _load("smartrecruiters_postings.json")
        result = read_board(
            AtsProvider.SMARTRECRUITERS,
            "demo",
            company="Fallback Name",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.error is None
        assert len(result.listings) == 2
        assert result.listings[0].company == "Demo Corp"
        assert "smartrecruiters.com" in str(result.listings[0].source_url or "")

    @pytest.mark.parametrize(
        "body,expected_substr",
        [
            ("{}", "missing content array"),
            ('{"content": "x"}', "content is not a list"),
            ("", "empty response body"),
        ],
    )
    def test_malformed_reply_rule_r2(self, body: str, expected_substr: str) -> None:
        """Malformed page JSON records an error."""
        result = read_board(
            AtsProvider.SMARTRECRUITERS,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.listings == []
        assert result.error is not None
        assert expected_substr in result.error


class TestWorkableReader:
    """Workable widget account API."""

    URL = "https://apply.workable.com/api/v1/widget/accounts/demo?details=true"

    def test_maps_widget_jobs(self) -> None:
        """Maps shortcode ids and HTML descriptions."""
        body = _load("workable_jobs.json")
        result = read_board(
            AtsProvider.WORKABLE,
            "demo",
            company="",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.error is None
        assert len(result.listings) == 2
        assert result.listings[0].company == "Demo Workable"
        assert result.listings[0].job_id.endswith("MOBILE123")
        assert result.listings[1].is_remote is True

    @pytest.mark.parametrize(
        "body,expected_substr",
        [
            ("{}", "missing jobs array"),
            ('{"jobs": {}}', "jobs is not a list"),
            ("[]", "expected JSON object"),
        ],
    )
    def test_malformed_reply_rule_r2(self, body: str, expected_substr: str) -> None:
        """Invalid widget JSON is surfaced without raising."""
        result = read_board(
            AtsProvider.WORKABLE,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.listings == []
        assert result.error is not None
        assert expected_substr in result.error


class TestBoardSlugValidation:
    """Slug is checked before any HTTP call."""

    @pytest.mark.parametrize("slug", ["acme?x=1", "../x"])
    def test_invalid_slug_refused_without_fetch(self, slug: str) -> None:
        """Invalid slugs return an error and never call fetch."""

        def must_not_fetch(_url: str) -> tuple[int, str]:
            raise AssertionError("fetch must not run for invalid slug")

        result = read_board(
            AtsProvider.GREENHOUSE,
            slug,
            company="Demo Co",
            fetch=must_not_fetch,
        )
        assert result.listings == []
        assert result.error is not None
        assert "slug" in result.error.lower()


class TestInvalidRowSkips:
    """One bad row must not fail the whole board."""

    URL = "https://api.lever.co/v0/postings/demo?mode=json&limit=100&skip=0"

    def test_invalid_url_row_skipped_with_count(self) -> None:
        """Lever keeps the good row and records skipped_rows."""
        body = _load("lever_one_bad_url.json")
        result = read_board(
            AtsProvider.LEVER,
            "demo",
            company="Demo Co",
            fetch=_map_fetch({self.URL: (200, body)}),
        )
        assert result.error is None
        assert len(result.listings) == 1
        assert result.listings[0].title == "Software Engineer"
        assert result.skipped_rows == 1


def _lever_posting(i: int, page: int) -> dict[str, object]:
    """Build one minimal Lever posting dict for pagination tests."""
    return {
        "id": f"page{page}-row{i}",
        "text": f"Role {page}-{i}",
        "hostedUrl": f"https://jobs.lever.co/demo/p{page}-r{i}",
        "createdAt": 1735689600000,
    }


def _smartrecruiters_page(offset: int) -> str:
    """Build one full SmartRecruiters page JSON (100 rows)."""
    content = [
        {
            "id": f"SR-{offset}-{i}",
            "name": f"Role {offset}-{i}",
            "company": {"name": "Demo Corp"},
            "location": {"fullLocation": "Singapore", "remote": False},
            "releasedDate": "2026-01-08T00:00:00.000Z",
        }
        for i in range(100)
    ]
    return json.dumps(
        {
            "totalFound": 50000,
            "offset": offset,
            "limit": 100,
            "content": content,
        }
    )


class TestPaginationCap:
    """Lever and SmartRecruiters stop after about 20 full pages."""

    def test_lever_stops_at_twenty_full_pages(self) -> None:
        """After 20 pages of 100 rows, keep listings and record pagination error."""
        calls: list[str] = []

        def fetch(url: str) -> tuple[int, str]:
            calls.append(url)
            match = re.search(r"skip=(\d+)", url)
            assert match is not None
            skip = int(match.group(1))
            page = skip // 100
            rows = [_lever_posting(i, page) for i in range(100)]
            return 200, json.dumps(rows)

        result = read_board(
            AtsProvider.LEVER,
            "demo",
            company="Demo Co",
            fetch=fetch,
        )
        assert len(calls) == 20
        assert len(result.listings) == 2000
        assert result.error is not None
        assert "pagination" in result.error.lower()

    def test_smartrecruiters_stops_at_twenty_full_pages(self) -> None:
        """SmartRecruiters keeps 2000 rows and records cap after 20 requests."""
        calls: list[str] = []

        def fetch(url: str) -> tuple[int, str]:
            calls.append(url)
            match = re.search(r"offset=(\d+)", url)
            assert match is not None
            offset = int(match.group(1))
            return 200, _smartrecruiters_page(offset)

        result = read_board(
            AtsProvider.SMARTRECRUITERS,
            "demo",
            company="Demo Co",
            fetch=fetch,
        )
        assert len(calls) == 20
        assert len(result.listings) == 2000
        assert result.error is not None
        assert "pagination" in result.error.lower()


def test_fetch_exception_rule_r2() -> None:
    """Network-layer exceptions become recorded errors."""

    def boom(_url: str) -> tuple[int, str]:
        raise OSError("connection refused")

    result = read_board(
        AtsProvider.GREENHOUSE,
        "demo",
        company="Demo Co",
        fetch=boom,
    )
    assert result.listings == []
    assert result.error is not None
    assert "fetch failed" in result.error
