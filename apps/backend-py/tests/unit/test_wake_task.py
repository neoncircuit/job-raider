"""
Guard tests for the morning wake task and the 10:00 digest schedule.

The wake scripts must not hold a secret or a full host path. The generated
task file must wake the laptop on weekday mornings and must not store a
password.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
WAKE_DIR = REPO_ROOT / "automation" / "wake"
MORNING_PATH = WAKE_DIR / "morning.sh"
TASK_SCRIPT_PATH = WAKE_DIR / "make_task.sh"
WORKFLOW_PATH = REPO_ROOT / "automation" / "n8n" / "morning-digest.json"
_TASK_NS = "http://schemas.microsoft.com/windows/2004/02/mit/task"


def _host_path_finder() -> Any:
    """
    Load the host-path scanner from the neighbouring test module.

    Returns:
        The ``find_host_paths`` function.
    """
    spec = importlib.util.spec_from_file_location(
        "test_no_host_paths",
        Path(__file__).with_name("test_no_host_paths.py"),
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.find_host_paths


def _secret_finder() -> Any:
    """
    Load the secret scanner from the n8n workflow tests.

    Returns:
        The ``find_secret_issues`` function.
    """
    spec = importlib.util.spec_from_file_location(
        "test_n8n_workflow",
        Path(__file__).with_name("test_n8n_workflow.py"),
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.find_secret_issues


def _load_workflow() -> dict[str, Any]:
    """
    Load the morning digest workflow.

    Returns:
        The workflow object.
    """
    data = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def _local_name(tag: str) -> str:
    """
    Return an XML tag name without its namespace.

    Args:
        tag: The tag from ElementTree, which may include a namespace.

    Returns:
        The local name.
    """
    return tag.rsplit("}", 1)[-1]


def test_schedule_is_weekday_10() -> None:
    """The schedule node is 10:00 on Monday to Friday."""
    workflow = _load_workflow()
    triggers = [
        node
        for node in workflow["nodes"]
        if str(node.get("type", "")).endswith("scheduleTrigger")
    ]
    assert len(triggers) == 1
    assert triggers[0]["name"] == "Weekday 10:00"
    interval = triggers[0]["parameters"]["rule"]["interval"][0]
    assert interval["expression"] == "0 10 * * 1-5"
    assert "Weekday 08:00" not in workflow["connections"]
    assert "Weekday 10:00" in workflow["connections"]


def test_telegram_attribution_is_off() -> None:
    """Every Telegram node sets Append n8n Attribution to false."""
    workflow = _load_workflow()
    telegram_nodes = [
        node
        for node in workflow["nodes"]
        if str(node.get("type", "")).endswith("telegram")
    ]
    assert telegram_nodes
    for node in telegram_nodes:
        fields = (node.get("parameters") or {}).get("additionalFields") or {}
        assert fields.get("appendAttribution") is False


def test_wake_scripts_have_no_host_path_or_secret() -> None:
    """The wake scripts hold no secret-shaped string and no full host path."""
    find_host_paths = _host_path_finder()
    find_secret_issues = _secret_finder()
    for path in (MORNING_PATH, TASK_SCRIPT_PATH):
        text = path.read_text(encoding="utf-8")
        assert find_secret_issues(text) == []
        assert find_host_paths(text) == []


def test_generated_xml_wakes_on_weekdays_without_a_password(tmp_path: Path) -> None:
    """The task file wakes the laptop at 09:50 and stores no password."""
    env = os.environ.copy()
    env["PATH"] = "/usr/bin:/bin"
    env["WAKE_OUT_DIR"] = str(tmp_path)
    # CI runs outside WSL, where WSL_DISTRO_NAME is not set.
    env["WSL_DISTRO_NAME"] = "TestDistro"
    result = subprocess.run(
        ["bash", str(TASK_SCRIPT_PATH), "--out", str(tmp_path)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    xml_path = tmp_path / "job-raider-digest.xml"
    root = ET.parse(xml_path).getroot()
    tags = {_local_name(element.tag) for element in root.iter()}
    assert "Password" not in tags
    wake = [
        element for element in root.iter() if _local_name(element.tag) == "WakeToRun"
    ]
    assert len(wake) == 1
    assert (wake[0].text or "").strip().lower() == "true"
    logon = [
        element for element in root.iter() if _local_name(element.tag) == "LogonType"
    ]
    assert len(logon) == 1
    assert (logon[0].text or "").strip() == "InteractiveToken"
    user = [element for element in root.iter() if _local_name(element.tag) == "UserId"]
    assert len(user) == 1
    assert (user[0].text or "").strip() == "placeholder"
    start = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "StartBoundary"
    ]
    assert len(start) == 1
    assert "T09:50:00" in (start[0].text or "")
    days = {
        _local_name(element.tag)
        for element in root.iter()
        if _local_name(element.tag)
        in {
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday",
        }
    }
    assert days == {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday"}
    # Plugged in only: the laptop must not start the digest on battery (in a bag).
    on_battery = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "DisallowStartIfOnBatteries"
    ]
    assert len(on_battery) == 1
    assert (on_battery[0].text or "").strip().lower() == "true"
    arguments = [
        element for element in root.iter() if _local_name(element.tag) == "Arguments"
    ]
    assert len(arguments) == 1
    action = arguments[0].text or ""
    assert "WindowStyle Hidden" in action
    assert "wsl.exe" in action
    assert "-d " in action
    assert "automation/wake/morning.sh" in action
    assert "schtasks /Create" in result.stdout
    assert "schtasks /Delete" in result.stdout
    assert _TASK_NS in root.tag
