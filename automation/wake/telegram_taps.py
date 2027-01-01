#!/usr/bin/env python3
"""
Attach Applied buttons to a digest Telegram message and record taps.

Runs with the backend virtualenv. The bot token lives outside the repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import resource
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger("telegram_taps")

REPO_ROOT = Path(__file__).resolve().parents[2]
STATE_DIR = Path(
    os.environ.get("TELEGRAM_TAPS_STATE_DIR", REPO_ROOT / "automation" / "wake/state")
)
STATE_FILE = STATE_DIR / "taps.json"
SENT_RETENTION_DAYS = 60
BUTTONS_PER_ROW = 5
LONG_POLL_SEC = 50
AP_PREFIX = "ap:"
UNDO_PREFIX = "ud:"


def _config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def token_file_path() -> Path:
    """Return the bot token file path."""
    return Path(
        os.environ.get(
            "TELEGRAM_BOT_TOKEN_FILE",
            _config_home() / "job-raider" / "telegram-bot-token",
        )
    )


def _read_token() -> Optional[str]:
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
    return os.environ.get("JOB_RAIDER_API_BASE", "http://127.0.0.1:8000").rstrip("/")


def _telegram_api_base() -> str:
    return os.environ.get("TELEGRAM_API_BASE", "https://api.telegram.org/bot").rstrip(
        "/"
    )


def utf16_len(text: str) -> int:
    """
    Return the length of a string in UTF-16 code units.

    Args:
        text: Unicode text.

    Returns:
        Length Telegram uses for entity offsets.
    """
    return len(text.encode("utf-16-le")) // 2


def utf16_slice(text: str, start: int, end: int) -> str:
    """
    Slice text by UTF-16 code unit offsets.

    Args:
        text: Full message text.
        start: Start offset in UTF-16 units.
        end: End offset in UTF-16 units.

    Returns:
        The substring.
    """
    encoded = text.encode("utf-16-le")
    byte_start = start * 2
    byte_end = end * 2
    return encoded[byte_start:byte_end].decode("utf-16-le")


class _TelegramHtmlParser(HTMLParser):
    """Convert digest HTML to Telegram text and entities."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text = ""
        self.entities: List[Dict[str, Any]] = []
        self._bold_start: Optional[int] = None
        self._link_href: Optional[str] = None
        self._link_start: Optional[int] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "b":
            self._bold_start = utf16_len(self.text)
        elif tag == "a":
            href = dict(attrs).get("href")
            if href:
                self._link_href = href
                self._link_start = utf16_len(self.text)

    def handle_endtag(self, tag: str) -> None:
        if tag == "b" and self._bold_start is not None:
            length = utf16_len(self.text) - self._bold_start
            if length > 0:
                self.entities.append(
                    {"type": "bold", "offset": self._bold_start, "length": length}
                )
            self._bold_start = None
        elif tag == "a" and self._link_start is not None and self._link_href:
            length = utf16_len(self.text) - self._link_start
            if length > 0:
                self.entities.append(
                    {
                        "type": "text_link",
                        "offset": self._link_start,
                        "length": length,
                        "url": self._link_href,
                    }
                )
            self._link_href = None
            self._link_start = None

    def handle_data(self, data: str) -> None:
        self.text += data


def html_to_telegram_message(html_text: str) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Convert digest HTML to Telegram plain text and entities.

    Args:
        html_text: HTML from the digest formatter.

    Returns:
        Plain text and entity metadata.
    """
    parser = _TelegramHtmlParser()
    parser.feed(html_text)
    parser.close()
    return parser.text, parser.entities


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
    lowered = text.lower()
    if "no new jobs today" in lowered:
        return True
    if "start make app" in lowered:
        return True
    if "backend is not running" in lowered:
        return True
    return False


def build_inline_keyboard(
    job_count: int, undo_numbers: Optional[Sequence[int]] = None
) -> Dict[str, Any]:
    """
    Build Applied / Undo inline keyboard for a digest.

    Args:
        job_count: Number of jobs in the message.
        undo_numbers: Job numbers that already have a local tap.

    Returns:
        Telegram inline_keyboard markup dict.
    """
    undo_set = set(undo_numbers or [])
    buttons: List[Dict[str, str]] = []
    for number in range(1, job_count + 1):
        if number in undo_set:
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
    block_urls: List[str] = []
    for entity in entities:
        if entity.get("type") != "text_link":
            continue
        offset = int(entity.get("offset", 0))
        if block_start <= offset < block_end:
            block_urls.append(str(entity.get("url", "")))
    listing_url = ""
    for url in block_urls:
        if "careers" not in url.lower():
            listing_url = url
            break
    if not listing_url and block_urls:
        listing_url = block_urls[0]
    return JobBlock(
        number=job_number, title=title, company=company, listing_url=listing_url
    )


def _load_state() -> Dict[str, Any]:
    if not STATE_FILE.is_file():
        return {"permitted_chat_id": None, "last_update_id": 0, "entries": []}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        logger.error("tap state file is corrupt")
        return {"permitted_chat_id": None, "last_update_id": 0, "entries": []}
    if not isinstance(data, dict):
        return {"permitted_chat_id": None, "last_update_id": 0, "entries": []}
    data.setdefault("entries", [])
    data.setdefault("last_update_id", 0)
    return data


def _save_state(data: Dict[str, Any]) -> None:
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
        self._token = token
        base = (api_base or _telegram_api_base()).rstrip("/")
        if base.endswith("/bot"):
            self._root = f"{base}/{token}"
        else:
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
            urllib.error.HTTPError: On HTTP failure.
            urllib.error.URLError: On network failure.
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
            status = exc.code
            raw = exc.read().decode("utf-8", errors="replace")
            logger.warning("POST %s HTTP %s", method, status)
            raise
        except urllib.error.URLError as exc:
            logger.warning("POST %s failed: %s", method, exc.reason)
            raise
        logger.info("POST %s HTTP %s", method, status)
        try:
            return dict(json.loads(raw))
        except json.JSONDecodeError:
            return {}


def _extract_message(payload: Any) -> Optional[Dict[str, Any]]:
    """Accept a bare message dict or common n8n webhook shapes."""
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
    state = _load_state()
    state["permitted_chat_id"] = chat_id
    undo_numbers = [
        int(entry["job_number"])
        for entry in state.get("entries", [])
        if not entry.get("sent")
    ]
    keyboard = build_inline_keyboard(job_count, undo_numbers=undo_numbers)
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
    except (urllib.error.HTTPError, urllib.error.URLError):
        return 0
    _save_state(state)
    return 0


def _entry_for_number(
    entries: List[Dict[str, Any]], job_number: int
) -> Optional[Dict[str, Any]]:
    for entry in entries:
        if int(entry.get("job_number", -1)) == job_number:
            return entry
    return None


def _apply_tap(
    state: Dict[str, Any],
    job: JobBlock,
    update_id: int,
) -> None:
    entries: List[Dict[str, Any]] = state.setdefault("entries", [])
    existing = _entry_for_number(entries, job.number)
    payload = {
        "entry_id": hashlib.sha256(
            f"{job.number}:{job.listing_url}:{time.time()}".encode()
        ).hexdigest()[:16],
        "job_number": job.number,
        "job_title": job.title,
        "company": job.company,
        "source_url": job.listing_url,
        "application_date": datetime.now(timezone.utc).date().isoformat(),
        "sent": False,
        "update_id": update_id,
    }
    if existing:
        existing.update(payload)
    else:
        entries.append(payload)


def _undo_tap(state: Dict[str, Any], job_number: int) -> bool:
    entries: List[Dict[str, Any]] = state.setdefault("entries", [])
    target = _entry_for_number(entries, job_number)
    if target is None:
        return False
    if target.get("sent"):
        return False
    entries.remove(target)
    return True


def _refresh_keyboard(
    client: TelegramClient,
    message: Dict[str, Any],
    state: Dict[str, Any],
) -> None:
    text = str(message.get("text") or "")
    job_count = count_numbered_jobs(text)
    if job_count < 1:
        return
    undo_numbers = [
        int(entry["job_number"])
        for entry in state.get("entries", [])
        if not entry.get("sent")
    ]
    keyboard = build_inline_keyboard(job_count, undo_numbers=undo_numbers)
    try:
        client.post(
            "editMessageReplyMarkup",
            {
                "chat_id": message["chat"]["id"],
                "message_id": message["message_id"],
                "reply_markup": keyboard,
            },
        )
    except (urllib.error.HTTPError, urllib.error.URLError):
        return


def _handle_callback(
    client: TelegramClient,
    state: Dict[str, Any],
    query: Dict[str, Any],
    update_id: int,
) -> None:
    last_id = int(state.get("last_update_id", 0))
    if update_id <= last_id:
        return
    permitted = state.get("permitted_chat_id")
    data = str(query.get("data") or "")
    message = query.get("message")
    if not isinstance(message, dict):
        try:
            client.post(
                "answerCallbackQuery",
                {
                    "callback_query_id": query.get("id"),
                    "text": "This digest is too old. Mark the job in the app.",
                    "show_alert": True,
                },
            )
        except (urllib.error.HTTPError, urllib.error.URLError):
            pass
        state["last_update_id"] = update_id
        return
    chat_id = (message.get("chat") or {}).get("id")
    if permitted is None and chat_id is not None:
        state["permitted_chat_id"] = chat_id
        permitted = chat_id
    if permitted is not None and chat_id != permitted:
        state["last_update_id"] = update_id
        _save_state(state)
        return
    text = str(message.get("text") or "")
    entities = message.get("entities") or []
    answer = "Saved."
    if data.startswith(AP_PREFIX):
        try:
            number = int(data[len(AP_PREFIX) :])
        except ValueError:
            state["last_update_id"] = update_id
            return
        parsed = parse_job_block(text, entities, number)
        if parsed is None:
            answer = "This digest is too old. Mark the job in the app."
        else:
            _apply_tap(state, parsed, update_id)
            answer = f"Recorded job {number}."
    elif data.startswith(UNDO_PREFIX):
        try:
            number = int(data[len(UNDO_PREFIX) :])
        except ValueError:
            state["last_update_id"] = update_id
            return
        if _undo_tap(state, number):
            answer = f"Removed job {number}."
        else:
            answer = "Already sent to Job Raider; change it in the app."
    _save_state(state)
    _refresh_keyboard(client, message, state)
    try:
        client.post(
            "answerCallbackQuery",
            {
                "callback_query_id": query.get("id"),
                "text": answer,
            },
        )
    except (urllib.error.HTTPError, urllib.error.URLError):
        pass
    state["last_update_id"] = update_id
    _save_state(state)


def _poll_updates(
    client: TelegramClient, offset: int, *, once: bool
) -> List[Dict[str, Any]]:
    payload: Dict[str, Any] = {
        "timeout": 0 if once else LONG_POLL_SEC,
        "allowed_updates": ["callback_query"],
    }
    if offset:
        payload["offset"] = offset
    try:
        body = client.post("getUpdates", payload)
    except (urllib.error.HTTPError, urllib.error.URLError):
        return []
    result = body.get("result")
    if not isinstance(result, list):
        return []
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
    backoff = 1.0
    while True:
        state = _load_state()
        offset = int(state.get("last_update_id", 0)) + 1
        updates = _poll_updates(client, offset, once=once)
        for update in updates:
            update_id = int(update.get("update_id", 0))
            query = update.get("callback_query")
            if isinstance(query, dict):
                _handle_callback(client, state, query, update_id)
        if once:
            return 0
        if not updates:
            backoff = min(backoff * 1.5, 60.0)
            time.sleep(backoff)
        else:
            backoff = 1.0


def _job_id_for_url(url: str) -> str:
    backend_root = REPO_ROOT / "apps" / "backend-py"
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))
    from src.scrapers.storage import JobListingStorage

    catalog = JobListingStorage().load_catalog()
    normalized = url.rstrip("/")
    for listing in catalog.values():
        if listing.source_url and str(listing.source_url).rstrip("/") == normalized:
            return listing.job_id
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    return f"telegram-{digest}"


def _api_headers() -> Dict[str, str]:
    headers = {"Content-Type": "application/json"}
    api_key = os.environ.get("API_KEY", "").strip()
    if api_key:
        headers["X-API-Key"] = api_key
    return headers


def _load_backend_env() -> None:
    backend_root = REPO_ROOT / "apps" / "backend-py"
    env_path = backend_root / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key and key not in os.environ:
            trimmed = value.strip()
            if trimmed.startswith('"') and trimmed.endswith('"'):
                trimmed = trimmed[1:-1]
            elif trimmed.startswith("'") and trimmed.endswith("'"):
                trimmed = trimmed[1:-1]
            os.environ[key] = trimmed


def cmd_sync() -> int:
    """
    Send unsent tap rows to POST /api/applications/external.

    Returns:
        Process exit code (always 0).
    """
    _load_backend_env()
    state = _load_state()
    entries: List[Dict[str, Any]] = state.setdefault("entries", [])
    entries[:] = _prune_entries(entries)
    root = _api_root()
    url = f"{root}/api/applications/external"
    changed = False
    for entry in entries:
        if entry.get("sent"):
            continue
        source_url = str(entry.get("source_url") or "")
        job_id = (
            _job_id_for_url(source_url) if source_url else entry.get("entry_id", "")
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
            status = exc.code
            logger.warning("POST external HTTP %s", status)
            continue
        except urllib.error.URLError as exc:
            logger.warning("POST external failed: %s", exc.reason)
            continue
        logger.info("POST external HTTP %s", status)
        if 200 <= status < 300:
            entry["sent"] = True
            entry["sent_at"] = datetime.now(timezone.utc).isoformat()
            changed = True
    if changed:
        _save_state(state)
    return 0


def measure_listen_memory_peak(
    updates: Sequence[Dict[str, Any]], *, iterations: int = 600
) -> int:
    """
    Run the tap handler in a tight loop and return peak RSS bytes.

    Args:
        updates: Synthetic Telegram updates.
        iterations: How many updates to process.

    Returns:
        Peak resident set size in bytes.
    """
    token = "0" * 40
    client = TelegramClient(token, api_base="http://127.0.0.1:9/bot")

    class _NoopClient(TelegramClient):
        def post(self, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
            del method, payload
            return {"ok": True}

    noop = _NoopClient(token, api_base="http://127.0.0.1:9/bot")
    state = {"permitted_chat_id": 555001, "last_update_id": 0, "entries": []}
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    after = before
    for index in range(iterations):
        update = updates[index % len(updates)]
        update_id = int(update.get("update_id", index))
        query = update.get("callback_query")
        if isinstance(query, dict):
            _handle_callback(noop, state, dict(query), update_id)
        after = max(after, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    growth = max(0, after - before)
    if sys.platform == "linux":
        growth *= 1024
    return int(growth)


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
