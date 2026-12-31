"""
Unit tests for the company links of the morning digest (digest-company-links).

Network-free: search and fetch are injected. A wrong link is worse than no
link, so most cases check that a doubtful page gives no link.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Dict, List, Tuple
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from src.models.job_listing import JobListing, JobSource
from src.scrapers.storage import JobListingStorage
from src.submission.company_site import clean_company_name, find_company_site
from src.submission.company_site_cache import CompanySiteCache
from src.submission.company_site_links import (
    MAX_LINK_JOBS,
    CompanyLinksResult,
    find_company_links,
)

JOB_PAGE = "https://www.lumen.com.sg/jobs/data-engineer"
Page = Tuple[str, str]


def _listing(
    job_id: str = "job-1",
    company: str = "Lumen Pte. Ltd.",
    source: JobSource = JobSource.MYCAREERSFUTURE,
    source_url: str = "https://www.mycareersfuture.gov.sg/job/it/x",
) -> JobListing:
    """
    Build one stored job.

    Args:
        job_id: Job ID.
        company: Company name.
        source: Where the job was found.
        source_url: Link of the job.

    Returns:
        The listing, always with the title "Data Engineer".
    """
    return JobListing(
        job_id=job_id,
        title="Data Engineer",
        company=company,
        location="Singapore",
        source=source,
        source_url=source_url,
    )


def _run(
    tmp_path: Path, listings: List[JobListing], pages: Dict[str, Page], **limits: float
) -> Tuple[CompanyLinksResult, List[str]]:
    """
    Find links with a fake web where every search returns every page.

    Args:
        tmp_path: Folder for the cache.
        listings: Jobs to look up.
        pages: Title and text for each URL.
        **limits: Limits passed to ``find_company_links``.

    Returns:
        The result and the queries that were sent.
    """
    queries: List[str] = []

    def search(query: str) -> List[Dict[str, str]]:
        queries.append(query)
        return [{"url": url} for url in pages]

    result = find_company_links(
        listings,
        cache=CompanySiteCache(tmp_path / "cache"),
        search=search,
        fetch=lambda url: pages[url],
        **limits,  # type: ignore[arg-type]
    )
    return result, queries


def test_exact_singapore_job_page_gives_a_job_link(tmp_path: Path) -> None:
    """The employer's own job page in Singapore is a job link."""
    pages = {JOB_PAGE: ("Data Engineer | Lumen", "Lumen is hiring")}
    result, _ = _run(tmp_path, [_listing()], pages)
    assert result.links == [{"job_id": "job-1", "url": JOB_PAGE, "kind": "job"}]


@pytest.mark.parametrize(
    "text, count",
    [("Lumen office in Singapore", 1), ("Lumen office in Tel Aviv", 0)],
)
def test_job_page_on_a_general_host_must_name_singapore(
    tmp_path: Path, text: str, count: int
) -> None:
    """The same title in another country gives no link."""
    pages = {"https://boards.greenhouse.io/lumen/jobs/1": ("Data Engineer", text)}
    result, _ = _run(tmp_path, [_listing()], pages)
    assert len(result.links) == count


@pytest.mark.parametrize(
    "url, count",
    [
        ("https://careers.lumen.com.sg", 1),
        ("https://www.lumen.co.il/careers", 0),
        ("https://www.lumen.com/careers", 0),
    ],
)
def test_careers_page_needs_a_singapore_host(
    tmp_path: Path, url: str, count: int
) -> None:
    """A company with the same name abroad gives no link, whatever its text."""
    pages = {url: ("Careers at Lumen", "Lumen jobs in Singapore and more")}
    result, _ = _run(tmp_path, [_listing()], pages)
    assert [link["kind"] for link in result.links] == ["careers"] * count


@pytest.mark.parametrize(
    "source, url",
    [
        (JobSource.COMPANY_SITE, "https://example.org/1"),
        (JobSource.CAREERSATGOV, "https://example.org/1"),
        (JobSource.JSEARCH, "https://boards.greenhouse.io/lumen/jobs/1"),
        (JobSource.JSEARCH, "https://careers.lumen.com/1"),
    ],
)
def test_job_from_an_official_site_starts_no_search(
    tmp_path: Path, source: JobSource, url: str
) -> None:
    """The digest link of such a job already opens the official site."""
    pages = {JOB_PAGE: ("Data Engineer | Lumen", "Lumen")}
    result, queries = _run(tmp_path, [_listing(source=source, source_url=url)], pages)
    assert (result.links, queries) == ([], [])


def test_search_limit_is_never_passed(tmp_path: Path) -> None:
    """Jobs that cannot get two searches are left out."""
    jobs = [_listing(f"job-{n}", f"Company{n}") for n in range(10)]
    result, queries = _run(tmp_path, jobs, {}, max_searches=5)
    assert len(queries) == result.searches == 4


def test_unused_searches_go_to_the_next_job(tmp_path: Path) -> None:
    """An exact page on the first query needs one search, not two."""
    pages = {JOB_PAGE: ("Data Engineer | Lumen", "Lumen")}
    jobs = [_listing(f"job-{n}") for n in range(4)]
    result, _ = _run(tmp_path, jobs, pages, max_searches=5, max_workers=1)
    assert [link["job_id"] for link in result.links] == [j.job_id for j in jobs]


def test_time_limit_returns_the_links_found_so_far(tmp_path: Path) -> None:
    """A slow job does not hold the digest, and its late work is not cached."""
    release = threading.Event()
    late: List[str] = []

    def search(query: str) -> List[Dict[str, str]]:
        if "slow" in query:
            late.append(query)
            release.wait(5)
            return []
        return [{"url": JOB_PAGE}]

    cache = CompanySiteCache(tmp_path / "cache")
    started = time.monotonic()
    result = find_company_links(
        [_listing("slow", "Slow"), _listing("fast")],
        cache=cache,
        search=search,
        fetch=lambda url: ("Data Engineer | Lumen", "Lumen"),
        time_limit_s=0.5,
    )
    elapsed = time.monotonic() - started
    release.set()
    time.sleep(0.2)
    assert elapsed < 3
    assert result.timed_out
    assert [link["job_id"] for link in result.links] == ["fast"]
    assert len(late) == 1
    assert cache.get("slow") is None


def test_cached_result_needs_no_search(tmp_path: Path) -> None:
    """The second digest call for a job uses the stored result."""
    pages = {JOB_PAGE: ("Data Engineer | Lumen", "Lumen")}
    first, _ = _run(tmp_path, [_listing()], pages)
    second, queries = _run(tmp_path, [_listing()], pages)
    assert second.links == first.links
    assert queries == []


def test_old_cached_result_without_the_singapore_check_gives_no_link(
    tmp_path: Path,
) -> None:
    """Results from before this feature are not trusted for the digest."""
    CompanySiteCache(tmp_path / "cache").put(
        "job-1", {"level": "exact", "url": "https://boards.greenhouse.io/lumen/jobs/1"}
    )
    result, queries = _run(tmp_path, [_listing()], {})
    assert (result.links, queries) == ([], [])


def test_one_failed_job_does_not_stop_the_others(tmp_path: Path) -> None:
    """An unexpected error costs one link, not the digest."""

    def search(query: str) -> List[Dict[str, str]]:
        if "broken" in query:
            raise RuntimeError("boom")
        return [{"url": JOB_PAGE}]

    result = find_company_links(
        [_listing("bad", "Broken"), _listing("good")],
        cache=CompanySiteCache(tmp_path / "cache"),
        search=search,
        fetch=lambda url: ("Data Engineer | Lumen", "Lumen"),
    )
    assert [link["job_id"] for link in result.links] == ["good"]


def test_accented_company_name_stays_whole() -> None:
    """An accent does not split a word in the query or the page check."""
    assert clean_company_name("Crédit Lumière Pte. Ltd.") == "credit lumiere"
    result = find_company_site(
        "Crédit Lumière",
        "Data Engineer",
        search=lambda query: [{"url": "https://www.creditlumiere.sg/jobs/1"}],
        fetch=lambda url: ("Data Engineer", "Credit Lumière"),
    )
    assert (result.level, result.in_singapore) == ("exact", True)


@pytest.fixture
def client(tmp_path: Path):
    """
    API client with one stored job and no API key check.

    Args:
        tmp_path: Pytest temp directory.

    Yields:
        The test client.
    """
    storage = JobListingStorage(str(tmp_path / "listings"))
    storage.upsert_listings([_listing()])
    with patch("src.api.routes.jobs._listing_storage", lambda: storage):
        from src.api.auth import verify_api_key
        from src.api.main import app

        app.dependency_overrides[verify_api_key] = lambda: None
        yield TestClient(app, raise_server_exceptions=False)
        app.dependency_overrides.clear()


FINDER = "src.api.routes.company_links.find_company_links"
SETTING = "src.api.routes.jobs._company_site_enabled"


def test_route_returns_links_and_ignores_unknown_ids(client: TestClient) -> None:
    """The route looks up only the stored jobs."""
    link = {"job_id": "job-1", "url": JOB_PAGE, "kind": "job"}
    finder = Mock(return_value=CompanyLinksResult(links=[link]))
    with patch(SETTING, return_value=True), patch(FINDER, finder):
        response = client.post(
            "/api/jobs/company-links", json={"job_ids": ["job-1", "gone", "job-1"]}
        )
    assert response.status_code == 200
    assert response.json() == {"links": [link]}
    assert [job.job_id for job in finder.call_args.args[0]] == ["job-1"]


def test_route_with_the_setting_off_starts_no_search(client: TestClient) -> None:
    """The existing company site setting also controls the digest links."""
    finder = Mock()
    with patch(SETTING, return_value=False), patch(FINDER, finder):
        response = client.post("/api/jobs/company-links", json={"job_ids": ["job-1"]})
    assert response.json() == {"links": []}
    finder.assert_not_called()


@pytest.mark.parametrize("count", [0, MAX_LINK_JOBS + 1])
def test_route_rejects_a_wrong_number_of_jobs(client: TestClient, count: int) -> None:
    """The request size is limited."""
    ids = [f"job-{n}" for n in range(count)]
    response = client.post("/api/jobs/company-links", json={"job_ids": ids})
    assert response.status_code == 422


@pytest.mark.parametrize(
    "company, metadata, description",
    [
        ("Lumen Pte. Ltd.", {"mcf_agency": True}, None),
        ("Lumen Pte. Ltd.", {}, "Apply now. EA Licence No: 99C4599"),
        ("Lumen Pte. Ltd.", {}, "Lumen (18S9180)"),
        ("Lumen Pte. Ltd.", {}, "Consultant registration R2197058"),
        ("Lumen Recruitment Pte. Ltd.", {}, None),
        ("Lumen Human Resource Pte. Ltd.", {}, None),
    ],
)
def test_recruitment_agency_gets_no_link_and_no_search(
    tmp_path: Path, company: str, metadata: Dict[str, bool], description: str | None
) -> None:
    """The site of an agency is not the site of the employer."""
    listing = _listing(company=company).model_copy(
        update={"metadata": metadata, "description": description}
    )
    pages = {JOB_PAGE: ("Data Engineer | Lumen", "Lumen is hiring in Singapore")}
    result, queries = _run(tmp_path, [listing], pages)
    assert result.links == []
    assert queries == []


def test_employer_that_mentions_clients_keeps_its_link(tmp_path: Path) -> None:
    """Consulting firms and banks write "our client" too; they are employers."""
    listing = _listing().model_copy(
        update={
            "metadata": {"mcf_agency": False},
            "description": "Work with our client on recruitment tools. Ref 2026C.",
        }
    )
    pages = {JOB_PAGE: ("Data Engineer | Lumen", "Lumen is hiring")}
    result, _ = _run(tmp_path, [listing], pages)
    assert [link["kind"] for link in result.links] == ["job"]


def test_kept_result_of_an_agency_gives_no_link(tmp_path: Path) -> None:
    """A link that is already in the cache does not bypass the agency rule."""
    pages = {JOB_PAGE: ("Data Engineer | Lumen", "Lumen is hiring")}
    assert _run(tmp_path, [_listing()], pages)[0].links
    agency = _listing().model_copy(update={"metadata": {"mcf_agency": True}})
    assert _run(tmp_path, [agency], pages)[0].links == []
