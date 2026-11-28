"""
Import learned ATS boards from the company-site finder cache (step 2).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime

from ...submission.company_site_cache import CompanySiteCache
from .board_models import BoardSource, CompanySiteBoard
from .board_url import parse_ats_board_url

_LEVELS_WITH_URL = frozenset({"exact", "careers"})


def boards_from_finder_cache(
    cache: CompanySiteCache,
    *,
    company_names: Mapping[str, str] | None = None,
    now: datetime | None = None,
) -> list[CompanySiteBoard]:
    """
    Build board rows from verified finder results in the cache folder.

    Only URLs that map to a step 1 ATS board are included. The finder rules
    are not changed; this only reads existing cache JSON files.

    Args:
        cache: Finder cache (typically ``data/company_sites/``).
        company_names: Optional job id to company name from the catalog.
        now: Timestamp for new rows (UTC now when None).

    Returns:
        Deduplicated boards keyed by provider and slug (last write wins).
    """
    ts = now or datetime.now(tz=UTC)
    names = company_names or {}
    by_key: dict[str, CompanySiteBoard] = {}

    for path in sorted(cache.directory.glob("*.json")):
        job_id = path.stem
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        if payload.get("search_failed"):
            continue
        if payload.get("level") not in _LEVELS_WITH_URL:
            continue
        url = payload.get("url")
        if not isinstance(url, str) or not url.strip():
            continue
        parsed = parse_ats_board_url(url)
        if parsed is None:
            continue
        company = names.get(job_id, "").strip() or parsed.slug
        board = CompanySiteBoard(
            provider=parsed.provider,
            slug=parsed.slug,
            company=company,
            source=BoardSource.LEARNED,
            added_at=ts,
            source_url=url,
            eu=parsed.eu,
        )
        by_key[board.key] = board

    return list(by_key.values())
