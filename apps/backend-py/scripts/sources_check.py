#!/usr/bin/env python3
"""
Run one small search on each registered job source for a quick health check.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

# Allow ``python scripts/sources_check.py`` from apps/backend-py.
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.models.job_listing import JobListingCollection, JobSource  # noqa: E402
from src.pipeline.no_jobs import SOURCE_NAMES  # noqa: E402
from src.pipeline.source_health import sanitize_first_error  # noqa: E402
from src.scrapers.base import BaseScraper, SearchParams  # noqa: E402
from src.scrapers.manager import ScraperManager, available_sources  # noqa: E402

# Keys such as RAPIDAPI_KEY live here; the API service gets them at start-up.
ENV_FILE = _ROOT / ".env"

DEFAULT_KEYWORD = "Software Engineer"
DEFAULT_LOCATION = "Singapore"
DEFAULT_LIMIT = 5
DEFAULT_TIMEOUT_SEC = 120.0


def _label(source: JobSource) -> str:
    """
    Return the display label for a source id.

    Args:
        source: Job source enum.

    Returns:
        Human-readable name.
    """
    return SOURCE_NAMES.get(source.value, source.value)


def _run_source(
    scraper: BaseScraper,
    *,
    keyword: str,
    location: str,
    limit: int,
    timeout_sec: float,
) -> tuple[str, int, float]:
    """
    Run one search and return status text, listing count, and duration.

    Args:
        scraper: Registered scraper instance.
        keyword: Search phrase.
        location: Location phrase.
        limit: Maximum listings to request.
        timeout_sec: Unused today; reserved for a future hard timeout wrapper.

    Returns:
        Status ``OK`` or a short error, listing count, and elapsed seconds.
    """
    del timeout_sec
    params = SearchParams(keywords=[keyword], location=location, limit=limit)
    started = time.perf_counter()
    try:
        collection = scraper.search(params)
        elapsed = time.perf_counter() - started
        if not isinstance(collection, JobListingCollection):
            return "error", 0, elapsed
        return "OK", len(collection.listings), elapsed
    except Exception as exc:
        elapsed = time.perf_counter() - started
        cleaned = sanitize_first_error(f"{type(exc).__name__}: {exc}")
        return cleaned or "error", 0, elapsed


def run_checks(
    *,
    keyword: str = DEFAULT_KEYWORD,
    location: str = DEFAULT_LOCATION,
    limit: int = DEFAULT_LIMIT,
    timeout_sec: float = DEFAULT_TIMEOUT_SEC,
    manager_factory: Callable[[], ScraperManager] | None = None,
) -> list[str]:
    """
    Check each available source and return printable lines.

    Args:
        keyword: Search phrase.
        location: Location phrase.
        limit: Maximum listings per source.
        timeout_sec: Per-source time budget hint.
        manager_factory: Optional factory for tests.

    Returns:
        One output line per source plus the JSearch plan note.
    """
    manager = (manager_factory or ScraperManager)()
    lines: list[str] = []
    for source in available_sources():
        scraper = manager.scrapers.get(source)
        if scraper is None:
            continue
        status, count, elapsed = _run_source(
            scraper,
            keyword=keyword,
            location=location,
            limit=limit,
            timeout_sec=timeout_sec,
        )
        label = _label(source)
        if status == "OK":
            lines.append(f"{label}: OK, {count} listings, {elapsed:.1f}s")
        else:
            lines.append(f"{label}: {status}, {count} listings, {elapsed:.1f}s")
    lines.append("Note: the JSearch line uses 1 call of your RapidAPI plan.")
    return lines


def main(argv: list[str] | None = None) -> int:
    """
    Load the backend ``.env``, then print one line per source and exit 0.

    Values already set in the shell win over the file.

    Args:
        argv: Optional CLI args (for tests).

    Returns:
        Process exit code (always 0 on success).
    """
    parser = argparse.ArgumentParser(description="Quick check of all job sources.")
    parser.add_argument("--keyword", default=DEFAULT_KEYWORD)
    parser.add_argument("--location", default=DEFAULT_LOCATION)
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    args = parser.parse_args(argv)
    load_dotenv(ENV_FILE, override=False)
    for line in run_checks(
        keyword=args.keyword,
        location=args.location,
        limit=args.limit,
    ):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
