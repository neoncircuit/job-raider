"""
Models for the company-site board list (step 2).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from .types import AtsProvider, CompanyNameOrigin


class BoardSource(str, Enum):
    """How a board entered the list."""

    LEARNED = "learned"
    DISCOVERED = "discovered"
    TARGET = "target"


def board_key(provider: AtsProvider, slug: str) -> str:
    """
    Build the deduplication key for a board (lower case, slug as stored).

    Args:
        provider: ATS provider.
        slug: Board slug as found on the careers site.

    Returns:
        Key used in ``BoardStore``.
    """
    return f"{provider.value}:{slug}".lower()


@dataclass
class CompanySiteBoard:
    """
    One ATS board the pipeline may read.

    Attributes:
        provider: ATS type (step 1 readers).
        slug: Board token for the public API.
        company: Display company name.
        source: Learned, discovered, or user target list.
        added_at: When the board was first recorded (UTC).
        last_read_at: When the board was last read successfully, if any.
        source_url: Example careers or job URL that identified the board.
        discovered_keyword: Pipeline keyword for discovered boards.
        eu: Lever EU API host when true.
        company_name_origin: How the display company name was chosen.
    """

    provider: AtsProvider
    slug: str
    company: str
    source: BoardSource
    added_at: datetime
    last_read_at: datetime | None = None
    source_url: str | None = None
    discovered_keyword: str | None = None
    eu: bool = False
    company_name_origin: CompanyNameOrigin | None = None

    @property
    def key(self) -> str:
        """Stable id for deduplication in the store."""
        return board_key(self.provider, self.slug)

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize for JSON storage.

        Returns:
            JSON-ready dict.
        """
        return {
            "provider": self.provider.value,
            "slug": self.slug,
            "company": self.company,
            "source": self.source.value,
            "added_at": self.added_at.astimezone(UTC).isoformat(),
            "last_read_at": (
                self.last_read_at.astimezone(UTC).isoformat()
                if self.last_read_at
                else None
            ),
            "source_url": self.source_url,
            "discovered_keyword": self.discovered_keyword,
            "eu": self.eu,
            "company_name_origin": (
                self.company_name_origin.value
                if self.company_name_origin is not None
                else None
            ),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> CompanySiteBoard | None:
        """
        Parse one stored board row.

        Args:
            payload: JSON object from the store file.

        Returns:
            A board instance, or None when the payload is invalid.
        """
        try:
            provider = AtsProvider(str(payload["provider"]))
            slug = str(payload["slug"])
            company = str(payload["company"])
            source = BoardSource(str(payload["source"]))
            added_at = datetime.fromisoformat(str(payload["added_at"]))
            if added_at.tzinfo is None:
                added_at = added_at.replace(tzinfo=UTC)
            last_raw = payload.get("last_read_at")
            last_read_at = None
            if last_raw:
                last_read_at = datetime.fromisoformat(str(last_raw))
                if last_read_at.tzinfo is None:
                    last_read_at = last_read_at.replace(tzinfo=UTC)
            eu = bool(payload.get("eu", False))
            origin_raw = payload.get("company_name_origin")
            company_name_origin = None
            if origin_raw:
                company_name_origin = CompanyNameOrigin(str(origin_raw))
        except (KeyError, ValueError, TypeError):
            return None
        return cls(
            provider=provider,
            slug=slug,
            company=company,
            source=source,
            added_at=added_at,
            last_read_at=last_read_at,
            source_url=payload.get("source_url"),
            discovered_keyword=payload.get("discovered_keyword"),
            eu=eu,
            company_name_origin=company_name_origin,
        )


_SOURCE_RANK = {
    BoardSource.TARGET: 3,
    BoardSource.LEARNED: 2,
    BoardSource.DISCOVERED: 1,
}

_NAME_ORIGIN_RANK = {
    CompanyNameOrigin.USER: 3,
    CompanyNameOrigin.PROVIDER: 2,
    CompanyNameOrigin.SLUG: 1,
}


def _pick_name_origin(
    left: CompanyNameOrigin | None, right: CompanyNameOrigin | None
) -> CompanyNameOrigin | None:
    """
    Keep the higher-priority company name origin when merging rows.

    Args:
        left: Origin on the existing row.
        right: Origin on the incoming row.

    Returns:
        The winning origin, or None when both are unset.
    """
    if left is None:
        return right
    if right is None:
        return left
    return left if _NAME_ORIGIN_RANK[left] >= _NAME_ORIGIN_RANK[right] else right


def _newer(a: datetime | None, b: datetime | None) -> datetime | None:
    """Return the later of two optional UTC timestamps."""
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b)


def merge_board(
    existing: CompanySiteBoard, incoming: CompanySiteBoard
) -> CompanySiteBoard:
    """
    Merge two records for the same provider and slug.

    Keeps the higher-priority source, newer company name when tied, the
    earliest ``added_at``, and the newer ``last_read_at``.

    Args:
        existing: Row already in the store.
        incoming: New row to merge.

    Returns:
        Merged board record.
    """
    keep = existing
    drop = incoming
    if _SOURCE_RANK[incoming.source] > _SOURCE_RANK[existing.source]:
        keep, drop = incoming, existing
    elif (
        _SOURCE_RANK[incoming.source] == _SOURCE_RANK[existing.source]
        and incoming.added_at > existing.added_at
    ):
        keep, drop = incoming, existing
    added_at = min(existing.added_at, incoming.added_at)
    last_read = _newer(existing.last_read_at, incoming.last_read_at)
    name_origin = _pick_name_origin(
        existing.company_name_origin, incoming.company_name_origin
    )
    # The name comes from the row whose name origin wins, so a provider or
    # user name is not lost to a slug on a row with a higher source rank.
    name_row, other_row = keep, drop
    if (
        name_origin is not None
        and drop.company_name_origin == name_origin
        and keep.company_name_origin != name_origin
    ):
        name_row, other_row = drop, keep
    return CompanySiteBoard(
        provider=keep.provider,
        slug=keep.slug,
        company=name_row.company or other_row.company,
        source=keep.source,
        added_at=added_at,
        last_read_at=last_read,
        source_url=keep.source_url or drop.source_url,
        discovered_keyword=keep.discovered_keyword or drop.discovered_keyword,
        eu=keep.eu or drop.eu,
        company_name_origin=name_origin,
    )
