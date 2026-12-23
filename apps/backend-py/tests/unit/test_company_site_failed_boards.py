"""
Tests for company-site boards that fail to answer.

A failed board must not take a read slot again on every run. No network: the
HTTP calls are fakes.
"""

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.scrapers.base import SearchParams
from src.scrapers.company_sites.board_models import (
    NOT_FOUND_LIMIT,
    BoardSource,
    CompanySiteBoard,
    merge_board,
)
from src.scrapers.company_sites.board_store import BoardStore
from src.scrapers.company_sites.company_sites_scraper import CompanySitesScraper
from src.scrapers.company_sites.types import AtsProvider

PARAMS = SearchParams(keywords=["python"], location="Singapore")


def _board(
    slug: str,
    source: BoardSource = BoardSource.DISCOVERED,
    last_read_at: datetime | None = None,
) -> CompanySiteBoard:
    """
    Build one Greenhouse board row.

    Args:
        slug: Board slug.
        source: How the board entered the list.
        last_read_at: Last successful read, or None.

    Returns:
        The board.
    """
    return CompanySiteBoard(
        provider=AtsProvider.GREENHOUSE,
        slug=slug,
        company=slug,
        source=source,
        added_at=datetime(2026, 1, 1, tzinfo=UTC),
        last_read_at=last_read_at,
    )


def _run(path: Path, answers: dict[str, int], max_boards: int = 1) -> list[str]:
    """
    Do one run on a fresh scraper, as the pipeline does each day.

    Args:
        path: Board store file.
        answers: Slug to HTTP status; 0 raises a time-out. Default is 200.
        max_boards: Boards read in the run.

    Returns:
        Slugs read in the run, in order.
    """

    def fetch(url: str) -> tuple[int, str]:
        """Answer one board call."""
        status = answers.get(url.split("/boards/")[1].split("/")[0], 200)
        if status == 0:
            raise TimeoutError("read timed out")
        return status, json.dumps({"jobs": []}) if status == 200 else ""

    scraper = CompanySitesScraper(
        store=BoardStore(path),
        fetch=fetch,
        search_fn=lambda _q: [],
        sleep=lambda _s: None,
        rate_limit=0,
        max_boards=max_boards,
    )
    return [row["slug"] for row in scraper.search(PARAMS).metadata["boards"]]


@pytest.mark.parametrize("status", [404, 500, 0])
def test_failed_board_goes_to_the_back_of_the_queue(
    tmp_path: Path, status: int
) -> None:
    """A never-read board that fails lets the older boards go next."""
    path = tmp_path / "boards.json"
    store = BoardStore(path)
    store.upsert(_board("bad"))
    store.upsert(_board("good", last_read_at=datetime(2026, 1, 5, tzinfo=UTC)))
    assert _run(path, {"bad": status}) == ["bad"]
    assert _run(path, {"bad": status}) == ["good"]
    assert _run(path, {"bad": status}) == ["bad"]


def test_board_is_not_read_after_repeated_404(tmp_path: Path) -> None:
    """After the limit, a missing board takes no slot, also when found again."""
    path = tmp_path / "boards.json"
    BoardStore(path).upsert(_board("gone"))
    for _ in range(NOT_FOUND_LIMIT):
        assert _run(path, {"gone": 404}) == ["gone"]
    assert _run(path, {"gone": 404}) == []
    BoardStore(path).upsert(_board("gone"))
    assert _run(path, {"gone": 404}) == []


def test_other_errors_do_not_retire_a_board(tmp_path: Path) -> None:
    """A server error can be temporary, so the board stays in the queue."""
    path = tmp_path / "boards.json"
    BoardStore(path).upsert(_board("busy"))
    for _ in range(NOT_FOUND_LIMIT + 1):
        assert _run(path, {"busy": 500}) == ["busy"]


def test_success_clears_the_404_count(tmp_path: Path) -> None:
    """Only 404 answers in a row count."""
    path = tmp_path / "boards.json"
    BoardStore(path).upsert(_board("back"))
    _run(path, {"back": 404})
    _run(path, {})
    row = BoardStore(path).list_boards()[0]
    assert row.not_found_count == 0
    assert row.last_failed_at is None
    assert row.last_read_at is not None


def test_target_board_is_always_read(tmp_path: Path) -> None:
    """The user chose the target boards, so they are never dropped."""
    path = tmp_path / "boards.json"
    BoardStore(path).upsert(_board("mine", source=BoardSource.TARGET))
    for _ in range(NOT_FOUND_LIMIT + 1):
        assert _run(path, {"mine": 404}) == ["mine"]


def test_old_store_rows_load_without_the_new_fields() -> None:
    """A file from an earlier version has no failure fields."""
    payload = _board("old").to_dict()
    del payload["last_failed_at"], payload["not_found_count"]
    board = CompanySiteBoard.from_dict(payload)
    assert board is not None
    assert board.last_failed_at is None
    assert board.not_found_count == 0


def test_merge_keeps_the_failure_record() -> None:
    """Finding a failed board again does not reset its record."""
    when = datetime(2026, 2, 1, tzinfo=UTC)
    failed = replace(_board("x"), last_failed_at=when, not_found_count=2)
    merged = merge_board(failed, _board("x", source=BoardSource.LEARNED))
    assert merged.last_failed_at == when
    assert merged.not_found_count == 2
