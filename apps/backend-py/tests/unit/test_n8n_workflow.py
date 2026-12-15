"""
Guard tests for the local n8n morning digest.

The workflow must stay free of secrets, and it must not call a route that
submits an application. The n8n package pin and the start script stay free of
secrets and full host paths.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from typing import Any, Iterator

REPO_ROOT = Path(__file__).resolve().parents[4]
N8N_DIR = REPO_ROOT / "automation" / "n8n"
WORKFLOW_PATH = N8N_DIR / "morning-digest.json"
PACKAGE_PATH = N8N_DIR / "package.json"
SCRIPT_PATH = N8N_DIR / "n8n.sh"

_BOT_TOKEN = re.compile(r"\b\d{6,}:[A-Za-z0-9_-]{35}\b")
_API_KEY_LITERAL = re.compile(
    r"(?i)x-api-key['\"]?\s*[:=]\s*['\"]?(?!\{\{)([A-Za-z0-9_\-]{8,})"
)
_UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_LONG_TOKEN = re.compile(r"[A-Za-z0-9+/]{32,}={0,2}")
_MODE = re.compile(r"""['"]mode['"]\s*:\s*['"]([^'"]+)['"]""")
_DRY_RUN_FALSE = re.compile(r"""['"]dry_run['"]\s*:\s*false\b""")
_APPLY_ROUTE = re.compile(r"/apply\b", re.IGNORECASE)


def find_secret_issues(text: str) -> list[str]:
    """
    Find secret-shaped strings in a committed automation file.

    Args:
        text: File text to scan.

    Returns:
        A list of issue names. Empty when the text is safe.
    """
    issues: list[str] = []
    if _BOT_TOKEN.search(text):
        issues.append("telegram bot token")
    if _API_KEY_LITERAL.search(text):
        issues.append("api key header")
    without_ids = _UUID.sub(" ", text)
    if _LONG_TOKEN.search(without_ids):
        issues.append("long token")
    return issues


def _load_workflow() -> dict[str, Any]:
    """
    Load the exported morning-digest workflow.

    Returns:
        The workflow object that holds the ``nodes`` list.
    """
    data = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
    if isinstance(data, list):
        assert len(data) == 1
        data = data[0]
    assert isinstance(data.get("nodes"), list)
    return data


def _walk_strings(value: Any) -> Iterator[str]:
    """
    Yield every string in a JSON value.

    Args:
        value: A JSON object, list, or scalar.

    Returns:
        Each string, one at a time.
    """
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_strings(item)


def test_package_pins_n8n_to_an_exact_version() -> None:
    """The n8n dependency is digits and dots only, with no range marker."""
    package = json.loads(PACKAGE_PATH.read_text(encoding="utf-8"))
    version = package["dependencies"]["n8n"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)


def test_start_script_has_no_host_path_or_secret() -> None:
    """The start script holds no secret-shaped string and no full host path."""
    text = SCRIPT_PATH.read_text(encoding="utf-8")
    assert find_secret_issues(text) == []
    spec = importlib.util.spec_from_file_location(
        "test_no_host_paths",
        Path(__file__).with_name("test_no_host_paths.py"),
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.find_host_paths(text) == []


def test_workflow_json_has_nodes() -> None:
    """The workflow file is JSON with a nodes list."""
    workflow = _load_workflow()
    assert workflow["nodes"]


def test_bot_token_pattern_flags_a_sample() -> None:
    """A Telegram bot token string is a secret."""
    sample = "bot 123456789:" + ("A" * 35)
    assert "telegram bot token" in find_secret_issues(sample)


def test_api_key_header_pattern_flags_a_sample() -> None:
    """An X-API-Key header with a literal value is a secret."""
    sample = "X-API-Key: abcdefghijklmnop"
    assert "api key header" in find_secret_issues(sample)


def test_long_token_pattern_flags_a_sample_and_ignores_a_uuid() -> None:
    """A long token is a secret. A node id UUID is not."""
    assert "long token" in find_secret_issues("a" * 32)
    assert find_secret_issues("11111111-2222-3333-4444-555555555555") == []


def test_committed_automation_files_have_no_secrets() -> None:
    """The workflow and automation scripts hold no secret-shaped string."""
    wake_script = REPO_ROOT / "automation" / "wake" / "morning.sh"
    digest_key_script = REPO_ROOT / "automation" / "wake" / "digest-key.sh"
    for path in (WORKFLOW_PATH, SCRIPT_PATH, wake_script, digest_key_script):
        assert find_secret_issues(path.read_text(encoding="utf-8")) == []


def test_http_nodes_use_credential_references() -> None:
    """Each HTTP node names a credential and does not inline a header value."""
    workflow = _load_workflow()
    http_nodes = [
        node
        for node in workflow["nodes"]
        if str(node.get("type", "")).endswith("httpRequest")
    ]
    assert http_nodes
    for node in http_nodes:
        header_auth = (node.get("credentials") or {}).get("httpHeaderAuth") or {}
        assert header_auth.get("name")
        assert "api key header" not in find_secret_issues(json.dumps(node))


def test_workflow_cannot_submit_an_application() -> None:
    """Requests stay on discover and dry run, and avoid submit or apply routes."""
    workflow = _load_workflow()
    modes: list[str] = []
    for text in _walk_strings(workflow):
        if "dry_run" not in text:
            continue
        modes.extend(_MODE.findall(text))
        assert _DRY_RUN_FALSE.search(text) is None
    assert modes
    assert set(modes) == {"discover"}
    for node in workflow["nodes"]:
        if not str(node.get("type", "")).endswith("httpRequest"):
            continue
        url = str((node.get("parameters") or {}).get("url", ""))
        assert "submit" not in url.lower()
        assert _APPLY_ROUTE.search(url) is None


def test_workflow_has_digest_webhook_trigger() -> None:
    """The workflow starts from one secured webhook, not a schedule."""
    workflow = _load_workflow()
    schedules = [
        node
        for node in workflow["nodes"]
        if str(node.get("type", "")).endswith("scheduleTrigger")
    ]
    webhooks = [
        node
        for node in workflow["nodes"]
        if str(node.get("type", "")).endswith("webhook")
    ]
    assert schedules == []
    assert len(webhooks) == 1
    node = webhooks[0]
    assert node["name"] == "Digest webhook"
    params = node.get("parameters") or {}
    assert params.get("httpMethod") == "POST"
    assert params.get("path") == "job-raider-digest"
    assert params.get("authentication") == "headerAuth"
    assert params.get("responseMode") == "lastNode"
    header_auth = (node.get("credentials") or {}).get("httpHeaderAuth") or {}
    assert header_auth.get("name") == "Job Raider digest webhook"
    assert "Digest webhook" in workflow["connections"]


def test_telegram_chat_id_placeholder() -> None:
    """The committed chat id is the placeholder, not a real chat."""
    workflow = _load_workflow()
    values = [
        item.get("value")
        for node in workflow["nodes"]
        for item in (
            ((node.get("parameters") or {}).get("assignments") or {}).get("assignments")
            or []
        )
        if item.get("name") == "telegram_chat_id"
    ]
    assert values == ["SET_ME"]
