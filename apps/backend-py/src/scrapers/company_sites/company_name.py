"""
Resolve a display company name for an ATS board row.

User names win, then a stored provider name, then a known board name, then a
one-time provider lookup, then a tidied slug.
"""

from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import Callable

from ._common import load_json_response
from .board_models import CompanySiteBoard
from .types import AtsProvider, CompanyNameOrigin, FetchFn

# Boards with a slug that is only initials, on a service that gives no company
# name. Use the name that the job portals use, so that copies are recognized.
_KNOWN_BOARD_NAMES: dict[str, str] = {
    "lever:csit": "Centre for Strategic Infocomm Technologies",
}


def tidy_board_slug(slug: str) -> str:
    """
    Turn a board slug into a readable company label.

    Hyphens and underscores become spaces. Each word is title-cased unless the
    word already contains an upper-case letter (for example ``OpenAI``).

    Args:
        slug: ATS board token.

    Returns:
        A display name for listings.
    """
    raw = slug.strip()
    if not raw:
        return raw
    pieces = re.split(r"[-_]+", raw)
    words: list[str] = []
    for piece in pieces:
        if not piece:
            continue
        if any(character.isupper() for character in piece[1:]) or (
            piece[0].isupper() and any(character.islower() for character in piece)
        ):
            words.append(piece)
            continue
        words.append(piece[:1].upper() + piece[1:].lower())
    return " ".join(words) if words else raw


def _slug_placeholder(company: str, slug: str) -> bool:
    """
    Return whether the stored company is still the board slug placeholder.

    Args:
        company: Name on the board row.
        slug: Board slug.

    Returns:
        True when the name is empty or matches the slug (case-insensitive).
    """
    left = company.strip().lower()
    right = slug.strip().lower()
    if not left:
        return True
    return left == right


def board_has_learned_name(board: CompanySiteBoard) -> bool:
    """
    Return whether the row already has a name better than the slug.

    Args:
        board: One board row.

    Returns:
        True when the user or provider already supplied a display name.
    """
    if board.company_name_origin == CompanyNameOrigin.USER:
        return True
    if board.company_name_origin == CompanyNameOrigin.PROVIDER:
        return True
    if board.company_name_origin == CompanyNameOrigin.SLUG:
        return False
    return not _slug_placeholder(board.company, board.slug)


def fetch_greenhouse_board_name(slug: str, fetch: FetchFn) -> str | None:
    """
    Read the Greenhouse board title from the public Job Board API.

    Args:
        slug: Board token.
        fetch: HTTP helper.

    Returns:
        The board ``name`` field, or None on error or a missing field.
    """
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}"
    payload, err = load_json_response(url, fetch)
    if err or not isinstance(payload, dict):
        return None
    name = payload.get("name")
    if not isinstance(name, str):
        return None
    cleaned = name.strip()
    return cleaned or None


_PROVIDER_FETCHERS: dict[AtsProvider, Callable[[str, FetchFn], str | None]] = {
    AtsProvider.GREENHOUSE: fetch_greenhouse_board_name,
}


def _fetch_provider_name(
    provider: AtsProvider, slug: str, fetch: FetchFn
) -> str | None:
    """
    Ask the ATS for a display name when a fetcher exists.

    Args:
        provider: ATS type.
        slug: Board slug.
        fetch: HTTP helper.

    Returns:
        A trimmed name, or None.
    """
    fn = _PROVIDER_FETCHERS.get(provider)
    if fn is None:
        return None
    return fn(slug, fetch)


def resolve_board_display_name(
    board: CompanySiteBoard,
    *,
    fetch: FetchFn,
    run_cache: dict[str, str],
) -> tuple[str, CompanySiteBoard | None]:
    """
    Pick the company string to pass into a board reader.

    Args:
        board: Row from the board store.
        fetch: Run-scoped HTTP helper (counts toward the cap).
        run_cache: Memo of resolved names per board key for this run.

    Returns:
        The display name and an updated row to store, or ``None`` when the row
        needs no write-back.
    """
    key = board.key
    if key in run_cache:
        return run_cache[key], None

    if board.company_name_origin == CompanyNameOrigin.USER:
        run_cache[key] = board.company.strip() or tidy_board_slug(board.slug)
        return run_cache[key], None

    if board_has_learned_name(board):
        name = board.company.strip() or tidy_board_slug(board.slug)
        run_cache[key] = name
        return name, None

    known_name = _KNOWN_BOARD_NAMES.get(key)
    if known_name:
        run_cache[key] = known_name
        return known_name, None

    provider_name = _fetch_provider_name(board.provider, board.slug, fetch)
    if provider_name:
        run_cache[key] = provider_name
        # Keep ``source``: the name origin records where the name came from.
        updated = replace(
            board,
            company=provider_name,
            company_name_origin=CompanyNameOrigin.PROVIDER,
        )
        return provider_name, updated

    name = tidy_board_slug(board.slug)
    run_cache[key] = name
    return name, None


def greenhouse_board_name_from_body(body: str) -> str | None:
    """
    Parse a Greenhouse board JSON body for the ``name`` field.

    Args:
        body: Response text.

    Returns:
        Trimmed name or None.
    """
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    name = payload.get("name")
    if not isinstance(name, str):
        return None
    cleaned = name.strip()
    return cleaned or None
