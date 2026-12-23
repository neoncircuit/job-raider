"""
File-backed store for company-site ATS boards (step 2).

Data lives under ``data/company_site_boards/`` (git-ignored). Tests use a
temporary path only.
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from ...utils.logger import Components, get_logger
from .board_models import CompanySiteBoard, board_key, merge_board
from .types import AtsProvider

logger = get_logger(Components.SCRAPERS)


def _atomic_write(path: Path, content: str) -> None:
    """
    Write a file atomically via a temp file and rename.

    Args:
        path: Destination file.
        content: UTF-8 text to write.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _quarantine_corrupt_store(path: Path) -> None:
    """
    Move an unreadable store file aside so a new store can start empty.

    Args:
        path: Path to the corrupt ``boards.json``.
    """
    stamp = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%S%fZ")
    dest = path.with_name(f"{path.name}.corrupt-{stamp}")
    try:
        os.replace(path, dest)
    except OSError as exc:
        logger.warning("Could not quarantine corrupt board store %s: %s", path, exc)
        return
    logger.warning("Quarantined unreadable company-site board store as %s", dest.name)


DEFAULT_STORE_PATH = Path("data/company_site_boards/boards.json")


class BoardStore:
    """
    JSON file with one object per board key (provider + slug).

    Args:
        path: Store file path; defaults to ``data/company_site_boards/boards.json``.
    """

    def __init__(self, path: Path | str = DEFAULT_STORE_PATH) -> None:
        self.path = Path(path)
        self._rows: dict[str, CompanySiteBoard] = {}
        self._lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        """Load rows from disk when the file exists."""
        if not self.path.exists():
            return
        try:
            raw_text = self.path.read_text(encoding="utf-8")
            raw = json.loads(raw_text)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Ignoring unreadable company-site board store: %s", exc)
            _quarantine_corrupt_store(self.path)
            return
        if not isinstance(raw, list):
            logger.warning("Company-site board store is not a JSON array; quarantining")
            _quarantine_corrupt_store(self.path)
            return
        for item in raw:
            if not isinstance(item, dict):
                continue
            board = CompanySiteBoard.from_dict(item)
            if board is not None:
                self._rows[board.key] = board

    def _save(self) -> None:
        """Persist all rows to disk."""
        payload = [
            b.to_dict() for b in sorted(self._rows.values(), key=lambda b: b.key)
        ]
        _atomic_write(self.path, json.dumps(payload, ensure_ascii=False, indent=2))

    def list_boards(self) -> list[CompanySiteBoard]:
        """
        Return all stored boards.

        Returns:
            Boards sorted by key.
        """
        with self._lock:
            return sorted(self._rows.values(), key=lambda b: b.key)

    def upsert(self, board: CompanySiteBoard) -> None:
        """
        Insert or merge a board record.

        Args:
            board: Row to add or merge.
        """
        with self._lock:
            existing = self._rows.get(board.key)
            if existing is None:
                self._rows[board.key] = board
            else:
                self._rows[board.key] = merge_board(existing, board)
            self._save()

    def upsert_many(self, boards: Iterable[CompanySiteBoard]) -> None:
        """
        Upsert multiple boards in one save.

        Args:
            boards: Rows to merge.
        """
        with self._lock:
            for board in boards:
                existing = self._rows.get(board.key)
                if existing is None:
                    self._rows[board.key] = board
                else:
                    self._rows[board.key] = merge_board(existing, board)
            self._save()

    def mark_last_read(
        self, provider: AtsProvider, slug: str, when: datetime | None = None
    ) -> bool:
        """
        Record a successful read of one board, and clear its failure record.

        Args:
            provider: ATS provider.
            slug: Board slug as stored.
            when: Timestamp (UTC now when None).

        Returns:
            True when the board existed and was updated.
        """
        with self._lock:
            key = board_key(provider, slug)
            row = self._rows.get(key)
            if row is None:
                return False
            ts = when or datetime.now(tz=UTC)
            self._rows[key] = replace(
                row, last_read_at=ts, last_failed_at=None, not_found_count=0
            )
            self._save()
            return True

    def mark_failed(self, provider: AtsProvider, slug: str, *, not_found: bool) -> bool:
        """
        Record a failed read of one board.

        Args:
            provider: ATS provider.
            slug: Board slug as stored.
            not_found: True when the board answered HTTP 404. Any other
                failure sets the count of 404 answers back to 0.

        Returns:
            True when the board existed and was updated.
        """
        with self._lock:
            key = board_key(provider, slug)
            row = self._rows.get(key)
            if row is None:
                return False
            self._rows[key] = replace(
                row,
                last_failed_at=datetime.now(tz=UTC),
                not_found_count=row.not_found_count + 1 if not_found else 0,
            )
            self._save()
            return True
