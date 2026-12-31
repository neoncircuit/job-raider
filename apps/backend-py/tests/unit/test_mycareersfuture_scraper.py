"""
Unit tests for MyCareersFuture public JSON adapter.

Author: Job Raider
Date: 2026-08-14
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.models.job_listing import ExperienceLevel, JobSource, JobType, WorkMode
from src.scrapers.base import ScrapingException, SearchParams
from src.scrapers.mycareersfuture_scraper import (
    MAX_RESULTS,
    MyCareersFutureScraper,
    mcf_enabled,
)
from src.utils.location_normalizer import location_matches
from src.utils.source_geography import listing_matches_requested_locations

FIXTURE_PATH = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "mycareersfuture"
    / "search_page.json"
)


def _fixture() -> Dict[str, Any]:
    """Load the capped MCF search fixture."""
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


class TestMcfEnabled:
    """Kill switch via MCF_ENABLED."""

    def test_default_enabled(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Missing env defaults to enabled."""
        monkeypatch.delenv("MCF_ENABLED", raising=False)
        assert mcf_enabled() is True

    @pytest.mark.parametrize("value", ["0", "false", "FALSE", "no", "off"])
    def test_falsey_disables(self, monkeypatch: pytest.MonkeyPatch, value: str) -> None:
        """Common falsey strings disable the adapter."""
        monkeypatch.setenv("MCF_ENABLED", value)
        assert mcf_enabled() is False


class TestParseJob:
    """JSON fixture maps to JobListing fields used by catalog lifecycle."""

    def test_maps_core_fields_and_deadline(self) -> None:
        """Title, company, salary, skills, dates, and stable job_id map."""
        scraper = MyCareersFutureScraper(rate_limit=0)
        raw = _fixture()["results"][0]
        job = scraper._parse_job(raw)

        assert job.job_id == "mcf-aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        assert job.source == JobSource.MYCAREERSFUTURE.value
        assert job.title == "Software Engineer"
        assert job.company == "Example Pte Ltd"
        assert job.location == "Central, Singapore"
        assert job.work_mode == WorkMode.HYBRID.value
        assert job.job_type == JobType.FULL_TIME.value
        assert job.experience_level == ExperienceLevel.MID.value
        assert job.salary_range is not None
        assert job.salary_range.min_amount == 5000
        assert job.salary_range.max_amount == 8000
        assert job.salary_range.currency == "SGD"
        assert job.salary_range.period == "monthly"
        assert [s.name for s in job.skills] == ["Python", "Docker"]
        assert job.skills[0].is_required is True
        assert job.application_deadline is not None
        assert job.application_deadline.isoformat().startswith("2026-09-01")
        assert job.posted_date is not None
        assert "mycareersfuture.gov.sg" in str(job.source_url or "")
        assert job.metadata["mcf_uuid"] == raw["uuid"]
        assert job.description is not None
        assert "Build APIs with Python and Docker." in job.description
        assert "Degree in Computer Science." in job.description
        assert "## Requirements" in job.description

    def test_compact_html_description_keeps_paragraphs(self) -> None:
        """MCF compact HTML becomes readable paragraphs, not one blob."""
        scraper = MyCareersFutureScraper(rate_limit=0)
        job = scraper._parse_job(
            {
                "uuid": "dddddddd-eeee-ffff-aaaa-bbbbbbbbbbbb",
                "title": "AI Engineer",
                "postedCompany": {"name": "Acme"},
                "description": (
                    "<p><strong>Role Summary</strong></p>"
                    "<p>We are seeking an AI Engineer.</p>"
                    "<p><strong>Responsibilities:</strong></p>"
                    "<ul><li>Build agents</li><li>Ship to production</li></ul>"
                ),
                "metadata": {},
            }
        )
        assert "Role SummaryWe are" not in (job.description or "")
        assert "## Role Summary" in (job.description or "")
        assert "We are seeking an AI Engineer." in (job.description or "")
        assert "- Build agents" in (job.description or "")
        assert "\n" in (job.description or "")

    @pytest.mark.parametrize(
        "company, metadata, expected",
        [
            ({"ssicCode2020": "78104", "ssicCode": None}, {}, True),
            ({"ssicCode2020": None, "ssicCode": "78300"}, {}, True),
            ({"ssicCode2020": "62011"}, {"isPostedOnBehalf": True}, True),
            ({"ssicCode2020": "62011"}, {"isPostedOnBehalf": False}, False),
            ({}, {}, False),
        ],
    )
    def test_marks_recruitment_agencies(
        self, company: Dict[str, Any], metadata: Dict[str, Any], expected: bool
    ) -> None:
        """Industry group 78, or a post on behalf of a company, is an agency."""
        job = MyCareersFutureScraper()._parse_job(
            {
                "uuid": "a" * 32,
                "title": "Data Engineer",
                "postedCompany": {"name": "Acme", **company},
                "metadata": metadata,
            }
        )
        assert job.metadata["mcf_agency"] is expected

    def test_missing_uuid_raises(self) -> None:
        """Rows without uuid are rejected."""
        scraper = MyCareersFutureScraper(rate_limit=0)
        with pytest.raises(ValueError, match="uuid"):
            scraper._parse_job({"title": "No Id"})

    def test_builds_public_url_when_metadata_missing(self) -> None:
        """Fallback URL uses public MCF job path + uuid."""
        scraper = MyCareersFutureScraper(rate_limit=0)
        job = scraper._parse_job(
            {
                "uuid": "zzzzzzzz-zzzz-zzzz-zzzz-zzzzzzzzzzzz",
                "title": "Data Analyst!",
                "postedCompany": {"name": "Acme"},
                "metadata": {},
            }
        )
        assert str(job.source_url).endswith(
            "/job/data-analyst/zzzzzzzz-zzzz-zzzz-zzzz-zzzzzzzzzzzz"
        )
        assert job.job_type == JobType.FULL_TIME.value
        assert job.experience_level == ExperienceLevel.NOT_SPECIFIED.value

    def test_district_and_islandwide_match_singapore_filter(self) -> None:
        """MCF district names must survive the default Singapore post-filter."""
        scraper = MyCareersFutureScraper(rate_limit=0)
        district = scraper._parse_job(
            {
                "uuid": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                "title": "AI Engineer",
                "postedCompany": {"name": "Acme"},
                "address": {
                    "isOverseas": False,
                    "districts": [{"location": "D07 Middle Road, Golden Mile"}],
                },
                "metadata": {},
            }
        )
        islandwide = scraper._parse_job(
            {
                "uuid": "bbbbbbbb-cccc-dddd-eeee-ffffffffffff",
                "title": "AI Engineer",
                "postedCompany": {"name": "Acme"},
                "address": {
                    "isOverseas": False,
                    "districts": [{"location": "Islandwide"}],
                },
                "metadata": {},
            }
        )
        overseas = scraper._parse_job(
            {
                "uuid": "cccccccc-dddd-eeee-ffff-111111111111",
                "title": "AI Engineer",
                "postedCompany": {"name": "Acme"},
                "address": {"isOverseas": True, "overseasCountry": "Malaysia"},
                "metadata": {},
            }
        )
        assert location_matches("Singapore", district.location)
        assert location_matches("Singapore", islandwide.location)
        assert not location_matches("Singapore", overseas.location)
        assert listing_matches_requested_locations(district, ["Singapore"])
        assert listing_matches_requested_locations(islandwide, ["SG"])
        assert listing_matches_requested_locations(islandwide, ["Remote"]) is False
        assert not listing_matches_requested_locations(overseas, ["Singapore"])
        assert listing_matches_requested_locations(overseas, ["Malaysia"])
        assert not listing_matches_requested_locations(district, ["New York"])
        assert overseas.metadata["sg_board_overseas"] is True
        assert district.metadata["sg_board_overseas"] is False


class TestSearchCaps:
    """Hard page/result caps and HTTP error paths."""

    def test_search_uses_fixture_and_respects_limit(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Search maps fixture rows and never exceeds request limit."""
        monkeypatch.setenv("MCF_ENABLED", "true")
        scraper = MyCareersFutureScraper(rate_limit=0)
        payload = _fixture()

        with patch.object(scraper, "_fetch_page", return_value=payload) as fetch:
            collection = scraper.search(SearchParams(keywords=["software"], limit=1))

        assert len(collection.listings) == 1
        assert collection.listings[0].source == JobSource.MYCAREERSFUTURE.value
        fetch.assert_called()
        assert collection.metadata["pages_fetched"] == 1

    def test_search_disabled_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Disabled adapter refuses to call the network."""
        monkeypatch.setenv("MCF_ENABLED", "0")
        scraper = MyCareersFutureScraper(rate_limit=0)
        with pytest.raises(ScrapingException, match="disabled"):
            scraper.search(SearchParams(keywords=["software"]))

    def test_search_skips_non_singapore_location(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """US/UK searches do not call the MCF API."""
        monkeypatch.setenv("MCF_ENABLED", "true")
        scraper = MyCareersFutureScraper(rate_limit=0)
        with patch.object(scraper, "_fetch_page") as fetch:
            collection = scraper.search(
                SearchParams(keywords=["AI", "Engineer"], location="New York")
            )
        fetch.assert_not_called()
        assert collection.listings == []
        assert collection.metadata.get("skipped") is True

    def test_max_results_constant(self) -> None:
        """Hard cap stays conservative for personal-use tooling."""
        assert MAX_RESULTS <= 60

    def test_http_error_becomes_scraping_exception(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """HTTP failures surface as ScrapingException."""
        monkeypatch.setenv("MCF_ENABLED", "true")
        scraper = MyCareersFutureScraper(rate_limit=0)
        response = MagicMock()
        response.raise_for_status.side_effect = Exception("boom")
        # Simulate requests HTTPError path via _fetch_page raising ScrapingException
        with patch.object(
            scraper,
            "_fetch_page",
            side_effect=ScrapingException("MyCareersFuture API returned HTTP 429"),
        ):
            with pytest.raises(ScrapingException, match="429"):
                scraper.search(SearchParams(keywords=["software"]))


class TestFetchPageRetry:
    """504 and time-out errors retry with back-off."""

    def test_retries_504_then_succeeds(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A 504 is retried at most twice before success."""
        scraper = MyCareersFutureScraper(rate_limit=0)
        calls = 0

        def fake_once(**kwargs: object) -> Dict[str, Any]:
            nonlocal calls
            del kwargs
            calls += 1
            if calls < 3:
                raise ScrapingException(
                    "MyCareersFuture API returned HTTP 504: timeout"
                )
            return {"results": []}

        monkeypatch.setattr(scraper, "_fetch_page_once", fake_once)
        monkeypatch.setattr(scraper, "_rate_limit_wait", lambda: None)
        payload = scraper._fetch_page(query="software", page=0, page_size=20)
        assert payload["results"] == []
        assert calls == 3


class TestManagerRegistration:
    """ScraperManager registers MCF only when enabled."""

    def test_registered_when_enabled(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Enabled env includes mycareersfuture in scrapers map."""
        monkeypatch.setenv("MCF_ENABLED", "true")
        from src.scrapers.manager import ScraperManager

        manager = ScraperManager(output_dir=str(tmp_path))
        assert JobSource.MYCAREERSFUTURE in manager.scrapers

    def test_omitted_when_disabled(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """Kill switch removes MCF from available sources."""
        monkeypatch.setenv("MCF_ENABLED", "0")
        from src.scrapers.manager import ScraperManager

        manager = ScraperManager(output_dir=str(tmp_path))
        assert JobSource.MYCAREERSFUTURE not in manager.scrapers
        assert JobSource.LINKEDIN in manager.scrapers
        assert JobSource.JSEARCH in manager.scrapers


def _summary(uuid: str, title: str) -> Dict[str, Any]:
    """A ``POST /v2/search`` row: the fields of a job without its description."""
    row = {k: v for k, v in _fixture()["results"][0].items() if k != "description"}
    return {**row, "uuid": uuid, "title": title}


class FastSearchSession:
    """Fake session: POST /v2/search gives summaries, GET /v2/jobs/{id} details."""

    def __init__(self, rows: List[Dict[str, Any]], missing: tuple = ()) -> None:
        """
        Store the search rows and the ids that have no detail page.

        Args:
            rows: Summary rows that every search returns.
            missing: Job ids whose detail GET answers 404.
        """
        self.rows = rows
        self.missing = set(missing)
        self.posts: List[Dict[str, Any]] = []
        self.detail_ids: List[str] = []

    def post(self, url: str, **kwargs: Any) -> MagicMock:
        """Record the search call and answer with the summary rows."""
        self.posts.append({"url": url, **kwargs})
        response = MagicMock(status_code=200)
        response.json.return_value = {"total": len(self.rows), "results": self.rows}
        return response

    def get(self, url: str, **_: Any) -> MagicMock:
        """Answer a detail call with the full job, or 404."""
        uuid = url.rsplit("/", 1)[-1]
        self.detail_ids.append(uuid)
        response = MagicMock(status_code=404 if uuid in self.missing else 200)
        full = {
            **_fixture()["results"][0],
            "uuid": uuid,
            "description": f"<p>About {uuid}</p>",
        }
        response.json.return_value = full
        return response


class TestFastSearch:
    """MCF search uses the fast POST /v2/search and fills descriptions."""

    @pytest.fixture
    def scraper(self, monkeypatch: pytest.MonkeyPatch) -> MyCareersFutureScraper:
        """An enabled scraper with no waits."""
        monkeypatch.setenv("MCF_ENABLED", "true")
        return MyCareersFutureScraper(rate_limit=0)

    def test_search_posts_to_v2_search(self, scraper: MyCareersFutureScraper) -> None:
        """The search goes to POST /v2/search with the query in the body."""
        session = FastSearchSession([])
        scraper._session = session  # type: ignore[assignment]
        scraper.search(SearchParams(keywords=["AI Engineer"]))
        assert session.posts[0]["url"].endswith("/v2/search")
        assert session.posts[0]["json"]["search"] == "AI Engineer"
        assert session.posts[0]["params"]["page"] == 0

    def test_descriptions_come_from_the_detail_page(
        self, scraper: MyCareersFutureScraper
    ) -> None:
        """Each result without a description gets one from GET /v2/jobs/{id}."""
        session = FastSearchSession([_summary("a1", "AI Engineer")])
        scraper._session = session  # type: ignore[assignment]
        result = scraper.search(SearchParams(keywords=["AI Engineer"]))
        assert session.detail_ids == ["a1"]
        assert "About a1" in result.listings[0].description

    def test_a_job_is_fetched_once_across_keywords(
        self, scraper: MyCareersFutureScraper
    ) -> None:
        """Two keywords that find one job make one detail call."""
        session = FastSearchSession([_summary("a1", "AI Engineer")])
        scraper._session = session  # type: ignore[assignment]
        scraper.search(SearchParams(keywords=["AI Engineer"]))
        scraper.search(SearchParams(keywords=["LLM Engineer"]))
        assert session.detail_ids == ["a1"]

    def test_job_without_detail_page_keeps_its_summary(
        self, scraper: MyCareersFutureScraper
    ) -> None:
        """A failed detail call keeps the job with the search fields."""
        session = FastSearchSession([_summary("a1", "AI Engineer")], missing=("a1",))
        scraper._session = session  # type: ignore[assignment]
        result = scraper.search(SearchParams(keywords=["AI Engineer"]))
        assert [job.title for job in result.listings] == ["AI Engineer"]

    def test_results_are_capped_at_one_page(
        self, scraper: MyCareersFutureScraper
    ) -> None:
        """At most 20 results (one page) for each keyword, so details stay bounded."""
        rows = [_summary(f"j{i}", f"Engineer {i}") for i in range(25)]
        session = FastSearchSession(rows)
        scraper._session = session  # type: ignore[assignment]
        result = scraper.search(SearchParams(keywords=["Engineer"], limit=50))
        assert len(result.listings) == 20
        assert len(session.posts) == 1
        assert len(session.detail_ids) == 20

    def test_503_query_timeout_is_retried(self) -> None:
        """A 503 database time-out is retried like a 504."""
        message = 'MyCareersFuture API returned HTTP 503: {"name":"QueryTimeoutError"}'
        assert MyCareersFutureScraper._mcf_page_error_retryable(message)


def test_requests_are_spaced_by_the_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second request in a row waits; the base class alone never did."""
    scraper = MyCareersFutureScraper(rate_limit=1.0)
    sleeps: List[float] = []
    monkeypatch.setattr(
        "src.scrapers.base.time.sleep", lambda seconds: sleeps.append(seconds)
    )
    scraper._rate_limit_wait()
    scraper._rate_limit_wait()
    assert len(sleeps) == 1
    assert sleeps[0] > 0.5


class TestEntryLevelSearch:
    """The extra search for "Fresh/entry level" jobs."""

    @staticmethod
    def _scraper(
        monkeypatch: pytest.MonkeyPatch, *, entry_fails: bool = False
    ) -> tuple[MyCareersFutureScraper, List[Dict[str, Any]]]:
        """
        Build a scraper with a stub for the search call.

        Args:
            monkeypatch: The pytest patch helper.
            entry_fails: Whether the entry-level search raises an error.

        Returns:
            The scraper and the list that records each request body.
        """
        scraper = MyCareersFutureScraper(rate_limit=0)
        bodies: List[Dict[str, Any]] = []

        def post(_url: str, **kwargs: Any) -> MagicMock:
            """Return two usual rows, or 30 entry-level rows on two pages."""
            body, page = kwargs["json"], kwargs["params"]["page"]
            bodies.append(body)
            entry = "positionLevels" in body
            if entry and entry_fails:
                raise requests.exceptions.ConnectionError("down")
            names = [f"e{n}" for n in range(30)] if entry else ["u0", "e0"]
            size = kwargs["params"]["limit"]
            rows = [
                {"uuid": name, "title": "Developer", "description": "Text"}
                for name in names[page * size : (page + 1) * size]
            ]
            response = MagicMock()
            response.json.return_value = {"results": rows, "total": len(names)}
            return response

        monkeypatch.setattr(scraper._session, "post", post)
        return scraper, bodies

    def test_entry_level_jobs_are_added_once(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Both entry-level pages are read, and a job in both searches is kept once."""
        scraper, bodies = self._scraper(monkeypatch)
        found = scraper.search(
            SearchParams(keywords=["Developer"], limit=17, include_entry_level=True)
        )
        assert len(found.listings) == 31
        assert len({job.job_id for job in found.listings}) == 31
        assert bodies[1] == {
            "search": "Developer",
            "positionLevels": ["Fresh/entry level"],
        }

    def test_the_usual_search_does_not_ask_for_a_level(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Without the option there is one request and no level filter."""
        scraper, bodies = self._scraper(monkeypatch)
        found = scraper.search(SearchParams(keywords=["Developer"], limit=17))
        assert len(found.listings) == 2
        assert bodies == [{"search": "Developer"}]

    def test_a_failed_entry_level_search_keeps_the_usual_jobs(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """An error keeps the first jobs, and the run does not try the extra search again."""
        monkeypatch.setattr(
            "src.scrapers.mycareersfuture_scraper.time.sleep", MagicMock()
        )
        scraper, bodies = self._scraper(monkeypatch, entry_fails=True)
        params = SearchParams(
            keywords=["Developer"], limit=17, include_entry_level=True
        )
        assert len(scraper.search(params).listings) == 2
        first_run = len(bodies)
        assert len(scraper.search(params).listings) == 2
        assert len(bodies) == first_run + 1
