"""
Parse ATS career URLs into provider and board slug (step 2).
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse

from ._common import validate_board_slug
from .types import AtsProvider

_GREENHOUSE_HOSTS = frozenset({"boards.greenhouse.io", "job-boards.greenhouse.io"})
_GREENHOUSE_RESERVED_SEGMENTS = frozenset({"embed", "v1"})


@dataclass(frozen=True)
class ParsedAtsBoard:
    """
    Provider and slug extracted from a careers URL.

    Attributes:
        provider: ATS that hosts the board.
        slug: Token accepted by step 1 ``read_board``.
        eu: When true, use the Lever EU API host in step 3.
    """

    provider: AtsProvider
    slug: str
    eu: bool = False

    @property
    def key(self) -> str:
        """Stable board id (provider and slug, lower-case key)."""
        return f"{self.provider.value}:{self.slug}".lower()


def _first_path_segment(path: str) -> str | None:
    """
    Return the first non-empty path segment.

    Args:
        path: URL path (may start with ``/``).

    Returns:
        First segment or None.
    """
    parts = [p for p in path.split("/") if p]
    return parts[0] if parts else None


def parse_ats_board_url(url: str) -> ParsedAtsBoard | None:
    """
    Map a public ATS URL to provider and board slug.

    Only step 1 providers are returned. Slugs must pass ``validate_board_slug``.
    Query strings are ignored; only the path is used.

    Args:
        url: Absolute HTTP(S) URL.

    Returns:
        Parsed board, or None when the URL is not a supported board.
    """
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return None
    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path or ""
    segment = _first_path_segment(path)
    if not segment or validate_board_slug(segment) is not None:
        return None

    if host in _GREENHOUSE_HOSTS:
        if segment in _GREENHOUSE_RESERVED_SEGMENTS:
            return None
        return ParsedAtsBoard(AtsProvider.GREENHOUSE, segment)
    if host == "jobs.lever.co":
        return ParsedAtsBoard(AtsProvider.LEVER, segment, eu=False)
    if host == "jobs.eu.lever.co":
        return ParsedAtsBoard(AtsProvider.LEVER, segment, eu=True)
    if host == "jobs.ashbyhq.com":
        return ParsedAtsBoard(AtsProvider.ASHBY, segment)
    if host in ("careers.smartrecruiters.com", "jobs.smartrecruiters.com"):
        return ParsedAtsBoard(AtsProvider.SMARTRECRUITERS, segment)
    if host == "apply.workable.com":
        return ParsedAtsBoard(AtsProvider.WORKABLE, segment)
    return None
