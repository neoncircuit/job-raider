"""
Unit tests for automation/wake/telegram_taps.py (digest Applied buttons).

Uses a local HTTP server instead of Telegram and the Job Raider API.
"""

from __future__ import annotations

import html
import importlib.util
import json
import os
import subprocess
import sys
import threading
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from tests.unit.test_digest_company_links import _add_links, _job
from tests.unit.test_digest_format import HARNESS, NODE, _format, _node

REPO_ROOT = Path(__file__).resolve().parents[4]
TAPS_SCRIPT = REPO_ROOT / "automation" / "wake" / "telegram_taps.py"
pytestmark = pytest.mark.skipif(
    NODE is None, reason="Node is not installed (digest harness)"
)

_TAPS_MODULE: Any | None = None
TEST_TOKEN = "9" * 40


def _telegram_method_from_path(path: str, token: str) -> Optional[str]:
    """
    Return a Telegram method name when the path matches ``/bot<token>/<method>``.

    Args:
        path: Request path without a query string.
        token: Bot token for this test.

    Returns:
        The method name, or None when the path is not valid.
    """
    prefix = f"/bot{token}/"
    if not path.startswith(prefix):
        return None
    method = path[len(prefix) :]
    if not method or "/" in method:
        return None
    return method


def _redact_token(path: str, token: str) -> str:
    """
    Hide the token in a path for assertion text.

    Args:
        path: A request path that may contain the token.
        token: Bot token to redact.

    Returns:
        The path with the token replaced by ``<token>``.
    """
    return path.replace(token, "<token>")


def _load_taps_module(api_base: str = "") -> Any:
    """
    Import telegram_taps with an optional default API base for tests.

    Args:
        api_base: Override for the Job Raider API root.

    Returns:
        The loaded module.
    """
    global _TAPS_MODULE
    if _TAPS_MODULE is not None:
        return _TAPS_MODULE
    spec = importlib.util.spec_from_file_location("telegram_taps", TAPS_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.name
    sys.modules[spec.name] = module
    if api_base:
        os.environ["JOB_RAIDER_API_BASE"] = api_base
    spec.loader.exec_module(module)
    _TAPS_MODULE = module
    return module


def _digest_text(job_count: int) -> str:
    """
    Build digest HTML for N jobs via the real n8n Format digest and Add company links code.

    Args:
        job_count: Number of jobs in the shortlist.

    Returns:
        Telegram HTML message text.
    """
    jobs = [_job(i) for i in range(1, job_count + 1)]
    if job_count <= 10:
        digest = _format(jobs, sent=[])
    else:
        data = {
            "code": _node("Format digest")["parameters"]["jsCode"],
            "Settings": {"top_n": job_count},
            "Read shortlist": {"jobs": jobs},
            "Read run status": {"body": {"status": "completed", "source_health": []}},
            "sent": [],
        }
        result = subprocess.run(
            [str(NODE), "-e", HARNESS, json.dumps(data)],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        digest = json.loads(result.stdout)[0]["json"]
    if job_count >= 2:
        digest = _add_links(
            digest,
            {
                "links": [
                    {
                        "job_id": f"id{i}",
                        "url": f"https://co.test/id{i}?x=1",
                        "kind": "job",
                    }
                    for i in range(1, min(job_count + 1, 3))
                ]
            },
        )["out"]
    return str(digest["text"])


def _utf16_len(text: str) -> int:
    """
    Return the length of text in UTF-16 code units.

    Args:
        text: Unicode text.

    Returns:
        Length Telegram uses for entity offsets.
    """
    return len(text.encode("utf-16-le")) // 2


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
        """Record the start of a bold span or a link."""
        if tag == "b":
            self._bold_start = _utf16_len(self.text)
        elif tag == "a":
            href = dict(attrs).get("href")
            if href:
                self._link_href = href
                self._link_start = _utf16_len(self.text)

    def handle_endtag(self, tag: str) -> None:
        """Close a bold span or a link and store the entity."""
        if tag == "b" and self._bold_start is not None:
            length = _utf16_len(self.text) - self._bold_start
            if length > 0:
                self.entities.append(
                    {"type": "bold", "offset": self._bold_start, "length": length}
                )
            self._bold_start = None
        elif tag == "a" and self._link_start is not None and self._link_href:
            length = _utf16_len(self.text) - self._link_start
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
        """Append plain text."""
        self.text += data


def _html_to_telegram(html_text: str) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Convert digest HTML to Telegram plain text and entities (UTF-16 offsets).

    Args:
        html_text: Digest message HTML.

    Returns:
        Tuple of plain text and entity dicts.
    """
    parser = _TelegramHtmlParser()
    parser.feed(html_text)
    parser.close()
    return parser.text, parser.entities


def _attach_message(
    env: Dict[str, str],
    html_text: str,
    *,
    message_id: int = 1,
    chat_id: int = 555001,
) -> None:
    """
    Run attach so the permitted chat is set before a tap.

    Args:
        env: Process environment.
        html_text: Digest HTML.
        message_id: Telegram message id.
        chat_id: Permitted chat id.
    """
    plain, entities = _html_to_telegram(html_text)
    reply = Path(env["TELEGRAM_TAPS_STATE_DIR"]).parent / f"attach-{message_id}.json"
    reply.write_text(
        json.dumps(
            {
                "message_id": message_id,
                "chat": {"id": chat_id},
                "text": plain,
                "entities": entities,
            }
        ),
        encoding="utf-8",
    )
    result = _run_cli(["attach", str(reply)], env)
    assert result.returncode == 0, result.stderr


class _RecordingHandler(BaseHTTPRequestHandler):
    """Record Telegram or API requests without logging secrets."""

    server_version = "test/0"
    requests: List[Dict[str, Any]] = []
    refused_paths: List[str] = []
    api_status = 200
    telegram_errors: Dict[str, Tuple[int, str]] = {}
    expected_token: str = TEST_TOKEN

    def log_message(self, format: str, *args: Any) -> None:
        """Silence default logging (URLs may contain tokens)."""
        del format, args

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length) if length else b""

    def _refuse(self, path: str) -> None:
        """
        Answer with HTTP 404 and record the path.

        Args:
            path: The refused request path.
        """
        _RecordingHandler.refused_paths.append(path)
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        """Handle Telegram bot methods and external application posts."""
        body = self._read_body()
        parsed: Dict[str, Any] = {}
        if body:
            try:
                parsed = json.loads(body.decode("utf-8"))
            except json.JSONDecodeError:
                parsed = {}
        path = self.path.split("?", 1)[0]
        telegram_method = _telegram_method_from_path(path, self.expected_token)
        if telegram_method is None and path != "/api/applications/external":
            self._refuse(path)
            return
        method_name = telegram_method or "external"
        entry = {"method": self.command, "path": method_name, "body": parsed}
        _RecordingHandler.requests.append(entry)
        if telegram_method and telegram_method in self.telegram_errors:
            code, payload = self.telegram_errors[telegram_method]
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(payload.encode("utf-8"))
            return
        if path == "/api/applications/external":
            self.send_response(self.api_status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"success":true}')
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if telegram_method == "getUpdates":
            updates = getattr(self.server, "pending_updates", [])
            self.wfile.write(
                json.dumps({"ok": True, "result": updates}).encode("utf-8")
            )
        elif telegram_method == "answerCallbackQuery":
            self.wfile.write(b'{"ok":true}')
        elif telegram_method == "editMessageReplyMarkup":
            self.wfile.write(b'{"ok":true}')
        else:
            self.wfile.write(b'{"ok":true}')

    def do_GET(self) -> None:
        """Health for sanity checks."""
        self.send_response(200)
        self.end_headers()


def _run_server() -> Tuple[HTTPServer, threading.Thread, str]:
    """
    Start the recording HTTP server on an ephemeral port.

    Returns:
        Server instance, thread, and base URL.
    """
    _RecordingHandler.requests = []
    _RecordingHandler.refused_paths = []
    _RecordingHandler.api_status = 200
    _RecordingHandler.telegram_errors = {}
    _RecordingHandler.expected_token = TEST_TOKEN
    server = HTTPServer(("127.0.0.1", 0), _RecordingHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, thread, f"http://{host}:{port}"


def _env(
    tmp_path: Path,
    api_base: str,
    telegram_base: str,
    token: str = TEST_TOKEN,
) -> Dict[str, str]:
    """
    Build environment variables for telegram_taps CLI tests.

    Args:
        tmp_path: Writable state directory parent.
        api_base: Job Raider API root URL.
        telegram_base: Fake Telegram API root (no /bot suffix).
        token: Bot token written to the token file.

    Returns:
        Environment mapping for subprocess calls.
    """
    state = tmp_path / "state"
    state.mkdir(parents=True, exist_ok=True)
    token_file = tmp_path / "token"
    token_file.write_text(token, encoding="utf-8")
    token_file.chmod(0o600)
    env = os.environ.copy()
    env.update(
        {
            "TELEGRAM_TAPS_STATE_DIR": str(state),
            "TELEGRAM_BOT_TOKEN_FILE": str(token_file),
            "TELEGRAM_API_BASE": f"{telegram_base}/bot",
            "JOB_RAIDER_API_BASE": api_base,
            "API_KEY": "test-api-key",
            "AUTH_DISABLED": "0",
        }
    )
    return env


def _run_cli(
    args: List[str],
    env: Dict[str, str],
    *,
    timeout: float = 30,
) -> subprocess.CompletedProcess[str]:
    """
    Run telegram_taps.py with the given arguments.

    Args:
        args: Arguments after the script name.
        env: Process environment.
        timeout: Subprocess timeout in seconds.

    Returns:
        Completed process.
    """
    py = sys.executable
    return subprocess.run(
        [py, str(TAPS_SCRIPT), *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


@pytest.fixture()
def fake_services(tmp_path: Path) -> Tuple[str, str, Dict[str, str], HTTPServer]:
    """
    Provide fake Telegram and API servers plus a configured environment.

    Args:
        tmp_path: pytest temporary directory.

    Returns:
        Telegram base, API base, environment, and HTTP server.
    """
    server, _, base = _run_server()
    api_base = base
    env = _env(tmp_path, api_base, base)
    yield base, api_base, env, server
    refuse_redacted = [
        _redact_token(path, TEST_TOKEN) for path in _RecordingHandler.refused_paths
    ]
    assert not refuse_redacted, f"unexpected refused paths: {refuse_redacted}"
    server.shutdown()


def test_buttons_for_job_counts(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
) -> None:
    """R1: 1, 5, 6 and 15 jobs produce the expected inline keyboard shape."""
    _, _, env, _ = fake_services
    _load_taps_module()
    for count, rows in ((1, 1), (5, 1), (6, 2), (15, 3)):
        html_text = _digest_text(count)
        payload = {
            "message_id": 10,
            "chat": {"id": 555001},
            "text": _html_to_telegram(html_text)[0],
            "entities": _html_to_telegram(html_text)[1],
        }
        reply_file = Path(env["TELEGRAM_TAPS_STATE_DIR"]).parent / f"reply-{count}.json"
        reply_file.write_text(json.dumps(payload), encoding="utf-8")
        result = _run_cli(["attach", str(reply_file)], env)
        assert result.returncode == 0, result.stderr
        edit_calls = [
            r
            for r in _RecordingHandler.requests
            if r["path"] == "editMessageReplyMarkup"
        ]
        assert len(edit_calls) == 1
        keyboard = edit_calls[-1]["body"]["reply_markup"]["inline_keyboard"]
        button_count = sum(len(row) for row in keyboard)
        assert button_count == count
        assert len(keyboard) == rows
        _RecordingHandler.requests.clear()


def test_attach_skips_without_jobs(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
) -> None:
    """R1: no jobs or backend-down messages do not call Telegram."""
    _, _, env, _ = fake_services
    for text in (
        "Job Raider digest: no new jobs today (3 scored).",
        "Job Raider digest: start make app",
    ):
        payload = {"message_id": 1, "chat": {"id": 1}, "text": text, "entities": []}
        path = Path(env["TELEGRAM_TAPS_STATE_DIR"]).parent / "empty.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        _run_cli(["attach", str(path)], env)
    assert not _RecordingHandler.requests


def test_tap_saves_job_and_undo(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
) -> None:
    """R2: tap stores title, company and URL; undo removes an unsent row."""
    _, _, env, server = fake_services
    html_text = _digest_text(3)
    _attach_message(env, html_text, message_id=99)
    plain, entities = _html_to_telegram(html_text)
    message = {
        "message_id": 99,
        "chat": {"id": 555001},
        "text": plain,
        "entities": entities,
    }
    callback = {
        "id": "cb1",
        "from": {"id": 1},
        "message": message,
        "data": "ap:2",
    }
    server.pending_updates = [{"update_id": 100, "callback_query": callback}]  # type: ignore[attr-defined]
    result = _run_cli(["listen", "--once"], env)
    assert result.returncode == 0, result.stderr
    state_path = Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json"
    data = json.loads(state_path.read_text(encoding="utf-8"))
    assert len(data["entries"]) == 1
    entry = data["entries"][0]
    assert "Software Engineer 2" in entry["job_title"]
    assert entry["company"] == "Company 2"
    assert "example.test" in entry["source_url"]
    assert data["permitted_chat_id"] == 555001

    callback["data"] = "ud:2"
    callback["id"] = "cb2"
    server.pending_updates = [{"update_id": 101, "callback_query": callback}]  # type: ignore[attr-defined]
    _run_cli(["listen", "--once"], env)
    data = json.loads(state_path.read_text(encoding="utf-8"))
    assert data["entries"] == []


def test_tap_emoji_and_company_link_block(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
) -> None:
    """R2: emoji and ampersand titles and extra links still parse the listing URL."""
    _, _, env, server = fake_services
    jobs = [
        _job(1, title="Dev &amp; Ops 🚀", company="Foo &amp; Bar"),
        _job(2),
    ]
    digest = _format(jobs, sent=[])
    digest = _add_links(
        digest,
        {
            "links": [
                {"job_id": "id1", "url": "https://careers.test/foo", "kind": "careers"},
                {"job_id": "id1", "url": "https://list.test/job/1", "kind": "job"},
            ]
        },
    )["out"]
    html_text = str(digest["text"])
    _attach_message(env, html_text, message_id=1)
    plain, entities = _html_to_telegram(html_text)
    server.pending_updates = [  # type: ignore[attr-defined]
        {
            "update_id": 200,
            "callback_query": {
                "id": "x",
                "message": {
                    "message_id": 1,
                    "chat": {"id": 555001},
                    "text": plain,
                    "entities": entities,
                },
                "data": "ap:1",
            },
        }
    ]
    _run_cli(["listen", "--once"], env)
    data = json.loads(
        (Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json").read_text(encoding="utf-8")
    )
    assert "careers.test" not in data["entries"][0]["source_url"]
    assert data["entries"][0]["source_url"].startswith("https://example.test/job/1")
    assert "Dev & Ops" in html.unescape(data["entries"][0]["job_title"])


def test_wrong_chat_ignored(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
) -> None:
    """R2: a tap from another chat does not change state."""
    _, _, env, server = fake_services
    Path(env["TELEGRAM_TAPS_STATE_DIR"]).joinpath("taps.json").write_text(
        json.dumps({"permitted_chat_id": 555001, "entries": [], "last_update_id": 0}),
        encoding="utf-8",
    )
    plain, entities = _html_to_telegram(_digest_text(1))
    server.pending_updates = [  # type: ignore[attr-defined]
        {
            "update_id": 300,
            "callback_query": {
                "id": "x",
                "message": {
                    "message_id": 1,
                    "chat": {"id": 999999},
                    "text": plain,
                    "entities": entities,
                },
                "data": "ap:1",
            },
        }
    ]
    _run_cli(["listen", "--once"], env)
    data = json.loads(
        (Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json").read_text(encoding="utf-8")
    )
    assert data["entries"] == []
    assert data["last_update_id"] == 300


def test_duplicate_update_id(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
) -> None:
    """R2: processing the same update id twice has one effect."""
    _, _, env, server = fake_services
    html_text = _digest_text(1)
    _attach_message(env, html_text, message_id=1)
    plain, entities = _html_to_telegram(html_text)
    update = {
        "update_id": 400,
        "callback_query": {
            "id": "x",
            "message": {
                "message_id": 1,
                "chat": {"id": 555001},
                "text": plain,
                "entities": entities,
            },
            "data": "ap:1",
        },
    }
    server.pending_updates = [update]  # type: ignore[attr-defined]
    _run_cli(["listen", "--once"], env)
    server.pending_updates = [update]  # type: ignore[attr-defined]
    _run_cli(["listen", "--once"], env)
    data = json.loads(
        (Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json").read_text(encoding="utf-8")
    )
    assert len(data["entries"]) == 1


def test_tap_without_message_answers_too_old(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
) -> None:
    """R2: missing message text returns the too-old answer."""
    _, _, env, server = fake_services
    server.pending_updates = [  # type: ignore[attr-defined]
        {
            "update_id": 500,
            "callback_query": {
                "id": "x",
                "data": "ap:1",
            },
        }
    ]
    _run_cli(["listen", "--once"], env)
    answers = [
        r for r in _RecordingHandler.requests if r["path"] == "answerCallbackQuery"
    ]
    assert answers
    assert "too old" in answers[-1]["body"].get("text", "").lower()


def test_sync_posts_and_marks_sent(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
    tmp_path: Path,
) -> None:
    """R3: one POST per unsent entry; 2xx marks sent; errors keep rows."""
    base, api_base, env, server = fake_services
    del base
    state_file = Path(env["TELEGRAM_TAPS_STATE_DIR"]) / "taps.json"
    state_file.write_text(
        json.dumps(
            {
                "permitted_chat_id": 1,
                "last_update_id": 0,
                "entries": [
                    {
                        "entry_id": "e1",
                        "job_number": 1,
                        "job_title": "Engineer",
                        "company": "Acme",
                        "source_url": "https://example.test/z",
                        "application_date": "2026-12-16",
                        "sent": False,
                        "update_id": 1,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    _RecordingHandler.requests.clear()
    result = _run_cli(["sync"], env)
    assert result.returncode == 0
    posts = [r for r in _RecordingHandler.requests if r["path"] == "external"]
    assert len(posts) == 1
    body = posts[0]["body"]
    assert body["job_title"] == "Engineer"
    assert body["application_method"] == "Telegram digest"
    assert body["metadata"]["source_url"] == "https://example.test/z"
    data = json.loads(state_file.read_text(encoding="utf-8"))
    assert data["entries"][0]["sent"] is True

    for status in (401, 422, 500):
        state_file.write_text(
            json.dumps(
                {
                    "permitted_chat_id": 1,
                    "last_update_id": 0,
                    "entries": [
                        {
                            "entry_id": "e2",
                            "job_title": "T",
                            "company": "C",
                            "source_url": "https://x.test/a",
                            "application_date": "2026-12-16",
                            "sent": False,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        _RecordingHandler.api_status = status
        _RecordingHandler.requests.clear()
        proc = _run_cli(["sync"], env)
        assert proc.returncode == 0
        data = json.loads(state_file.read_text(encoding="utf-8"))
        assert data["entries"][0]["sent"] is False


def test_secrets_not_in_output(
    fake_services: Tuple[str, str, Dict[str, str], HTTPServer],
    tmp_path: Path,
) -> None:
    """R5: token and chat id never appear in logs, stdout or stderr."""
    token = "8" * 43
    _, api_base, _env_map, server = fake_services
    env = _env(tmp_path, api_base, api_base, token)
    _RecordingHandler.expected_token = token
    _RecordingHandler.telegram_errors = {
        "getUpdates": (401, '{"ok":false,"error_code":401}'),
    }
    plain, entities = _html_to_telegram(_digest_text(1))
    reply = Path(tmp_path / "r.json")
    reply.write_text(
        json.dumps(
            {
                "message_id": 1,
                "chat": {"id": 42424242},
                "text": plain,
                "entities": entities,
            }
        ),
        encoding="utf-8",
    )
    for args in (["attach", str(reply)], ["listen", "--once"], ["sync"]):
        proc = _run_cli(args, env)
        combined = proc.stdout + proc.stderr
        assert token not in combined
        assert "42424242" not in combined
    _RecordingHandler.telegram_errors = {
        "getUpdates": (409, '{"ok":false,"error_code":409}'),
    }
    proc = _run_cli(["listen", "--once"], env)
    combined = proc.stdout + proc.stderr
    assert token not in combined
    assert "42424242" not in combined


def test_secrets_when_server_stopped_or_dropped(tmp_path: Path) -> None:
    """R5: a stopped server or a dropped connection does not leak the token."""
    token = "7" * 43
    env = _env(tmp_path, "http://127.0.0.1:1", "http://127.0.0.1:1", token)
    proc = _run_cli(["listen", "--once"], env)
    combined = proc.stdout + proc.stderr
    assert token not in combined
    env_drop = _env(
        tmp_path / "drop", "http://127.0.0.1:1", "http://127.0.0.1:1", token
    )
    proc = _run_cli(["sync"], env_drop)
    combined = proc.stdout + proc.stderr
    assert token not in combined
    assert proc.returncode == 0


def test_default_telegram_method_url_has_no_slash_before_token() -> None:
    """Handoff 4: the default Telegram root has no slash between bot and the token."""
    module = _load_taps_module()
    token = "a" * 40
    client = module.TelegramClient(token)
    assert client._root == f"https://api.telegram.org/bot{token}"
    assert f"/bot/{token}" not in client._root
