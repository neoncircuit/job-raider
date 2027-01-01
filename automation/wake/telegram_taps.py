#!/usr/bin/env python3
"""
Attach Applied buttons to a digest Telegram message and record taps.

Runs with the backend virtualenv. The bot token lives outside the repository.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import http.client
import json
import logging
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

logger = logging.getLogger("telegram_taps")

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "apps" / "backend-py"
STATE_DIR = Path(
    os.environ.get(
        "TELEGRAM_TAPS_STATE_DIR", REPO_ROOT / "automation" / "wake" / "state"
    )
)
STATE_FILE = STATE_DIR / "taps.json"
LOCK_FILE = STATE_DIR / "taps.lock"
SENT_RETENTION_DAYS = 60
BUTTONS_PER_ROW = 5
LONG_POLL_SEC = 50
AP_PREFIX = "ap:"
UNDO_PREFIX = "ud:"
SENT_PREFIX = "st:"
SINGAPORE = ZoneInfo("Asia/Singapore")
ERROR_WAIT_START = 1.0
ERROR_WAIT_MAX = 60.0
NETWORK_ERRORS = (
    TimeoutError,
    http.client.HTTPException,
    OSError,
    urllib.error.URLError,
    urllib.error.HTTPError,
)


def _config_home() -> Path:
    """
    Return the user configuration folder.

    Returns:
        Path to the configuration folder.
    """
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def token_file_path() -> Path:
    """
    Return the bot token file path.

    Returns:
        Path to the token file.
    """
    return Path(
        os.environ.get(
            "TELEGRAM_BOT_TOKEN_FILE",
            _config_home() / "job-raider" / "telegram-bot-token",
        )
    )


def _read_token() -> Optional[str]:
    """
    Read the bot token from its file.

    Returns:
        The token, or None when the file is missing or empty.
    """
    path = token_file_path()
    if not path.is_file():
        logger.error("telegram bot token file is missing")
        return None
    token = path.read_text(encoding="utf-8").strip()
    if not token:
        logger.error("telegram bot token file is empty")
        return None
    return token


def _api_root() -> str:
    """
    Return the Job Raider API root URL.

    Returns:
        Base URL without a trailing slash.
    """
    return os.environ.get("JOB_RAIDER_API_BASE", "http://127.0.0.1:8000").rstrip("/")


def _telegram_api_base() -> str:
    """
    Return the Telegram Bot API root, including ``/bot``.

    Returns:
        Base URL without a trailing slash.
    """
    return os.environ.get("TELEGRAM_API_BASE", "https://api.telegram.org/bot").rstrip(
        "/"
    )


def listings_dir() -> Path:
    """
    Return the absolute listings folder of the backend.

    Returns:
        Path to the catalog folder.
    """
    override = os.environ.get("JOB_RAIDER_LISTINGS_DIR", "").strip()
    if override:
        return Path(override)
    return BACKEND_ROOT / "data" / "listings"


def singapore_today() -> str:
    """
    Return today's date in Singapore.

    Returns:
        ISO date string.
    """
    return datetime.now(SINGAPORE).date().isoformat()


def utf16_len(text: str) -> int:
    """
    Return the length of a string in UTF-16 code units.

    Args:
        text: Unicode text.

    Returns:
        Length Telegram uses for entity offsets.
    """
    return len(text.encode("utf-16-le")) // 2


def count_numbered_jobs(text: str) -> int:
    """
    Count job blocks in a digest message.

    Args:
        text: Plain Telegram message text.

    Returns:
        Number of numbered job blocks.
    """
    blocks = [block for block in text.split("\n\n") if block.strip()]
    count = 0
    for block in blocks:
        first_line = block.strip().split("\n", 1)[0]
        if re.match(r"^\d+\.\s", first_line):
            count += 1
    return count


def _message_should_skip_buttons(text: str) -> bool:
    """
    Return whether a digest message must not get buttons.

    Args:
        text: Plain message text.

    Returns:
        True when the message has no jobs to mark.
    """
    lowered = text.lower()
    if "no new jobs today" in lowered:
        return True
    if "start make app" in lowered:
        return True
    if "backend is not running" in lowered:
        return True
    return False


def _entry_key(entry: Dict[str, Any]) -> Tuple[int, int]:
    """
    Return the message id and job number of an entry.

    Args:
        entry: One saved tap.

    Returns:
        Tuple of message id and job number.
    """
    return int(entry.get("message_id") or 0), int(entry.get("job_number") or 0)


def build_inline_keyboard(
    job_count: int,
    entries: Sequence[Dict[str, Any]],
    message_id: int,
) -> Dict[str, Any]:
    """
    Build Applied / Undo / Sent buttons for one digest message.

    Args:
        job_count: Number of jobs in the message.
        entries: Saved taps.
        message_id: Telegram message id of this digest.

    Returns:
        Telegram inline_keyboard markup dict.
    """
    by_number: Dict[int, Dict[str, Any]] = {}
    for entry in entries:
        mid, number = _entry_key(entry)
        if mid == int(message_id):
            by_number[number] = entry
    buttons: List[Dict[str, str]] = []
    for number in range(1, job_count + 1):
        entry = by_number.get(number)
        if entry and entry.get("sent"):
            buttons.append(
                {"text": f"Sent {number}", "callback_data": f"{SENT_PREFIX}{number}"}
            )
        elif entry:
            buttons.append(
                {"text": f"Undo {number}", "callback_data": f"{UNDO_PREFIX}{number}"}
            )
        else:
            buttons.append(
                {"text": f"Applied {number}", "callback_data": f"{AP_PREFIX}{number}"}
            )
    rows: List[List[Dict[str, str]]] = []
    row: List[Dict[str, str]] = []
    for button in buttons:
        row.append(button)
        if len(row) >= BUTTONS_PER_ROW:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return {"inline_keyboard": rows}


@dataclass
class JobBlock:
    """One job extracted from a digest message."""

    number: int
    title: str
    company: str
    listing_url: str


def parse_job_block(
    message_text: str,
    entities: Sequence[Dict[str, Any]],
    job_number: int,
) -> Optional[JobBlock]:
    """
    Read one job from a digest message.

    Args:
        message_text: Plain Telegram message text.
        entities: Entity metadata from Telegram.
        job_number: The 1-based job index.

    Returns:
        Parsed job fields or None when the block is missing.
    """
    blocks = [b for b in message_text.split("\n\n") if b.strip()]
    target: Optional[str] = None
    for block in blocks:
        first = block.strip().split("\n", 1)[0]
        match = re.match(rf"^{job_number}\.\s+", first)
        if match:
            target = block
            break
    if target is None:
        return None
    lines = target.split("\n")
    title_line = lines[0].strip()
    title = re.sub(rf"^{job_number}\.\s+", "", title_line).strip()
    company = lines[1].strip() if len(lines) > 1 else ""
    block_start = (
        utf16_len(message_text.split(target, 1)[0]) if target in message_text else 0
    )
    block_end = block_start + utf16_len(target)
    listing_url = ""
    for entity in entities:
        if entity.get("type") != "text_link":
            continue
        offset = int(entity.get("offset", 0))
        if block_start <= offset < block_end:
            listing_url = str(entity.get("url", ""))
            break
    return JobBlock(
        number=job_number, title=title, company=company, listing_url=listing_url
    )


def _empty_state() -> Dict[str, Any]:
    """
    Return a new empty tap state.

    Returns:
        State dict.
    """
    return {
        "permitted_chat_id": None,
        "last_update_id": 0,
        "entries": [],
        "messages": {},
    }


@contextmanager
def _state_lock() -> Iterator[None]:
    """
    Hold the exclusive lock of the tap state file.

    Yields:
        None.
    """
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    handle = open(LOCK_FILE, "a+", encoding="utf-8")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


def _load_state_unlocked() -> Dict[str, Any]:
    """
    Read the tap state. Keep a damaged file under a new name.

    Returns:
        State dict.
    """
    if not STATE_FILE.is_file():
        return _empty_state()
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        damaged = STATE_FILE.with_name(f"taps.json.damaged-{stamp}")
        try:
            STATE_FILE.replace(damaged)
        except OSError:
            logger.error("tap state file is corrupt")
        else:
            logger.error("tap state file is corrupt; kept a copy")
        return _empty_state()
    if not isinstance(data, dict):
        return _empty_state()
    data.setdefault("entries", [])
    data.setdefault("last_update_id", 0)
    data.setdefault("permitted_chat_id", None)
    data.setdefault("messages", {})
    return data


def _save_state_unlocked(data: Dict[str, Any]) -> None:
    """
    Write the tap state in one atomic replace.

    Args:
        data: State dict.
    """
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=STATE_DIR, prefix="taps-", suffix=".json")
    path = Path(tmp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(path, STATE_FILE)
    finally:
        if path.exists():
            path.unlink(missing_ok=True)


def _prune_entries(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Drop sent entries older than the retention window.

    Args:
        entries: Saved taps.

    Returns:
        Entries to keep.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=SENT_RETENTION_DAYS)
    kept: List[Dict[str, Any]] = []
    for entry in entries:
        if not entry.get("sent"):
            kept.append(entry)
            continue
        sent_at = entry.get("sent_at")
        if not sent_at:
            kept.append(entry)
            continue
        try:
            when = datetime.fromisoformat(str(sent_at))
        except ValueError:
            kept.append(entry)
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if when >= cutoff:
            kept.append(entry)
    return kept


class TelegramClient:
    """Minimal Telegram Bot API client with redacted logging."""

    def __init__(self, token: str, api_base: Optional[str] = None) -> None:
        """
        Build a client.

        Args:
            token: Bot token.
            api_base: Optional API root that already ends with ``/bot``.
        """
        self._token = token
        base = (api_base or _telegram_api_base()).rstrip("/")
        self._root = f"{base}/{token}"

    def post(self, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Call a Telegram Bot API method.

        Args:
            method: Method name without path prefix.
            payload: JSON body.

        Returns:
            Parsed response body.

        Raises:
            OSError: On network failure.
            urllib.error.HTTPError: On HTTP failure.
            http.client.HTTPException: On a broken HTTP reply.
        """
        url = f"{self._root}/{method}"
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                request, timeout=LONG_POLL_SEC + 10
            ) as response:
                status = response.status
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            logger.warning("POST %s HTTP %s", method, exc.code)
            raise
        except NETWORK_ERRORS as exc:
            logger.warning("POST %s failed", method)
            raise OSError("telegram request failed") from exc
        logger.info("POST %s HTTP %s", method, status)
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return dict(parsed) if isinstance(parsed, dict) else {}


def _extract_message(payload: Any) -> Optional[Dict[str, Any]]:
    """
    Accept a bare message dict or common n8n webhook shapes.

    Args:
        payload: Parsed webhook reply.

    Returns:
        Telegram message dict, or None.
    """
    if isinstance(payload, list) and payload:
        payload = payload[0]
    if isinstance(payload, dict) and "json" in payload:
        payload = payload["json"]
    if isinstance(payload, dict) and "result" in payload:
        result = payload["result"]
        if isinstance(result, dict):
            payload = result
    if not isinstance(payload, dict):
        return None
    if "message_id" in payload and "chat" in payload:
        return payload
    if "message" in payload and isinstance(payload["message"], dict):
        return payload["message"]
    return None


def cmd_attach(reply_path: Path) -> int:
    """
    Attach Applied buttons to a digest message described by a webhook reply file.

    Args:
        reply_path: JSON file written by morning.sh.

    Returns:
        Process exit code.
    """
    token = _read_token()
    if token is None:
        return 0
    try:
        payload = json.loads(reply_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        logger.error("digest reply file is not valid JSON")
        return 0
    message = _extract_message(payload)
    if message is None:
        logger.error("digest reply has no Telegram message")
        return 0
    text = str(message.get("text") or "")
    if _message_should_skip_buttons(text):
        return 0
    job_count = count_numbered_jobs(text)
    if job_count < 1:
        return 0
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = message.get("message_id")
    if chat_id is None or message_id is None:
        logger.error("digest reply is missing chat or message id")
        return 0
    with _state_lock():
        state = _load_state_unlocked()
        state["permitted_chat_id"] = chat_id
        messages = state.setdefault("messages", {})
        messages[str(message_id)] = {
            "chat_id": chat_id,
            "job_count": job_count,
        }
        keyboard = build_inline_keyboard(
            job_count, state.get("entries", []), int(message_id)
        )
        _save_state_unlocked(state)
    client = TelegramClient(token)
    try:
        client.post(
            "editMessageReplyMarkup",
            {
                "chat_id": chat_id,
                "message_id": message_id,
                "reply_markup": keyboard,
            },
        )
    except NETWORK_ERRORS:
        return 0
    return 0


def _find_entry(
    entries: List[Dict[str, Any]], message_id: int, job_number: int
) -> Optional[Dict[str, Any]]:
    """
    Find the entry for one message and job number.

    Args:
        entries: Saved taps.
        message_id: Telegram message id.
        job_number: Job index in that message.

    Returns:
        The entry, or None.
    """
    for entry in entries:
        mid, number = _entry_key(entry)
        if mid == int(message_id) and number == int(job_number):
            return entry
    return None


def _apply_tap(
    state: Dict[str, Any],
    job: JobBlock,
    update_id: int,
    message_id: int,
) -> str:
    """
    Save a tap, or refuse a job that is already sent.

    Args:
        state: Current tap state.
        job: Parsed job block.
        update_id: Telegram update id.
        message_id: Digest message id.

    Returns:
        Answer text for the user.
    """
    entries: List[Dict[str, Any]] = state.setdefault("entries", [])
    existing = _find_entry(entries, message_id, job.number)
    if existing and existing.get("sent"):
        return "Already sent to Job Raider; change it in the app."
    payload = {
        "entry_id": hashlib.sha256(
            f"{message_id}:{job.number}:{job.listing_url}:{time.time()}".encode()
        ).hexdigest()[:16],
        "message_id": message_id,
        "job_number": job.number,
        "job_title": job.title,
        "company": job.company,
        "source_url": job.listing_url,
        "application_date": singapore_today(),
        "sent": False,
        "update_id": update_id,
    }
    if existing:
        existing.update(payload)
    else:
        entries.append(payload)
    return f"Recorded job {job.number}."


def _undo_tap(state: Dict[str, Any], message_id: int, job_number: int) -> str:
    """
    Remove an unsent tap for one message and job number.

    Args:
        state: Current tap state.
        message_id: Digest message id.
        job_number: Job index.

    Returns:
        Answer text for the user.
    """
    entries: List[Dict[str, Any]] = state.setdefault("entries", [])
    target = _find_entry(entries, message_id, job_number)
    if target is None:
        return f"Removed job {job_number}."
    if target.get("sent"):
        return "Already sent to Job Raider; change it in the app."
    entries.remove(target)
    return f"Removed job {job_number}."


def _refresh_keyboard(
    client: TelegramClient,
    message: Dict[str, Any],
    state: Dict[str, Any],
) -> None:
    """
    Update the buttons of one digest message.

    Args:
        client: Telegram client.
        message: Message dict from the tap.
        state: Current tap state.
    """
    text = str(message.get("text") or "")
    job_count = count_numbered_jobs(text)
    if job_count < 1:
        return
    message_id = int(message.get("message_id") or 0)
    keyboard = build_inline_keyboard(job_count, state.get("entries", []), message_id)
    try:
        client.post(
            "editMessageReplyMarkup",
            {
                "chat_id": message["chat"]["id"],
                "message_id": message["message_id"],
                "reply_markup": keyboard,
            },
        )
    except NETWORK_ERRORS:
        return


def _answer(client: TelegramClient, query_id: Any, text: str, alert: bool) -> None:
    """
    Answer a callback query.

    Args:
        client: Telegram client.
        query_id: Callback query id.
        text: Short answer.
        alert: Whether to show an alert.
    """
    payload: Dict[str, Any] = {"callback_query_id": query_id, "text": text}
    if alert:
        payload["show_alert"] = True
    try:
        client.post("answerCallbackQuery", payload)
    except NETWORK_ERRORS:
        return


def _handle_callback(
    client: TelegramClient,
    query: Dict[str, Any],
    update_id: int,
) -> None:
    """
    Apply one tap. Save state before any Telegram call.

    Args:
        client: Telegram client.
        query: Callback query dict.
        update_id: Telegram update id.
    """
    data = str(query.get("data") or "")
    message = query.get("message")
    answer = "Saved."
    alert = False
    refresh_message: Optional[Dict[str, Any]] = None
    with _state_lock():
        state = _load_state_unlocked()
        last_id = int(state.get("last_update_id", 0))
        if update_id <= last_id:
            return
        permitted = state.get("permitted_chat_id")
        if not isinstance(message, dict):
            state["last_update_id"] = update_id
            _save_state_unlocked(state)
            answer = "This digest is too old. Mark the job in the app."
            alert = True
        else:
            chat_id = (message.get("chat") or {}).get("id")
            if permitted is None or chat_id != permitted:
                state["last_update_id"] = update_id
                _save_state_unlocked(state)
                return
            text = str(message.get("text") or "")
            entities = message.get("entities") or []
            message_id = int(message.get("message_id") or 0)
            if data.startswith(AP_PREFIX) or data.startswith(SENT_PREFIX):
                prefix = AP_PREFIX if data.startswith(AP_PREFIX) else SENT_PREFIX
                try:
                    number = int(data[len(prefix) :])
                except ValueError:
                    state["last_update_id"] = update_id
                    _save_state_unlocked(state)
                    return
                parsed = parse_job_block(text, entities, number)
                if parsed is None:
                    answer = "This digest is too old. Mark the job in the app."
                    alert = True
                else:
                    answer = _apply_tap(state, parsed, update_id, message_id)
                refresh_message = message
            elif data.startswith(UNDO_PREFIX):
                try:
                    number = int(data[len(UNDO_PREFIX) :])
                except ValueError:
                    state["last_update_id"] = update_id
                    _save_state_unlocked(state)
                    return
                answer = _undo_tap(state, message_id, number)
                refresh_message = message
            else:
                state["last_update_id"] = update_id
                _save_state_unlocked(state)
                return
            state["last_update_id"] = update_id
            _save_state_unlocked(state)
            snapshot = dict(state)
    if refresh_message is not None:
        _refresh_keyboard(client, refresh_message, snapshot)
    _answer(client, query.get("id"), answer, alert)


def _poll_updates(
    client: TelegramClient, offset: int, *, once: bool
) -> List[Dict[str, Any]]:
    """
    Call getUpdates.

    Args:
        client: Telegram client.
        offset: Next update id.
        once: When true, do not wait.

    Returns:
        Update dicts.

    Raises:
        OSError: On network failure.
    """
    payload: Dict[str, Any] = {
        "timeout": 0 if once else LONG_POLL_SEC,
        "allowed_updates": ["callback_query"],
    }
    if offset:
        payload["offset"] = offset
    body = client.post("getUpdates", payload)
    result = body.get("result")
    if not isinstance(result, list):
        logger.warning("POST getUpdates failed")
        raise OSError("telegram getUpdates reply is not valid")
    return [dict(item) for item in result if isinstance(item, dict)]


def cmd_listen(*, once: bool = False) -> int:
    """
    Listen for Applied / Undo taps via long polling.

    Args:
        once: When true, poll once (for tests).

    Returns:
        Process exit code.
    """
    token = _read_token()
    if token is None:
        return 0
    client = TelegramClient(token)
    error_wait = ERROR_WAIT_START
    while True:
        with _state_lock():
            state = _load_state_unlocked()
            offset = int(state.get("last_update_id", 0)) + 1
        try:
            updates = _poll_updates(client, offset, once=once)
        except NETWORK_ERRORS:
            if once:
                return 0
            time.sleep(error_wait)
            error_wait = min(error_wait * 1.5, ERROR_WAIT_MAX)
            continue
        error_wait = ERROR_WAIT_START
        for update in updates:
            update_id = int(update.get("update_id", 0))
            query = update.get("callback_query")
            if isinstance(query, dict):
                _handle_callback(client, query, update_id)
            else:
                _save_update_id(update_id)
        if once:
            return 0


def _save_update_id(update_id: int) -> None:
    """
    Save the id of an update that the program does not use.

    Args:
        update_id: Telegram update id.
    """
    with _state_lock():
        state = _load_state_unlocked()
        if update_id > int(state.get("last_update_id", 0)):
            state["last_update_id"] = update_id
            _save_state_unlocked(state)


def _catalog_ids_by_url() -> Dict[str, str]:
    """
    Read the job catalog one time and map listing URL to job id.

    Returns:
        Mapping of normalised URL to job id. Empty when the catalog cannot be read.
    """
    backend_root = BACKEND_ROOT
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))
    try:
        from src.scrapers.storage import JobListingStorage

        catalog = JobListingStorage(storage_dir=str(listings_dir())).load_catalog()
    except Exception:
        logger.error("job catalog cannot be read")
        return {}
    mapping: Dict[str, str] = {}
    for listing in catalog.values():
        if listing.source_url:
            mapping[str(listing.source_url).rstrip("/")] = listing.job_id
    return mapping


def _hash_job_id(url: str) -> str:
    """
    Build a fallback job id from a listing URL.

    Args:
        url: Listing URL.

    Returns:
        Id that starts with ``telegram-``.
    """
    digest = hashlib.sha256(url.rstrip("/").encode("utf-8")).hexdigest()[:16]
    return f"telegram-{digest}"


def _api_headers() -> Dict[str, str]:
    """
    Build headers for the Job Raider API.

    Returns:
        Header dict.
    """
    headers = {"Content-Type": "application/json"}
    api_key = os.environ.get("API_KEY", "").strip()
    if api_key:
        headers["X-API-Key"] = api_key
    return headers


def _load_api_key() -> None:
    """Load ``API_KEY`` from the backend environment file when it is unset."""
    if os.environ.get("API_KEY", "").strip():
        return
    env_path = BACKEND_ROOT / ".env"
    if not env_path.is_file():
        return
    try:
        from dotenv import dotenv_values
    except ImportError:
        logger.error("python-dotenv is not installed")
        return
    values = dotenv_values(env_path)
    key = values.get("API_KEY")
    if key:
        os.environ["API_KEY"] = str(key)


def cmd_sync() -> int:
    """
    Send unsent tap rows to POST /api/applications/external.

    Returns:
        Process exit code (always 0).
    """
    _load_api_key()
    with _state_lock():
        state = _load_state_unlocked()
        entries: List[Dict[str, Any]] = state.setdefault("entries", [])
        entries[:] = _prune_entries(entries)
        pending = [dict(entry) for entry in entries if not entry.get("sent")]
        _save_state_unlocked(state)
    if not pending:
        return 0
    catalog = _catalog_ids_by_url()
    root = _api_root()
    url = f"{root}/api/applications/external"
    sent_message_ids: List[int] = []
    snapshot: Dict[str, Any] = {}
    for entry in pending:
        source_url = str(entry.get("source_url") or "")
        normalised = source_url.rstrip("/")
        job_id = catalog.get(normalised) or (
            _hash_job_id(source_url) if source_url else str(entry.get("entry_id", ""))
        )
        payload = {
            "job_id": job_id,
            "job_title": entry.get("job_title", ""),
            "company": entry.get("company", ""),
            "application_date": entry.get("application_date"),
            "application_method": "Telegram digest",
            "metadata": {"source_url": source_url} if source_url else {},
        }
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url, data=body, headers=_api_headers(), method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status = response.status
        except urllib.error.HTTPError as exc:
            logger.warning("POST external HTTP %s", exc.code)
            continue
        except NETWORK_ERRORS:
            logger.warning("POST external failed")
            continue
        logger.info("POST external HTTP %s", status)
        if 200 <= status < 300:
            snapshot = _mark_entry_sent(entry)
            sent_message_ids.append(int(entry.get("message_id") or 0))
    message_ids = sorted({mid for mid in sent_message_ids if mid})
    if message_ids:
        token = _read_token()
        if token is not None:
            client = TelegramClient(token)
            _refresh_saved_messages(client, snapshot, message_ids)
    return 0


def _mark_entry_sent(entry: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mark one entry as sent directly after its POST.

    Args:
        entry: The entry that the backend accepted.

    Returns:
        The state after the write.
    """
    key = (
        int(entry.get("message_id") or 0),
        int(entry.get("job_number") or 0),
        str(entry.get("entry_id") or ""),
    )
    with _state_lock():
        state = _load_state_unlocked()
        now = datetime.now(timezone.utc).isoformat()
        for row in state.get("entries", []):
            row_key = (
                int(row.get("message_id") or 0),
                int(row.get("job_number") or 0),
                str(row.get("entry_id") or ""),
            )
            if row_key == key:
                row["sent"] = True
                row["sent_at"] = now
        _save_state_unlocked(state)
        return dict(state)


def _refresh_saved_messages(
    client: TelegramClient,
    state: Dict[str, Any],
    message_ids: Sequence[int],
) -> None:
    """
    Update the buttons of digest messages after a sync.

    Args:
        client: Telegram client.
        state: Tap state after the sent flags are written.
        message_ids: Message ids whose entries were marked sent.
    """
    messages = state.get("messages") or {}
    entries = state.get("entries") or []
    for message_id in message_ids:
        meta = messages.get(str(message_id))
        if not isinstance(meta, dict):
            continue
        job_count = int(meta.get("job_count") or 0)
        chat_id = meta.get("chat_id")
        if job_count < 1 or chat_id is None:
            continue
        keyboard = build_inline_keyboard(job_count, entries, int(message_id))
        try:
            client.post(
                "editMessageReplyMarkup",
                {
                    "chat_id": chat_id,
                    "message_id": int(message_id),
                    "reply_markup": keyboard,
                },
            )
        except NETWORK_ERRORS:
            continue


def main(argv: Optional[Sequence[str]] = None) -> int:
    """
    CLI entry point.

    Args:
        argv: Command-line arguments without the program name.

    Returns:
        Exit code.
    """
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="Telegram digest Applied buttons")
    sub = parser.add_subparsers(dest="command", required=True)
    attach_p = sub.add_parser("attach", help="Add inline buttons to a digest message")
    attach_p.add_argument("reply_file", type=Path)
    listen_p = sub.add_parser("listen", help="Listen for Applied taps")
    listen_p.add_argument(
        "--once", action="store_true", help="Poll once and exit (tests)"
    )
    sub.add_parser("sync", help="Send unsent taps to Job Raider")
    args = parser.parse_args(argv)
    if args.command == "attach":
        return cmd_attach(args.reply_file)
    if args.command == "listen":
        return cmd_listen(once=args.once)
    if args.command == "sync":
        return cmd_sync()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
