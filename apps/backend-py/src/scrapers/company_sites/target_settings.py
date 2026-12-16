"""
Turn saved target companies into board rows (step 4).

A supported link is stored when settings are saved. A company name is
searched across ATS hosts at the start of the next run. Saving does not
use the network. Removing a target leaves its board row in the store.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any

from ...api.settings import (
    CompanySiteTargetEntry,
    SettingsStorage,
    SourceSettings,
    UserSettings,
)
from .board_discovery import (
    DEFAULT_DISCOVERY_HOSTS,
    DiscoveryCap,
    DiscoverySearchRecord,
    SearchFn,
    discover_boards,
)
from .board_models import BoardSource, CompanySiteBoard
from .board_store import BoardStore
from .board_targets import target_board_from_url
from .types import CompanyNameOrigin

UNSUPPORTED_LINK = "not a supported job board link"

# Short names or slugs use exact or prefix-with-separator match only.
SLUG_MATCH_MIN_LEN_FOR_CONTAINS = 5


@dataclass
class NameResolutionOutcome:
    """
    Outcome of resolving waiting target names in one run.

    Attributes:
        searches_used: DuckDuckGo queries consumed.
        searches: Per-query discovery records for the run record.
        error: When set, name resolution stopped and names stay waiting.
    """

    searches_used: int
    searches: list[DiscoverySearchRecord] = field(default_factory=list)
    error: str | None = None


def open_board_store() -> BoardStore:
    """
    Open the board list used when settings are saved.

    Returns:
        Store at the default board-list path.
    """
    from . import board_store

    return BoardStore(board_store.DEFAULT_STORE_PATH)


def _is_link(text: str) -> bool:
    """
    Return whether the text is a link rather than a company name.

    Args:
        text: One target entry.

    Returns:
        True when the text has a scheme or a path slash.
    """
    raw = text.strip().lower()
    return "://" in raw or raw.startswith("www.") or "/" in raw


def _normalize_slug_piece(value: str) -> str:
    """
    Normalize a board slug or company name for comparison.

    Args:
        value: Slug or company name.

    Returns:
        Lower-case letters and digits only.
    """
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _slug_prefix_with_separator(raw_slug: str, name: str) -> bool:
    """
    Return whether the raw slug starts with the name and a separator.

    Args:
        raw_slug: Board slug as stored on the careers site.
        name: Name the user typed.

    Returns:
        True for prefixes such as ``ncs-group`` for the name ``NCS``.
    """
    raw = raw_slug.strip().lower()
    name_lower = name.strip().lower()
    if not raw.startswith(name_lower):
        return False
    if len(raw) == len(name_lower):
        return True
    return raw[len(name_lower)] in "-_."


def slug_matches_company_name(slug: str, name: str) -> bool:
    """
    Return whether a board slug plausibly matches the typed company name.

    Names or slugs shorter than five characters after normalization accept
    only an exact match or a slug prefix followed by ``-``, ``_``, or ``.``.

    Args:
        slug: ATS board slug.
        name: Name the user typed.

    Returns:
        True when the slug matches under the short or long name rules.
    """
    left = _normalize_slug_piece(slug)
    right = _normalize_slug_piece(name)
    if not left or not right:
        return False
    if (
        len(left) < SLUG_MATCH_MIN_LEN_FOR_CONTAINS
        or len(right) < SLUG_MATCH_MIN_LEN_FOR_CONTAINS
    ):
        if left == right:
            return True
        return _slug_prefix_with_separator(slug, name)
    return left == right or left in right or right in left


def _pick_matching_board(
    boards: list[CompanySiteBoard],
    name: str,
) -> CompanySiteBoard | None:
    """
    Pick the first search hit whose slug matches the company name.

    Args:
        boards: Rows from one host search.
        name: Name the user typed.

    Returns:
        The matching row, or None when no hit matches.
    """
    for board in boards:
        if slug_matches_company_name(board.slug, name):
            return board
    return None


def apply_saved_targets(
    entries: list[CompanySiteTargetEntry],
    store: BoardStore,
) -> list[CompanySiteTargetEntry]:
    """
    Store supported links as TARGET rows and keep every other entry.

    Args:
        entries: Target rows from the settings save.
        store: Board list to update. This function does not search or fetch.

    Returns:
        Entries to keep, with link status filled in.
    """
    kept: list[CompanySiteTargetEntry] = []
    for entry in entries:
        text = entry.text.strip()
        if not text:
            continue
        if _is_link(text):
            board = target_board_from_url(text)
            if board is None:
                kept.append(
                    CompanySiteTargetEntry(
                        text=text,
                        kind="url",
                        status="unsupported",
                        message=UNSUPPORTED_LINK,
                    )
                )
                continue
            store.upsert(board)
            kept.append(
                CompanySiteTargetEntry(
                    text=text,
                    kind="url",
                    status="found",
                    provider=board.provider.value,
                    slug=board.slug,
                )
            )
            continue
        status = (
            entry.status
            if entry.status in {"found", "not_found", "waiting"}
            else "waiting"
        )
        kept.append(
            CompanySiteTargetEntry(
                text=text,
                kind="name",
                status=status,
                provider=entry.provider if status == "found" else None,
                slug=entry.slug if status == "found" else None,
                next_host_index=entry.next_host_index,
            )
        )
    return kept


def _merge_name_patches(
    settings: UserSettings,
    patches: dict[str, dict[str, Any]],
) -> None:
    """
    Apply name-resolution fields onto the latest target list.

    Only rows that are still waiting names get status, provider, slug, and
    host progress. Other settings fields are left as on disk.

    Args:
        settings: Settings loaded under the file lock.
        patches: Per-name field updates keyed by target text.
    """
    targets = list(settings.sources.company_site_targets)
    for index, row in enumerate(targets):
        if row.kind != "name" or row.status != "waiting":
            continue
        patch = patches.get(row.text)
        if patch is None:
            continue
        targets[index] = row.model_copy(update=patch)
    settings.sources = SourceSettings(
        company_sites_enabled=settings.sources.company_sites_enabled,
        company_site_targets=targets,
    )


def resolve_waiting_names(
    *,
    search: SearchFn,
    location: str,
    store: BoardStore,
    settings_store: SettingsStorage,
    max_searches: int,
) -> NameResolutionOutcome:
    """
    Search ATS hosts for each waiting company name.

    Each host search counts in the run cap. The first slug match becomes one
    TARGET row. Names are marked not_found only after every host was tried.
    When the cap ends mid-name, the name stays waiting and the next run
    continues at the next host.

    Args:
        search: Injected search function.
        location: Location phrase for the query.
        store: Board list.
        settings_store: Settings file that holds the target list.
        max_searches: Searches still available in this run.

    Returns:
        Search count, per-query records, and an error when blocked.
    """
    if max_searches <= 0:
        return NameResolutionOutcome(searches_used=0)
    initial = settings_store.load_settings()
    waiting = [
        row
        for row in initial.sources.company_site_targets
        if row.kind == "name" and row.status == "waiting"
    ]
    if not waiting:
        return NameResolutionOutcome(searches_used=0)

    hosts = list(DEFAULT_DISCOVERY_HOSTS)
    used = 0
    patches: dict[str, dict[str, Any]] = {}
    boards_to_store: list[CompanySiteBoard] = []
    discovery_records: list[DiscoverySearchRecord] = []

    for entry in waiting:
        host_idx = max(0, entry.next_host_index)
        paused = False
        while host_idx < len(hosts):
            if used >= max_searches:
                patches[entry.text] = {
                    "status": "waiting",
                    "next_host_index": host_idx,
                }
                paused = True
                break
            outcome = discover_boards(
                [entry.text],
                location=location,
                search=search,
                cap=DiscoveryCap(max_searches=1),
                hosts=[hosts[host_idx]],
            )
            used += 1
            discovery_records.extend(outcome.searches)
            if outcome.error:
                # Keep this name at the host that failed, and keep the
                # results of names resolved earlier in this run.
                patches[entry.text] = {
                    "status": "waiting",
                    "next_host_index": host_idx,
                }
                _save_name_progress(store, settings_store, boards_to_store, patches)
                return NameResolutionOutcome(
                    searches_used=used,
                    searches=discovery_records,
                    error=outcome.error,
                )
            match = _pick_matching_board(outcome.boards, entry.text)
            if match is not None:
                target = replace(
                    match,
                    source=BoardSource.TARGET,
                    company=entry.text,
                    company_name_origin=CompanyNameOrigin.USER,
                )
                boards_to_store.append(target)
                patches[entry.text] = {
                    "status": "found",
                    "provider": match.provider.value,
                    "slug": match.slug,
                    "next_host_index": 0,
                }
                paused = True
                break
            host_idx += 1
        if not paused:
            patches[entry.text] = {
                "status": "not_found",
                "next_host_index": 0,
            }

    _save_name_progress(store, settings_store, boards_to_store, patches)
    return NameResolutionOutcome(
        searches_used=used,
        searches=discovery_records,
    )


def _save_name_progress(
    store: BoardStore,
    settings_store: SettingsStorage,
    boards: list[CompanySiteBoard],
    patches: dict[str, dict[str, Any]],
) -> None:
    """
    Store found boards and merge name results into the latest settings.

    Args:
        store: Board list.
        settings_store: Settings file that holds the target list.
        boards: TARGET rows found in this run.
        patches: Per-name field updates keyed by target text.
    """
    for board in boards:
        store.upsert(board)
    if patches:
        settings_store.update_settings(
            lambda settings: _merge_name_patches(settings, patches)
        )
