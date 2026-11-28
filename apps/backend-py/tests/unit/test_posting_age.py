"""
Tests for the ghost-job-signals task: posting age and reposts.

- E1: the MyCareersFuture scraper keeps the original posting date, the repost
  count, and the applicant count. It does not keep the email recipient.
  ``posted_date`` does not change.
- E2: ``posting_signals`` gives the open days, the repost count, and the
  "possibly stale" mark (more than 30 days open).
- E3: the new values do not change a score.
- The job API and the score distribution send the new values.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Optional

import pytest

from src.evaluation.suites.ranking import load_ranking_set
from src.models.job_listing import JobListing
from src.pipeline.shortlist import serialize_listing
from src.scoring.distribution import score_distribution
from src.scoring.matcher import JobMatcher
from src.scrapers.mycareersfuture_scraper import MyCareersFutureScraper

MCF_FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "mycareersfuture"
    / "search_page.json"
)
NOW = datetime(2026, 11, 29, 12, 0)


def mcf_rows() -> list[Dict[str, Any]]:
    """
    Load the rows of the MyCareersFuture fixture.

    Returns:
        The raw result rows.
    """
    return json.loads(MCF_FIXTURE.read_text(encoding="utf-8"))["results"]


@pytest.fixture(scope="module")
def fresh_ml() -> SimpleNamespace:
    """The `fresh_ml` profile and the ranking job rk-001 (a graduate ML job)."""
    data = load_ranking_set()
    job = next(job for job in data.jobs if job.job_id == "rk-001")
    return SimpleNamespace(profile=data.profiles["fresh_ml"], job=job)


def aged(
    job: JobListing,
    *,
    posted: Optional[datetime] = None,
    original: Optional[str] = None,
    reposts: Optional[int] = None,
) -> JobListing:
    """
    A copy of a job with the given dates and repost count.

    Args:
        job: The base job.
        posted: ``posted_date`` value.
        original: ``mcf_original_posting_date`` value (ISO date), if any.
        reposts: ``mcf_repost_count`` value, if any.

    Returns:
        The job copy.
    """
    metadata = dict(job.metadata)
    if original is not None:
        metadata["mcf_original_posting_date"] = original
    if reposts is not None:
        metadata["mcf_repost_count"] = reposts
    return job.model_copy(update={"posted_date": posted, "metadata": metadata})


# --- E1: the scraper ----------------------------------------------------------


def test_mcf_keeps_original_date_reposts_and_applicants() -> None:
    """The first fixture row maps the three new metadata values."""
    job = MyCareersFutureScraper(rate_limit=0)._parse_job(mcf_rows()[0])

    assert job.metadata["mcf_original_posting_date"] == "2026-07-20"
    assert job.metadata["mcf_repost_count"] == 2
    assert job.metadata["mcf_applications"] == 20


def test_mcf_missing_values_give_none() -> None:
    """A row without the values gives None, not 0."""
    job = MyCareersFutureScraper(rate_limit=0)._parse_job(mcf_rows()[1])

    assert job.metadata["mcf_original_posting_date"] is None
    assert job.metadata["mcf_repost_count"] is None
    assert job.metadata["mcf_applications"] is None


def test_mcf_non_numeric_count_gives_none() -> None:
    """A repost count that is not a whole number gives None."""
    row = mcf_rows()[0]
    row["metadata"] = {**row["metadata"], "repostCount": "two"}

    job = MyCareersFutureScraper(rate_limit=0)._parse_job(row)

    assert job.metadata["mcf_repost_count"] is None


def test_mcf_does_not_keep_the_email_recipient() -> None:
    """No metadata value holds the email recipient of the posting."""
    row = mcf_rows()[0]
    email = row["metadata"]["emailRecipient"]

    job = MyCareersFutureScraper(rate_limit=0)._parse_job(row)

    assert email not in json.dumps(job.metadata, default=str)


def test_mcf_posted_date_is_unchanged() -> None:
    """``posted_date`` is still the new posting date (lifecycle and dedupe use it)."""
    job = MyCareersFutureScraper(rate_limit=0)._parse_job(mcf_rows()[0])

    assert job.posted_date == datetime(2026, 8, 1)


# --- E2: posting_signals ------------------------------------------------------


@pytest.mark.parametrize(
    "posted,original,reposts,open_days,repost_count,stale",
    [
        # Exactly the limit is not stale; one day more is stale.
        (NOW - timedelta(days=30), None, None, 30, None, False),
        (NOW - timedelta(days=31), None, None, 31, None, True),
        # The original date wins over a newer posted_date (a repost).
        (NOW - timedelta(days=2), "2026-08-01", 3, 120, 3, True),
        # Only posted_date: the age comes from it.
        (NOW - timedelta(days=5), None, 0, 5, 0, False),
        # No dates: no age, never stale.
        (None, None, None, None, None, False),
        # A date in the future gives 0.
        (NOW + timedelta(days=3), None, None, 0, None, False),
        # An aware datetime works like a naive one.
        (
            (NOW - timedelta(days=40)).replace(tzinfo=UTC),
            None,
            None,
            40,
            None,
            True,
        ),
        # An original date that cannot be parsed falls back to posted_date.
        (NOW - timedelta(days=4), "not a date", None, 4, None, False),
    ],
    ids=[
        "30-days",
        "31-days",
        "original-wins",
        "posted-only",
        "no-dates",
        "future",
        "aware",
        "bad-original",
    ],
)
def test_posting_signals(
    fresh_ml: SimpleNamespace,
    posted: Optional[datetime],
    original: Optional[str],
    reposts: Optional[int],
    open_days: Optional[int],
    repost_count: Optional[int],
    stale: bool,
) -> None:
    """Each case gives the expected open days, repost count, and mark."""
    from src.scoring.posting_age import posting_signals

    job = aged(fresh_ml.job, posted=posted, original=original, reposts=reposts)

    signals = posting_signals(job, now=NOW)

    assert signals.open_days == open_days
    assert signals.repost_count == repost_count
    assert signals.possibly_stale is stale


def test_stale_limit_is_30_days() -> None:
    """The limit comes from the article tip (30 days)."""
    from src.scoring.posting_age import STALE_AFTER_DAYS

    assert STALE_AFTER_DAYS == 30


# --- E3: no effect on scores -------------------------------------------------


@pytest.mark.parametrize("fresh_grad_mode", [True, False])
def test_age_values_do_not_change_the_score(
    fresh_ml: SimpleNamespace, fresh_grad_mode: bool
) -> None:
    """The same job gets the same score with and without the age values."""
    plain = aged(fresh_ml.job, posted=NOW - timedelta(days=1))
    old = aged(
        fresh_ml.job, posted=NOW - timedelta(days=1), original="2026-07-01", reposts=4
    )
    matcher = JobMatcher(fresh_grad_mode=fresh_grad_mode)

    plain_score = matcher.score_job(plain, fresh_ml.profile)
    old_score = matcher.score_job(old, fresh_ml.profile)

    assert old_score.total_score == plain_score.total_score
    assert old_score.passed_threshold == plain_score.passed_threshold


# --- The job API and the distribution ----------------------------------------


def test_serializer_sends_the_age_values(fresh_ml: SimpleNamespace) -> None:
    """``serialize_listing`` sends ``open_days``, ``repost_count``, ``possibly_stale``."""
    old = aged(
        fresh_ml.job,
        posted=datetime.now() - timedelta(days=1),
        original=(datetime.now() - timedelta(days=90)).date().isoformat(),
        reposts=2,
    )
    plain = aged(fresh_ml.job, posted=None)

    old_data = serialize_listing(old)
    plain_data = serialize_listing(plain)

    assert old_data["open_days"] == 90
    assert old_data["repost_count"] == 2
    assert old_data["possibly_stale"] is True
    assert plain_data["open_days"] is None
    assert plain_data["repost_count"] is None
    assert plain_data["possibly_stale"] is False


def test_distribution_counts_stale_and_reposted(fresh_ml: SimpleNamespace) -> None:
    """``score_distribution`` counts possibly stale and reposted jobs."""
    score = SimpleNamespace(total_score=60.0, breakdown={})
    today = datetime.now()
    jobs = [
        aged(fresh_ml.job, posted=today - timedelta(days=45)),
        aged(fresh_ml.job, posted=today - timedelta(days=1), reposts=1),
        aged(fresh_ml.job, posted=today - timedelta(days=1), reposts=0),
        aged(fresh_ml.job, posted=None),
    ]

    result = score_distribution([(job, score) for job in jobs])

    assert result["possibly_stale"] == 1
    assert result["reposted"] == 1
