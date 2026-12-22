"""
Tests for LinkedIn pacing and for searches that LinkedIn refuses.

No network: the browser and the HTTP calls are fakes.
"""

from pathlib import Path
from types import SimpleNamespace
from typing import Any, List

import pytest

from src.models.job_listing import JobListing, JobListingCollection, JobSource
from src.pipeline.shortlist import enrich_shortlist_payload_descriptions
from src.scrapers.base import RateLimitError, SearchParams
from src.scrapers.linkedin_scraper import LinkedInScraper
from src.scrapers.manager import (
    LINKEDIN_MAX_WAITS,
    LINKEDIN_REFUSAL_WAIT_SEC,
    LINKEDIN_SEARCH_GAP_SEC,
    ScraperManager,
)

SEARCH_URL = "https://www.linkedin.com/jobs/search?keywords=x"


class FakeBrowser:
    """Stands in for Playwright: every page answers with one fixed reply."""

    def __init__(self, status: int, final_url: str, html: str = "") -> None:
        """
        Store the reply.

        Args:
            status: HTTP status of the page.
            final_url: Address after redirects.
            html: Page content.
        """
        self.status = status
        self.url = final_url
        self.html = html
        self.visits = 0
        self.chromium = SimpleNamespace(launch=lambda headless: self)

    def __call__(self) -> "FakeBrowser":
        """Return itself, as ``sync_playwright()`` does."""
        return self

    def __enter__(self) -> "FakeBrowser":
        """Enter the Playwright context."""
        return self

    def __exit__(self, *args: Any) -> None:
        """Leave the Playwright context."""

    def new_page(self) -> "FakeBrowser":
        """Return the page (this object)."""
        return self

    def set_extra_http_headers(self, headers: Any) -> None:
        """Accept headers."""

    def goto(self, url: str, timeout: int) -> SimpleNamespace:
        """Count the visit and return the reply status."""
        self.visits += 1
        return SimpleNamespace(status=self.status)

    def wait_for_timeout(self, ms: int) -> None:
        """Do not wait."""

    def content(self) -> str:
        """Return the page content."""
        return self.html

    def close(self) -> None:
        """Close the browser."""


def _cards(count: int) -> str:
    """
    Build a results page with job cards.

    Args:
        count: Number of cards.

    Returns:
        Page HTML.
    """
    card = (
        '<div class="job-search-card" data-entity-urn="urn:li:jobPosting:{n}">'
        '<a class="base-card__full-link" '
        'href="https://www.linkedin.com/jobs/view/dev-{n}"></a>'
        '<h3 class="base-search-card__title">Dev {n}</h3>'
        '<h4 class="base-search-card__subtitle">Acme</h4></div>'
    )
    return "".join(card.format(n=4000000000 + n) for n in range(count))


def _use_browser(monkeypatch: pytest.MonkeyPatch, browser: FakeBrowser) -> None:
    """
    Replace Playwright and the sleeps.

    Args:
        monkeypatch: Pytest monkeypatch.
        browser: The fake to use.
    """
    monkeypatch.setattr("playwright.sync_api.sync_playwright", browser)
    monkeypatch.setattr("src.scrapers.base.time.sleep", lambda seconds: None)


@pytest.mark.parametrize(
    ("status", "final_url"),
    [
        (429, "https://www.linkedin.com/"),
        (999, SEARCH_URL),
        (200, "https://www.linkedin.com/authwall?trk=x"),
    ],
)
def test_refused_search_raises_and_is_not_retried(
    monkeypatch: pytest.MonkeyPatch, status: int, final_url: str
) -> None:
    """A refusal is an error, not an empty result, and is asked only once."""
    browser = FakeBrowser(status, final_url)
    _use_browser(monkeypatch, browser)
    with pytest.raises(RateLimitError):
        LinkedInScraper().search(SearchParams(keywords=["x"]))
    assert browser.visits == 1


def test_empty_results_page_is_not_an_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A normal page with no jobs stays a search with 0 listings."""
    _use_browser(monkeypatch, FakeBrowser(200, SEARCH_URL))
    result = LinkedInScraper().search(SearchParams(keywords=["x"]))
    assert result.listings == []


def test_detail_block_keeps_listings_and_stops_detail_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After one refused detail page, the search asks for no more of them."""
    _use_browser(monkeypatch, FakeBrowser(200, SEARCH_URL, _cards(5)))
    calls: List[str] = []

    def fake_get(url: str, **kwargs: Any) -> SimpleNamespace:
        """Refuse every detail page."""
        calls.append(url)
        return SimpleNamespace(status_code=429, url=url, text="")

    monkeypatch.setattr("requests.get", fake_get)
    result = LinkedInScraper().search(SearchParams(keywords=["x"]))
    assert len(result.listings) == 5
    assert len(calls) == 1


def test_missing_detail_page_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """A 404 is not a refusal."""
    monkeypatch.setattr(
        "requests.get",
        lambda url, **kwargs: SimpleNamespace(status_code=404, url=url, text=""),
    )
    assert LinkedInScraper().get_job_details("1") is None


def test_shortlist_backfill_stops_at_a_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Opening the Jobs page does not ask LinkedIn again for each job."""
    calls: List[str] = []

    def refuse(self: LinkedInScraper, job_id: str) -> None:
        """Refuse each detail call."""
        calls.append(job_id)
        raise RateLimitError("LinkedIn refused the request")

    monkeypatch.setattr(LinkedInScraper, "get_job_details", refuse)
    jobs = [{"job_id": str(n), "source": "linkedin"} for n in range(3)]
    enrich_shortlist_payload_descriptions({"jobs": jobs}, persist=False)
    assert calls == ["0"]


def test_fill_missing_descriptions_stops_at_a_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The shortlist step stops at the first refusal too."""
    calls: List[str] = []

    def refuse(self: LinkedInScraper, job_id: str) -> None:
        """Refuse each detail call."""
        calls.append(job_id)
        raise RateLimitError("LinkedIn refused the request")

    monkeypatch.setattr(LinkedInScraper, "get_job_details", refuse)
    listings = [
        JobListing(
            job_id=str(n), title="Dev", company="Acme", source=JobSource.LINKEDIN
        )
        for n in range(3)
    ]
    assert LinkedInScraper().fill_missing_descriptions(listings) == 0
    assert calls == ["0"]


def test_requests_are_spaced_by_the_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second request in a row waits."""
    sleeps: List[float] = []
    monkeypatch.setattr(
        "src.scrapers.base.time.sleep", lambda seconds: sleeps.append(seconds)
    )
    scraper = LinkedInScraper()
    scraper._rate_limit_wait()
    scraper._rate_limit_wait()
    assert len(sleeps) == 1
    assert sleeps[0] > 0.5


class PlannedFake:
    """Refuses the calls that the plan marks True, and answers the others."""

    def __init__(self, refusals: List[bool]) -> None:
        """
        Store the plan.

        Args:
            refusals: One entry per call; calls after the last are answered.
        """
        self.refusals = refusals
        self.keywords: List[str] = []

    def search(self, params: SearchParams) -> JobListingCollection:
        """Refuse or answer by the plan."""
        index = len(self.keywords)
        self.keywords.append(params.keywords[0])
        if index < len(self.refusals) and self.refusals[index]:
            raise RateLimitError("LinkedIn refused the request (HTTP 429)")
        return JobListingCollection(listings=[])


def _run_linkedin(
    fake: PlannedFake, keywords: List[str], tmp_path: Path, monkeypatch: Any
) -> tuple[List[dict[str, Any]], List[float]]:
    """
    Run LinkedIn searches through the manager without real waits.

    Args:
        fake: The scraper to use.
        keywords: Keyword searches of the run.
        tmp_path: Folder for the saved listings.
        monkeypatch: Pytest monkeypatch.

    Returns:
        The search rows and the waits in seconds.
    """
    waits: List[float] = []
    monkeypatch.setattr("src.scrapers.manager.time.sleep", waits.append)
    manager = ScraperManager(output_dir=str(tmp_path))
    manager.scrapers = {JobSource.LINKEDIN: fake}  # type: ignore[dict-item]
    result = manager.search_all(
        SearchParams(keywords=keywords), sources=[JobSource.LINKEDIN]
    )
    return result.metadata["searches"], waits


def test_refused_search_is_tried_once_more_after_a_wait(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A short refusal does not cost the search or the ones after it."""
    fake = PlannedFake([False, True])
    rows, waits = _run_linkedin(fake, ["a", "b", "c"], tmp_path, monkeypatch)
    assert fake.keywords == ["a", "b", "b", "c"]
    assert waits == [
        LINKEDIN_SEARCH_GAP_SEC,
        LINKEDIN_REFUSAL_WAIT_SEC,
        LINKEDIN_SEARCH_GAP_SEC,
    ]
    assert len(rows) == 3
    assert not any(row["error"] or row.get("skip_reason") for row in rows)


def test_second_refusal_of_a_search_stops_linkedin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The refused search shows an error and the later ones show as skipped."""
    fake = PlannedFake([False, True, True])
    rows, waits = _run_linkedin(fake, ["a", "b", "c", "d"], tmp_path, monkeypatch)
    assert fake.keywords == ["a", "b", "b"]
    assert waits == [LINKEDIN_SEARCH_GAP_SEC, LINKEDIN_REFUSAL_WAIT_SEC]
    assert [bool(row["error"]) for row in rows] == [False, True, False, False]
    assert [bool(row.get("skip_reason")) for row in rows] == [False, False, True, True]


def test_waits_of_a_run_are_limited(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """LinkedIn cannot hold the morning run with one wait per search."""
    fake = PlannedFake([True, False] * 7)
    rows, waits = _run_linkedin(fake, list("abcdefg"), tmp_path, monkeypatch)
    assert waits.count(LINKEDIN_REFUSAL_WAIT_SEC) == LINKEDIN_MAX_WAITS
    assert rows[LINKEDIN_MAX_WAITS]["error"]
    assert rows[LINKEDIN_MAX_WAITS + 1].get("skip_reason")


def test_only_linkedin_searches_have_a_gap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """MyCareersFuture has its own request pace and does not wait here."""
    waits: List[float] = []
    monkeypatch.setattr("src.scrapers.manager.time.sleep", waits.append)
    manager = ScraperManager(output_dir=str(tmp_path))
    fake = PlannedFake([])
    manager.scrapers = {JobSource.MYCAREERSFUTURE: fake}  # type: ignore[dict-item]
    manager.search_all(
        SearchParams(keywords=["a", "b", "c"]), sources=[JobSource.MYCAREERSFUTURE]
    )
    assert fake.keywords == ["a", "b", "c"]
    assert waits == []
