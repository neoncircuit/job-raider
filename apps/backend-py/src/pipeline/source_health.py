"""
Build per-source health summaries from scrape search rows.
"""

from __future__ import annotations

import re
from typing import Any, Mapping

from .no_jobs import _reason

_HTML_RE = re.compile(r"<[^>]+>")
_QUERY_RE = re.compile(r"\?.*$")
_KEY_RE = re.compile(
    r"(?i)\b(api[_-]?key|token|secret|password|authorization)\b[^,;]{0,40}"
)
_MAX_ERROR_LEN = 120


def sanitize_first_error(error: str | None) -> str | None:
    """
    Shorten a scrape error for API and digest output.

    Args:
        error: Raw error text from one search row.

    Returns:
        A cleaned string of 120 characters or fewer, or None.
    """
    if not error or not str(error).strip():
        return None
    text = _HTML_RE.sub("", str(error))
    text = _QUERY_RE.sub("", text)
    text = _KEY_RE.sub("[redacted]", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    short = _reason(text)
    if len(short) > _MAX_ERROR_LEN:
        return short[: _MAX_ERROR_LEN - 3] + "..."
    return short


def build_source_health(rows: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """
    Aggregate scrape ``searches`` metadata into one row per source.

    Args:
        rows: The ``searches`` list from scrape stage metadata.

    Returns:
        Sorted list of source health dicts for the status API.
    """
    by_source: dict[str, dict[str, Any]] = {}
    for row in rows:
        source = str(row.get("source") or "").strip()
        if not source:
            continue
        entry = by_source.setdefault(
            source,
            {
                "source": source,
                "searches": 0,
                "failed": 0,
                "skipped": 0,
                "listings": 0,
                "first_error": None,
            },
        )
        entry["searches"] += 1
        listings = int(row.get("count") or 0)
        entry["listings"] += listings
        skip_reason = row.get("skip_reason")
        if skip_reason:
            entry["skipped"] += 1
            continue
        error = row.get("error")
        if error:
            entry["failed"] += 1
            if entry["first_error"] is None:
                entry["first_error"] = sanitize_first_error(str(error))
    return [by_source[key] for key in sorted(by_source)]
