"""
Tests for descriptions of the best LinkedIn jobs before the final ranking.

The scoring stage asks LinkedIn for a few job pages, then scores those jobs
again. No network: the detail calls are fakes.
"""

from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, List, Optional
from unittest.mock import MagicMock

import pytest

from src.models.job_listing import JobListing, JobListingCollection, JobSource
from src.pipeline.stages import PipelineContext, PipelineStages
from src.pipeline.stages_rank import TOP_DESCRIPTION_LIMIT
from src.scrapers.base import RateLimitError, SearchParams
from src.scrapers.linkedin_scraper import (
    LINKEDIN_REFUSAL_WAIT_SEC,
    LinkedInScraper,
)
from src.scrapers.storage import JobListingStorage

DESCRIPTION = "Build data pipelines and APIs in Python with the platform team. " * 2


@pytest.fixture
def stages(sample_user_profile: Any, temp_data_dir: Path) -> PipelineStages:
    """A PipelineStages instance on temporary folders."""
    context = PipelineContext(
        user_profile=sample_user_profile,
        storage=JobListingStorage(storage_dir=str(temp_data_dir / "listings")),
        results_dir=temp_data_dir / "results",
        config={"dry_run": True},
    )
    return PipelineStages(context)


def _job(
    job_id: str,
    source: JobSource = JobSource.LINKEDIN,
    description: Optional[str] = None,
    posted_date: Optional[datetime] = None,
) -> JobListing:
    """
    Build a job listing.

    Args:
        job_id: Job identifier.
        source: Job source.
        description: Job description, or None.
        posted_date: Posting date, or None.

    Returns:
        The listing.
    """
    return JobListing(
        job_id=job_id,
        title="Developer",
        company=f"Company {job_id}",
        source=source,
        description=description,
        posted_date=posted_date,
    )


def _plan_scores(stages: PipelineStages, titles_only: dict[str, int]) -> None:
    """
    Score 90 with a description, else by the given table.

    Args:
        stages: The stages to change.
        titles_only: Job ID to the score without a description (default 40).
    """

    def score_job(job: JobListing, profile: Any) -> SimpleNamespace:
        """Return the planned score."""
        total = 90 if job.description else titles_only.get(job.job_id, 40)
        return SimpleNamespace(total_score=total, breakdown={})

    stages.job_matcher.score_job = score_job  # type: ignore[method-assign, assignment]


def _answer_details(
    monkeypatch: pytest.MonkeyPatch, refuse_after: Optional[int] = None
) -> List[str]:
    """
    Answer the LinkedIn detail calls.

    Args:
        monkeypatch: Pytest monkeypatch.
        refuse_after: Refuse the calls after this many answers.

    Returns:
        The job IDs asked for, in order (filled as calls happen).
    """
    calls: List[str] = []

    def details(self: LinkedInScraper, job_id: str) -> JobListing:
        """Return a described job, or refuse."""
        calls.append(job_id)
        if refuse_after is not None and len(calls) > refuse_after:
            raise RateLimitError("LinkedIn refused the request (HTTP 429)")
        return _job(job_id, description=DESCRIPTION)

    monkeypatch.setattr(LinkedInScraper, "get_job_details", details)
    return calls


def test_filled_job_is_scored_again_and_can_pass_the_cut_off(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A job below the cut-off by title alone passes with its description."""
    _plan_scores(stages, {"a": 45})
    _answer_details(monkeypatch)
    result = stages.stage_score_and_rank([_job("a")], min_score=50)
    assert [(job.job_id, score.total_score) for job, score in result.data] == [
        ("a", 90)
    ]
    assert result.metadata["descriptions"] == {"wanted": 1, "filled": 1}


def test_only_the_best_linkedin_jobs_without_a_description_are_fetched(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Best title score first, and not more than the limit."""
    count = TOP_DESCRIPTION_LIMIT + 5
    _plan_scores(stages, {f"li-{n}": n for n in range(count)})
    calls = _answer_details(monkeypatch)
    jobs = [_job(f"li-{n}") for n in range(count)]
    jobs += [_job("mcf", source=JobSource.MYCAREERSFUTURE)]
    jobs += [_job("known", description=DESCRIPTION)]
    stages.stage_score_and_rank(jobs, min_score=50)
    assert calls == [f"li-{n}" for n in range(count - 1, 4, -1)]


def test_newer_job_goes_first_at_the_same_score(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Older jobs were probably sent before, so new ones get the calls."""
    _plan_scores(stages, {})
    calls = _answer_details(monkeypatch)
    now = datetime.now()
    jobs = [
        _job("no-date"),
        _job("old", posted_date=now - timedelta(days=9)),
        _job("new", posted_date=now),
    ]
    stages.stage_score_and_rank(jobs, min_score=50)
    assert calls == ["new", "old", "no-date"]


def test_refusal_keeps_the_title_scores(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a refusal the rest keep their first score and the stage passes."""
    _plan_scores(stages, {"a": 62, "b": 61, "c": 60})
    calls = _answer_details(monkeypatch, refuse_after=1)
    monkeypatch.setattr("src.scrapers.linkedin_scraper.time.sleep", lambda s: None)
    result = stages.stage_score_and_rank([_job(i) for i in "abc"], min_score=50)
    assert result.success
    assert calls == ["a", "b", "b"]
    assert [score.total_score for _, score in result.data] == [90, 61, 60]
    assert result.metadata["descriptions"] == {"wanted": 3, "filled": 1}


def test_filled_job_gets_the_scam_check(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The scam stage ran before the text was known, so it runs again here."""
    _plan_scores(stages, {"a": 60, "b": 60})
    _answer_details(monkeypatch)
    checked: List[str] = []

    def filter_scams(listings: List[JobListing]) -> SimpleNamespace:
        """Drop job a."""
        checked.extend(job.job_id for job in listings)
        return SimpleNamespace(
            success=True, data=[job for job in listings if job.job_id != "a"]
        )

    monkeypatch.setattr(stages, "stage_filter_scams", filter_scams)
    result = stages.stage_score_and_rank([_job("a"), _job("b")], min_score=50)
    assert checked == ["a", "b"]
    assert [job.job_id for job, _ in result.data] == ["b"]


def test_filled_job_loses_its_title_only_embedding(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The store skips known jobs, so the old title-only entry must go."""
    _plan_scores(stages, {"a": 60})
    _answer_details(monkeypatch)
    ranker = MagicMock()
    stages._rag_ranker = ranker
    stages.stage_score_and_rank([_job("a")], min_score=50)
    ranker.vector_store.delete_job.assert_called_once_with("a")


def test_pipeline_search_does_not_ask_for_job_pages(stages: PipelineStages) -> None:
    """The scrape stage leaves the job pages to the scoring stage."""
    search = MagicMock(return_value=JobListingCollection(listings=[]))
    stages.scraper_manager.search_all = search  # type: ignore[method-assign]
    stages.stage_scrape(keywords=["Developer"], locations=["Singapore"])
    assert search.call_args.args[0].fetch_details is False


@pytest.mark.parametrize("fresh_grad_mode", [True, False])
def test_fresh_grad_mode_asks_for_entry_level_jobs(
    stages: PipelineStages, fresh_grad_mode: bool
) -> None:
    """Only a fresh graduate run does the extra entry-level search."""
    search = MagicMock(return_value=JobListingCollection(listings=[]))
    stages.scraper_manager.search_all = search  # type: ignore[method-assign]
    stages.context.config["fresh_grad_mode"] = fresh_grad_mode
    stages.stage_scrape(keywords=["Developer"], locations=["Singapore"])
    assert search.call_args.args[0].include_entry_level is fresh_grad_mode


@pytest.mark.parametrize(("fetch_details", "expected"), [(True, 1), (False, 0)])
def test_linkedin_search_follows_fetch_details(
    monkeypatch: pytest.MonkeyPatch, fetch_details: bool, expected: int
) -> None:
    """The Jobs page search still fills descriptions; the pipeline does not."""
    calls = _answer_details(monkeypatch)
    monkeypatch.setattr(LinkedInScraper, "_fetch_page", lambda self, url: "")
    monkeypatch.setattr(
        LinkedInScraper, "parse_job_listings", lambda self, html: [_job("a")]
    )
    LinkedInScraper().search(
        SearchParams(keywords=["Developer"], fetch_details=fetch_details)
    )
    assert len(calls) == expected


def _refuse_calls(monkeypatch: pytest.MonkeyPatch, refused: set[int]) -> List[str]:
    """
    Refuse the detail calls with the given numbers, and record the sleeps.

    Args:
        monkeypatch: Pytest monkeypatch.
        refused: Call numbers to refuse (the first call is 1).

    Returns:
        Job IDs asked for and "wait N" entries, in order.
    """
    events: List[str] = []

    def details(self: LinkedInScraper, job_id: str) -> JobListing:
        """Return a described job, or refuse."""
        events.append(job_id)
        if len([e for e in events if not e.startswith("wait")]) in refused:
            raise RateLimitError("LinkedIn refused the request (HTTP 429)")
        return _job(job_id, description=DESCRIPTION)

    monkeypatch.setattr(LinkedInScraper, "get_job_details", details)
    monkeypatch.setattr(
        "src.scrapers.linkedin_scraper.time.sleep",
        lambda seconds: events.append(f"wait {seconds:g}"),
    )
    return events


def test_refused_page_is_tried_again_after_a_wait(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One short refusal does not cost every description."""
    _plan_scores(stages, {"a": 50, "b": 45})
    events = _refuse_calls(monkeypatch, {1})
    result = stages.stage_score_and_rank([_job("a"), _job("b")], min_score=60)
    assert events == ["a", f"wait {LINKEDIN_REFUSAL_WAIT_SEC}", "a", "b"]
    assert result.metadata["descriptions"] == {"wanted": 2, "filled": 2}


def test_second_refusal_stops_the_descriptions(
    stages: PipelineStages, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The step waits only once, so the run stays short."""
    _plan_scores(stages, {"a": 50, "b": 45, "c": 42})
    events = _refuse_calls(monkeypatch, {1, 3})
    result = stages.stage_score_and_rank(
        [_job("a"), _job("b"), _job("c")], min_score=60
    )
    assert events == ["a", f"wait {LINKEDIN_REFUSAL_WAIT_SEC}", "a", "b"]
    assert result.metadata["descriptions"] == {"wanted": 3, "filled": 1}
