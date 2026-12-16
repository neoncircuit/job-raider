"""
Types for company-site ATS board readers.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum

from ...models.job_listing import JobListing

# (HTTP status code, response body text)
FetchFn = Callable[[str], tuple[int, str]]


class CompanyNameOrigin(str, Enum):
    """How a board row's display company name was chosen."""

    USER = "user"
    PROVIDER = "provider"
    SLUG = "slug"


class AtsProvider(str, Enum):
    """Supported public job-board API providers."""

    GREENHOUSE = "greenhouse"
    LEVER = "lever"
    ASHBY = "ashby"
    SMARTRECRUITERS = "smartrecruiters"
    WORKABLE = "workable"


@dataclass
class BoardReadResult:
    """
    Result of reading one company's ATS board.

    Attributes:
        listings: Mapped job rows (empty when the board could not be read).
        error: A short reason when no listings were produced from a failed read.
        skipped_rows: Rows dropped because ``JobListing`` validation failed.
    """

    listings: list[JobListing] = field(default_factory=list)
    error: str | None = None
    skipped_rows: int = 0
