"""
Tests for the laptop or desktop choice of setup.sh.

Only the laptop sends the morning digest. Each test uses a temporary state
folder, so it does not read or change the choice of this computer.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.unit.test_setup_llmfit import SETUP_SH, guard_is_present
from tests.unit.test_wake_task import (
    _MONDAY,
    TASK_SCRIPT_PATH,
    WAKE_DIR,
    _run_morning,
    _webhook_calls,
)

DEVICE_SCRIPT = WAKE_DIR / "device.sh"

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None, reason="bash is not available"
)


def _run(command: list[str], state_dir: Path, **extra: str) -> tuple[int, str]:
    """
    Run a command with a temporary state folder and no terminal.

    Args:
        command: Program and arguments.
        state_dir: Folder for the saved choice.
        extra: More environment variables.

    Returns:
        The exit code, and the output with the errors.
    """
    env = {**os.environ, "DIGEST_STATE_DIR": str(state_dir), **extra}
    done = subprocess.run(
        command,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return done.returncode, done.stdout + done.stderr


def _run_step(state_dir: Path, args: str = "", answers: str = "") -> tuple[int, str]:
    """
    Source setup.sh and run only the step that chooses the computer.

    Args:
        state_dir: Folder for the saved choice.
        args: Arguments for ``parse_args``.
        answers: Typed answers, one in each line. Empty means no terminal.

    Returns:
        The exit code, and the output with the check results.
    """
    if not guard_is_present():
        pytest.fail("setup.sh would run the whole setup when sourced; not sourced")
    call = "choose_device"
    if answers:
        call = f"has_terminal() {{ return 0; }}; choose_device <<< $'{answers}'"
    script = (
        f'source "{SETUP_SH}" > /dev/null; parse_args {args}; {call}; '
        "printf '%s\\n' \"${CHECK_RESULTS[@]}\""
    )
    return _run(["bash", "-c", script], state_dir)


def _saved(state_dir: Path) -> str:
    """
    Return the saved choice.

    Args:
        state_dir: Folder for the saved choice.

    Returns:
        "laptop", "desktop", or "" when there is no choice.
    """
    path = state_dir / "device"
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


@pytest.mark.parametrize("device", ["laptop", "desktop"])
def test_device_script_saves_and_shows_the_choice(tmp_path: Path, device: str) -> None:
    """The choice stays for the next call."""
    assert _run(["bash", str(DEVICE_SCRIPT), device], tmp_path)[0] == 0

    code, out = _run(["bash", str(DEVICE_SCRIPT)], tmp_path)

    assert code == 0
    assert out.strip() == device


def test_device_script_refuses_another_word(tmp_path: Path) -> None:
    """A typing error does not change the choice."""
    code, out = _run(["bash", str(DEVICE_SCRIPT), "dekstop"], tmp_path)

    assert code == 2
    assert "Usage" in out
    assert _saved(tmp_path) == ""


@pytest.mark.parametrize(
    ("answers", "expected"),
    [("1", "laptop"), ("2", "desktop"), ("x\\n2", "desktop")],
)
def test_setup_asks_and_saves_the_answer(
    tmp_path: Path, answers: str, expected: str
) -> None:
    """Setup asks again after a wrong answer."""
    code, out = _run_step(tmp_path, answers=answers)

    assert code == 0
    assert _saved(tmp_path) == expected
    assert f"PASS|This computer: {expected}" in out


def test_setup_option_skips_the_question(tmp_path: Path) -> None:
    """--device works without a terminal."""
    code, _out = _run_step(tmp_path, args="--device=desktop")

    assert code == 0
    assert _saved(tmp_path) == "desktop"


def test_setup_refuses_a_wrong_device_option(tmp_path: Path) -> None:
    """A wrong value stops setup before any step."""
    code, out = _run_step(tmp_path, args="--device=tablet")

    assert code == 2
    assert "--device" in out


def test_setup_keeps_an_earlier_choice(tmp_path: Path) -> None:
    """A second setup does not ask again."""
    _run(["bash", str(DEVICE_SCRIPT), "desktop"], tmp_path)

    code, out = _run_step(tmp_path, answers="1")

    assert code == 0
    assert _saved(tmp_path) == "desktop"
    assert "make device" in out


def test_setup_does_not_wait_without_a_terminal(tmp_path: Path) -> None:
    """An automatic setup continues with a warning and saves nothing."""
    code, out = _run_step(tmp_path)

    assert code == 0
    assert _saved(tmp_path) == ""
    assert "WARN|This computer: not chosen" in out


@pytest.mark.parametrize(("device", "calls"), [("desktop", 0), ("laptop", 1)])
def test_only_the_laptop_sends_the_digest(
    tmp_path: Path, device: str, calls: int
) -> None:
    """A desktop sends nothing, also when the Windows tasks exist there."""
    state_dir = tmp_path / "state"
    _run(["bash", str(DEVICE_SCRIPT), device], state_dir)

    result, log_path, fake = _run_morning(tmp_path, day=_MONDAY, clock="10:45")

    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == calls
    log = log_path.read_text(encoding="utf-8")
    assert ("set as the desktop" in log) is (device == "desktop")


def test_desktop_gets_no_windows_task_files(tmp_path: Path) -> None:
    """make wake-task stops on the desktop and says why."""
    _run(["bash", str(DEVICE_SCRIPT), "desktop"], tmp_path)
    out_dir = tmp_path / "out"

    code, out = _run(
        ["bash", str(TASK_SCRIPT_PATH), "--out", str(out_dir)],
        tmp_path,
        WSL_DISTRO_NAME="Ubuntu",
    )

    assert code == 1
    assert "make device DEVICE=laptop" in out
    assert not out_dir.exists()
