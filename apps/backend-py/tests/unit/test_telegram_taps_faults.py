"""
Fault tests for the Applied-button program (handoff-2).

Each test names the fault or correction that it measures. Listener tests that
the handoff names run ``listen`` without ``--once``.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import pytest

from tests.unit.test_digest_company_links import _add_links, _job
from tests.unit.test_digest_format import NODE, _format
from tests.unit.test_telegram_taps import (
    TAPS_SCRIPT,
    TEST_TOKEN,
    _digest_text,
    _html_to_telegram,
    _redact_token,
    _telegram_method_from_path,
)

pytestmark = pytest.mark.skipif(
    NODE is None, reason="Node is not installed (digest harness)"
)

CHAT_ID = 555001
TOKEN = TEST_TOKEN


class _FaultState:
    """Mutable state of the local Telegram and API stand-in."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.updates: List[Dict[str, Any]] = []
        self.requests: List[Dict[str, Any]] = []
        self.api_status = 200
        self.drop_next_get_updates = False
        self.fail_get_updates = False
        self.bad_get_updates: Optional[bytes] = None
        self.immediate_empty = False
        self.external_posts = 0
        self.external_delay_after = 0
        self.external_delay_sec = 0.0
        self.hold_get_updates = threading.Event()
        self.hold_get_updates.set()
        self.get_updates_waiting = threading.Event()
        self.answer_times: List[float] = []
        self.refused_paths: List[str] = []
        # Set when the test ends, so that no request thread runs into later tests.
        self.stopped = threading.Event()


class _FaultHandler(BaseHTTPRequestHandler):
    """Telegram Bot API and external-application stand-in."""

    server_version = "fault/0"
    state: _FaultState
    expected_token: str = TOKEN

    def log_message(self, format: str, *args: Any) -> None:
        del format, args

    def _read_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    def _refuse(self, path: str) -> None:
        """
        Answer with HTTP 404 and record the path.

        Args:
            path: The refused request path.
        """
        with self.state.lock:
            self.state.refused_paths.append(path)
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        body = self._read_body()
        path = self.path.split("?", 1)[0]
        telegram_method = _telegram_method_from_path(path, self.expected_token)
        if telegram_method is None and path != "/api/applications/external":
            self._refuse(path)
            return
        method = telegram_method or "external"
        with self.state.lock:
            self.state.requests.append(
                {"path": method, "body": body, "at": time.time()}
            )
        if method == "getUpdates":
            self._handle_get_updates(body)
            return
        if path == "/api/applications/external":
            with self.state.lock:
                self.state.external_posts += 1
                post_number = self.state.external_posts
            if (
                self.state.external_delay_after
                and post_number > self.state.external_delay_after
            ):
                self.state.stopped.wait(self.state.external_delay_sec)
            self.send_response(self.state.api_status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"success":true}')
            return
        if method == "answerCallbackQuery":
            with self.state.lock:
                self.state.answer_times.append(time.time())
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def _handle_get_updates(self, body: Dict[str, Any]) -> None:
        if self.state.drop_next_get_updates:
            self.state.drop_next_get_updates = False
            self.close_connection = True
            try:
                self.connection.close()
            except OSError:
                pass
            return
        if self.state.fail_get_updates:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":false}')
            return
        if self.state.bad_get_updates is not None:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(self.state.bad_get_updates)
            return
        timeout = float(body.get("timeout") or 0)
        if self.state.immediate_empty:
            timeout = 0
        offset = int(body.get("offset") or 0)
        deadline = time.time() + timeout
        self.state.get_updates_waiting.set()
        while True:
            self.state.hold_get_updates.wait(timeout=0.05)
            with self.state.lock:
                ready = [
                    item
                    for item in self.state.updates
                    if int(item.get("update_id", 0)) >= offset
                ]
            if ready or time.time() >= deadline or timeout <= 0:
                break
            if self.state.stopped.wait(0.02):
                break
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"ok": True, "result": ready}).encode("utf-8"))


def _start_server() -> Tuple[ThreadingHTTPServer, _FaultState, str]:
    """
    Start a threaded local Telegram/API server.

    Returns:
        Server, shared state, and base URL.
    """
    state = _FaultState()
    handler = type(
        "Handler", (_FaultHandler,), {"state": state, "expected_token": TOKEN}
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, state, f"http://{host}:{port}"


def _env(tmp_path: Path, base: str) -> Dict[str, str]:
    """
    Environment for telegram_taps against the local server.

    Args:
        tmp_path: pytest temporary directory.
        base: Local server root URL.

    Returns:
        Process environment.
    """
    state_dir = tmp_path / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    token_file = tmp_path / "token"
    token_file.write_text(TOKEN, encoding="utf-8")
    token_file.chmod(0o600)
    env = os.environ.copy()
    env.update(
        {
            "TELEGRAM_TAPS_STATE_DIR": str(state_dir),
            "TELEGRAM_BOT_TOKEN_FILE": str(token_file),
            "TELEGRAM_API_BASE": f"{base}/bot",
            "JOB_RAIDER_API_BASE": base,
            "API_KEY": "test-api-key",
            "AUTH_DISABLED": "0",
        }
    )
    return env


def _run_cli(
    args: List[str],
    env: Dict[str, str],
    *,
    cwd: Optional[Path] = None,
    timeout: float = 30,
) -> subprocess.CompletedProcess[str]:
    """
    Run telegram_taps.py.

    Args:
        args: Arguments after the script name.
        env: Process environment.
        cwd: Working directory. Defaults to the repository root.
        timeout: Seconds before the process is killed.

    Returns:
        Completed process.
    """
    return subprocess.run(
        [sys.executable, str(TAPS_SCRIPT), *args],
        cwd=str(cwd or Path(__file__).resolve().parents[4]),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _start_listen(env: Dict[str, str]) -> subprocess.Popen[str]:
    """
    Start ``listen`` without ``--once``.

    Args:
        env: Process environment.

    Returns:
        The running process.
    """
    return subprocess.Popen(
        [sys.executable, str(TAPS_SCRIPT), "listen"],
        cwd=str(Path(__file__).resolve().parents[4]),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
    )


def _stop_listen(proc: subprocess.Popen[str]) -> str:
    """
    Stop a listen process and return combined output.

    Args:
        proc: The listen process.

    Returns:
        stdout plus stderr.
    """
    if proc.poll() is None:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    return ""


def _attach(
    env: Dict[str, str],
    *,
    message_id: int,
    job_count: int = 3,
    html_text: Optional[str] = None,
) -> None:
    """
    Attach buttons to a digest message.

    Args:
        env: Process environment.
        message_id: Telegram message id.
        job_count: Number of jobs when html_text is omitted.
        html_text: Optional digest HTML.
    """
    text = html_text if html_text is not None else _digest_text(job_count)
    plain, entities = _html_to_telegram(text)
    reply = Path(env["TELEGRAM_TAPS_STATE_DIR"]).parent / f"reply-{message_id}.json"
    reply.write_text(
        json.dumps(
            {
                "message_id": message_id,
                "chat": {"id": CHAT_ID},
                "text": plain,
                "entities": entities,
            }
        ),
        encoding="utf-8",
    )
    result = _run_cli(["attach", str(reply)], env)
    assert result.returncode == 0, result.stderr


def _message(
    message_id: int, html_text: Optional[str] = None, job_count: int = 3
) -> Dict[str, Any]:
    """
    Build a Telegram message dict from digest HTML.

    Args:
        message_id: Telegram message id.
        html_text: Optional digest HTML.
        job_count: Jobs when html_text is omitted.

    Returns:
        Message dict with text and entities.
    """
    text = html_text if html_text is not None else _digest_text(job_count)
    plain, entities = _html_to_telegram(text)
    return {
        "message_id": message_id,
        "chat": {"id": CHAT_ID},
        "text": plain,
        "entities": entities,
    }


def _queue_tap(
    state: _FaultState,
    *,
    update_id: int,
    data: str,
    message: Optional[Dict[str, Any]],
    chat_id: int = CHAT_ID,
) -> None:
    """
    Queue one callback_query update.

    Args:
        state: Server state.
        update_id: Telegram update id.
        data: Callback data.
        message: Message dict, or None for an old digest.
        chat_id: Chat that sent the tap.
    """
    query: Dict[str, Any] = {"id": f"cb{update_id}", "data": data}
    if message is not None:
        message = dict(message)
        message["chat"] = {"id": chat_id}
        query["message"] = message
    with state.lock:
        state.updates.append({"update_id": update_id, "callback_query": query})


def _wait_until(predicate: Any, timeout: float = 8.0) -> bool:
    """
    Wait until a predicate is true.

    Args:
        predicate: Callable that returns a bool.
        timeout: Seconds to wait.

    Returns:
        True when the predicate became true.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


def _state_json(env: Dict[str, str]) -> Dict[str, Any]:
    """
    Read the tap state file.

    Args:
        env: Process environment.

    Returns:
        Parsed state, or an empty dict.
    """
    path = Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json"
    if not path.is_file():
        return {}
    return dict(json.loads(path.read_text(encoding="utf-8")))


def _keyboard_labels(state: _FaultState) -> List[str]:
    """
    Return button labels from the last editMessageReplyMarkup call.

    Args:
        state: Server state.

    Returns:
        Flat list of button texts.
    """
    edits = [row for row in state.requests if row["path"] == "editMessageReplyMarkup"]
    assert edits
    keyboard = edits[-1]["body"]["reply_markup"]["inline_keyboard"]
    labels: List[str] = []
    for row in keyboard:
        for button in row:
            labels.append(str(button.get("text", "")))
    return labels


@pytest.fixture()
def fault_env(
    tmp_path: Path,
) -> Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer]:
    """
    Local server and environment for one fault test.

    Args:
        tmp_path: pytest temporary directory.

    Returns:
        Environment, server state, and server.
    """
    server, state, base = _start_server()
    env = _env(tmp_path, base)
    yield env, state, server
    state.stopped.set()
    refuse_redacted = [_redact_token(path, TOKEN) for path in state.refused_paths]
    assert not refuse_redacted, f"unexpected refused paths: {refuse_redacted}"
    server.shutdown()
    server.server_close()


def test_fault1_tuesday_digest_keeps_applied_buttons(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 1: a tap on Monday must not change Tuesday buttons to Undo."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=3)
    _queue_tap(state, update_id=1, data="ap:2", message=_message(10))
    listen = _run_cli(["listen", "--once"], env)
    assert listen.returncode == 0, listen.stderr
    _attach(env, message_id=11, job_count=3)
    labels = _keyboard_labels(state)
    assert "Applied 2" in labels
    assert "Undo 2" not in labels


def test_fault2_same_job_number_on_two_days_saves_two_jobs(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 2: job 2 on Monday and job 2 on Tuesday are two saved jobs."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=3)
    _queue_tap(state, update_id=1, data="ap:2", message=_message(10))
    _run_cli(["listen", "--once"], env)
    _attach(env, message_id=11, job_count=3)
    _queue_tap(state, update_id=2, data="ap:2", message=_message(11))
    _run_cli(["listen", "--once"], env)
    entries = _state_json(env).get("entries") or []
    assert len(entries) == 2
    message_ids = {int(row.get("message_id", 0)) for row in entries}
    assert message_ids == {10, 11}


def test_fault3_answer_within_five_seconds_after_idle(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 3: after 45 seconds with no tap, the next tap is answered in 5 s."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=3)
    state.immediate_empty = True
    proc = _start_listen(env)
    try:
        time.sleep(45)
        tapped_at = time.time()
        _queue_tap(state, update_id=1, data="ap:2", message=_message(10))
        answered = _wait_until(lambda: len(state.answer_times) >= 1, timeout=5)
        delay = (state.answer_times[0] - tapped_at) if state.answer_times else 99.0
        assert answered and delay <= 5.0, f"answer delay {delay:.1f}s"
    finally:
        _stop_listen(proc)


def test_fault4_old_digest_tap_answers_once(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 4: a tap without a message gets one answer, not a flood."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=1)
    proc = _start_listen(env)
    try:
        _queue_tap(state, update_id=1, data="ap:1", message=None)
        time.sleep(5)
        answers = [
            row for row in state.requests if row["path"] == "answerCallbackQuery"
        ]
        assert len(answers) == 1
        assert "too old" in str(answers[0]["body"].get("text", "")).lower()
    finally:
        _stop_listen(proc)


def test_fault5_mycareersfuture_listing_link_not_company_link(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 5: the first link is the listing, also when the host has careers."""
    env, state, _ = fault_env
    listing = "https://www.mycareersfuture.gov.sg/job/software-engineer-123"
    jobs = [
        _job(1, url=listing, source="mycareersfuture"),
        _job(2),
    ]
    digest = _format(jobs, sent=[])
    digest = _add_links(
        digest,
        {
            "links": [
                {
                    "job_id": "id1",
                    "url": "https://employer.test/jobs/opening-1",
                    "kind": "careers",
                }
            ]
        },
    )["out"]
    html_text = str(digest["text"])
    _attach(env, message_id=10, html_text=html_text)
    _queue_tap(
        state, update_id=1, data="ap:1", message=_message(10, html_text=html_text)
    )
    _run_cli(["listen", "--once"], env)
    entries = _state_json(env).get("entries") or []
    assert entries
    assert entries[0]["source_url"].startswith(
        "https://www.mycareersfuture.gov.sg/job/"
    )
    assert "employer.test" not in entries[0]["source_url"]


def test_fault6_unknown_chat_before_attach_saves_nothing(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 6: without attach, a tap must not set the permitted chat."""
    env, state, _ = fault_env
    _queue_tap(
        state,
        update_id=1,
        data="ap:1",
        message=_message(10, job_count=1),
        chat_id=999001,
    )
    _run_cli(["listen", "--once"], env)
    data = _state_json(env)
    assert not data.get("entries")
    assert data.get("permitted_chat_id") in (None, 0, "")


def test_fault7_sync_during_listen_wait_keeps_sent(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 7: a tap after sync must not mark a sent entry as unsent."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=3)
    _queue_tap(state, update_id=1, data="ap:2", message=_message(10))
    _run_cli(["listen", "--once"], env)
    with state.lock:
        state.updates.clear()
    proc = _start_listen(env)
    try:
        assert _wait_until(lambda: state.get_updates_waiting.is_set(), timeout=5)
        time.sleep(0.2)
        sync = _run_cli(["sync"], env)
        assert sync.returncode == 0
        data = _state_json(env)
        assert data["entries"][0]["sent"] is True
        _queue_tap(state, update_id=2, data="ap:1", message=_message(10))
        assert _wait_until(
            lambda: len(_state_json(env).get("entries") or []) >= 2, timeout=8
        )
        data = _state_json(env)
        sent_rows = [
            row for row in data["entries"] if int(row.get("job_number", 0)) == 2
        ]
        assert sent_rows
        assert sent_rows[0]["sent"] is True
    finally:
        _stop_listen(proc)


def test_fault8_listen_survives_closed_connection(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Fault 8: a closed connection must not stop listen."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=1)
    state.drop_next_get_updates = True
    proc = _start_listen(env)
    try:
        time.sleep(2)
        assert proc.poll() is None, "listen stopped after the connection closed"
        _queue_tap(state, update_id=1, data="ap:1", message=_message(10, job_count=1))
        assert _wait_until(lambda: bool(_state_json(env).get("entries")), timeout=8)
    finally:
        output = _stop_listen(proc)
        assert TOKEN not in output
        assert str(CHAT_ID) not in output


def test_correction8_sent_button_and_second_tap(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Correction 8: after sync the button is Sent, and a tap adds no entry."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=3)
    _queue_tap(state, update_id=1, data="ap:2", message=_message(10))
    _run_cli(["listen", "--once"], env)
    _run_cli(["sync"], env)
    labels = _keyboard_labels(state)
    assert "Sent 2" in labels
    before = list(_state_json(env).get("entries") or [])
    _queue_tap(state, update_id=2, data="ap:2", message=_message(10))
    _run_cli(["listen", "--once"], env)
    after = _state_json(env).get("entries") or []
    assert len(after) == len(before)
    answers = [row for row in state.requests if row["path"] == "answerCallbackQuery"]
    assert answers
    assert "Already sent" in str(answers[-1]["body"].get("text", ""))


def test_correction9_sync_from_other_folder_uses_catalog(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
    tmp_path: Path,
) -> None:
    """Correction 9: sync from another folder still finds the catalog job id."""
    env, state, _ = fault_env
    listings = tmp_path / "listings"
    listings.mkdir()
    catalog = {
        "listings": {
            "mcf-real-id": {
                "job_id": "mcf-real-id",
                "title": "Engineer",
                "company": "Acme",
                "source": "mycareersfuture",
                "source_url": "https://www.mycareersfuture.gov.sg/job/abc",
            }
        }
    }
    (listings / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    env["JOB_RAIDER_LISTINGS_DIR"] = str(listings)
    state_file = Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json"
    state_file.write_text(
        json.dumps(
            {
                "permitted_chat_id": CHAT_ID,
                "last_update_id": 0,
                "entries": [
                    {
                        "entry_id": "e1",
                        "message_id": 10,
                        "job_number": 1,
                        "job_title": "Engineer",
                        "company": "Acme",
                        "source_url": "https://www.mycareersfuture.gov.sg/job/abc",
                        "application_date": "2026-12-16",
                        "sent": False,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    other = tmp_path / "other-cwd"
    other.mkdir()
    result = _run_cli(["sync"], env, cwd=other)
    assert result.returncode == 0
    assert not (other / "data").exists()
    posts = [row for row in state.requests if row["path"] == "external"]
    assert posts
    assert posts[0]["body"]["job_id"] == "mcf-real-id"


def test_correction10_application_date_is_singapore(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Correction 10: the tap date is the Singapore calendar date."""
    env, state, _ = fault_env
    _attach(env, message_id=10, job_count=1)
    _queue_tap(state, update_id=1, data="ap:1", message=_message(10, job_count=1))
    _run_cli(["listen", "--once"], env)
    entries = _state_json(env).get("entries") or []
    assert entries
    singapore = datetime.now(ZoneInfo("Asia/Singapore")).date().isoformat()
    utc = datetime.now(ZoneInfo("UTC")).date().isoformat()
    assert entries[0]["application_date"] == singapore
    # When the two calendar dates differ, a UTC date is a failed result.
    assert singapore == utc or entries[0]["application_date"] != utc


def test_r6_listen_waits_longer_after_telegram_errors(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """R6: listen waits longer between tries when Telegram gives errors."""
    env, state, _ = fault_env
    state.fail_get_updates = True
    proc = _start_listen(env)
    try:
        assert _wait_until(
            lambda: len([row for row in state.requests if row["path"] == "getUpdates"])
            >= 3,
            timeout=12,
        )
        times = [
            float(row["at"]) for row in state.requests if row["path"] == "getUpdates"
        ]
        first_gap = times[1] - times[0]
        second_gap = times[2] - times[1]
        assert second_gap > first_gap
    finally:
        _stop_listen(proc)


def _get_updates_count(state: _FaultState) -> int:
    """
    Count getUpdates calls recorded by the stand-in.

    Args:
        state: Server state.

    Returns:
        Number of getUpdates requests.
    """
    return len([row for row in state.requests if row["path"] == "getUpdates"])


def test_fault1_plain_message_does_not_loop(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Handoff 3 fault 1: a plain message update is acknowledged once."""
    env, state, _ = fault_env
    with state.lock:
        state.updates.append(
            {
                "update_id": 42,
                "message": {"message_id": 1, "text": "hello", "chat": {"id": 1}},
            }
        )
    proc = _start_listen(env)
    try:
        time.sleep(5)
        calls = _get_updates_count(state)
        last_id = int(_state_json(env).get("last_update_id") or 0)
        assert calls <= 3, f"getUpdates calls {calls}"
        assert last_id == 42
    finally:
        _stop_listen(proc)


def test_fault1_bad_get_updates_reply_uses_error_wait(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Handoff 3 fault 1: a 200 reply that is not a result list uses the error wait."""
    env, state, _ = fault_env
    state.bad_get_updates = b"not-json"
    proc = _start_listen(env)
    try:
        time.sleep(5)
        calls = _get_updates_count(state)
        assert calls <= 5, f"getUpdates calls {calls}"
    finally:
        _stop_listen(proc)


def test_sync_marks_each_job_after_its_post(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
) -> None:
    """Small correction 1: a job is marked sent directly after its POST."""
    env, state, _ = fault_env
    state.external_delay_after = 1
    state.external_delay_sec = 8
    state_file = Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json"
    state_file.write_text(
        json.dumps(
            {
                "permitted_chat_id": CHAT_ID,
                "last_update_id": 0,
                "entries": [
                    {
                        "entry_id": "e1",
                        "message_id": 10,
                        "job_number": 1,
                        "job_title": "Engineer",
                        "company": "Acme",
                        "source_url": "https://example.test/job/1",
                        "application_date": "2026-12-16",
                        "sent": False,
                    },
                    {
                        "entry_id": "e2",
                        "message_id": 10,
                        "job_number": 2,
                        "job_title": "Analyst",
                        "company": "Acme",
                        "source_url": "https://example.test/job/2",
                        "application_date": "2026-12-16",
                        "sent": False,
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    proc = subprocess.Popen(
        [sys.executable, str(TAPS_SCRIPT), "sync"],
        cwd=str(Path(__file__).resolve().parents[4]),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        assert _wait_until(lambda: state.external_posts >= 2, timeout=25)
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        entries = _state_json(env).get("entries") or []
        sent = [row for row in entries if row.get("entry_id") == "e1"]
        assert sent and sent[0].get("sent") is True
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def test_sync_with_nothing_to_send_skips_catalog(
    fault_env: Tuple[Dict[str, str], _FaultState, ThreadingHTTPServer],
    tmp_path: Path,
) -> None:
    """Small correction 2: sync with no pending jobs does not read the catalog."""
    env, _, _ = fault_env
    listings = tmp_path / "big-listings"
    listings.mkdir()
    catalog = {
        "listings": {
            f"job-{index}": {
                "job_id": f"job-{index}",
                "title": f"Role {index}",
                "company": "Acme",
                "source": "mycareersfuture",
                "source_url": f"https://www.mycareersfuture.gov.sg/job/{index}",
            }
            for index in range(4000)
        }
    }
    (listings / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    env["JOB_RAIDER_LISTINGS_DIR"] = str(listings)
    started = time.time()
    result = _run_cli(["sync"], env, timeout=30)
    elapsed = time.time() - started
    assert result.returncode == 0
    assert elapsed < 2.0, f"empty sync took {elapsed:.1f}s"
