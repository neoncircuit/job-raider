"""
ATS board readers with a single entry point.
"""

from __future__ import annotations

from collections.abc import Callable

from .._common import validate_board_slug
from ..types import AtsProvider, BoardReadResult, FetchFn
from . import ashby, greenhouse, lever, smartrecruiters, workable

ReaderFn = Callable[..., BoardReadResult]

_READERS: dict[AtsProvider, ReaderFn] = {
    AtsProvider.GREENHOUSE: greenhouse.read_board,
    AtsProvider.LEVER: lever.read_board,
    AtsProvider.ASHBY: ashby.read_board,
    AtsProvider.SMARTRECRUITERS: smartrecruiters.read_board,
    AtsProvider.WORKABLE: workable.read_board,
}


def read_board(
    provider: AtsProvider,
    slug: str,
    *,
    company: str,
    fetch: FetchFn,
    **kwargs: object,
) -> BoardReadResult:
    """
    Read jobs from one ATS board.

    Args:
        provider: ATS type.
        slug: Board or company slug for that ATS.
        company: Company display name for mapped rows.
        fetch: Injected HTTP ``(url) -> (status, body)`` function.
        **kwargs: Provider-specific flags (for example Lever ``eu=True``).

    Returns:
        Listings and an optional error string (rule R2).
    """
    slug_error = validate_board_slug(slug)
    if slug_error:
        return BoardReadResult(error=slug_error)
    reader = _READERS.get(provider)
    if reader is None:
        return BoardReadResult(error=f"unsupported provider {provider}")
    return reader(slug, company=company, fetch=fetch, **kwargs)
