"""
Posting age signals for ghost jobs.

A ghost job is an advert for a role that is filled or not active. A long open
time is the main sign. MyCareersFuture resets the posting date on a repost, so
the age uses the first posting date when the scraper kept it
(``mcf_original_posting_date``), else ``posted_date``.

These values are information for the job card only. They do not change a
score, a filter, or the listing lifecycle.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from ..scrapers.listing_lifecycle import days_since_posted

# Article tip (Forbes, 2026): postings open for more than 30 days may be
# filled or lead nowhere.
STALE_AFTER_DAYS = 30


@dataclass(frozen=True)
class PostingSignals:
    """
    Age values of one posting.

    Attributes:
        open_days: Whole days since the first posting, or None when no date
            is known.
        repost_count: Times the employer reposted the job, or None when the
            source does not say.
        possibly_stale: True when ``open_days`` is above ``STALE_AFTER_DAYS``.
    """

    open_days: Optional[int]
    repost_count: Optional[int]
    possibly_stale: bool


def _metadata(job: Any) -> dict[str, Any]:
    """
    Return the metadata dict of a job, or an empty dict.

    Args:
        job: A ``JobListing`` or a similar object.

    Returns:
        The metadata dict.
    """
    metadata = getattr(job, "metadata", None)
    return metadata if isinstance(metadata, dict) else {}


def _first_posted(job: Any) -> Optional[datetime]:
    """
    Return the first posting date of a job.

    Args:
        job: A ``JobListing`` or a similar object.

    Returns:
        The kept original posting date when it parses, else ``posted_date``.
    """
    original = _metadata(job).get("mcf_original_posting_date")
    if isinstance(original, str):
        try:
            return datetime.fromisoformat(original)
        except ValueError:
            pass
    posted = getattr(job, "posted_date", None)
    return posted if isinstance(posted, datetime) else None


def posting_signals(job: Any, now: Optional[datetime] = None) -> PostingSignals:
    """
    Compute the age values of a posting.

    Args:
        job: A ``JobListing`` or a similar object with ``posted_date`` and
            ``metadata``.
        now: Clock override for tests.

    Returns:
        The open days, the repost count, and the "possibly stale" mark. A job
        without a date is never marked.
    """
    open_days = days_since_posted(_first_posted(job), now=now)
    reposts = _metadata(job).get("mcf_repost_count")
    repost_count = (
        reposts if isinstance(reposts, int) and not isinstance(reposts, bool) else None
    )
    return PostingSignals(
        open_days=open_days,
        repost_count=repost_count,
        possibly_stale=open_days is not None and open_days > STALE_AFTER_DAYS,
    )
