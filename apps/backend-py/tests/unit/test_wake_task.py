"""
Guard tests for the wake tasks and the morning digest script.

The wake scripts must not hold a secret or a full host path. The generated
task files must match the wake and catch-up rules. The morning script uses
fake services on PATH for the decision table.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
WAKE_DIR = REPO_ROOT / "automation" / "wake"
MORNING_PATH = WAKE_DIR / "morning.sh"
DIGEST_KEY_SCRIPT = WAKE_DIR / "digest-key.sh"
TASK_SCRIPT_PATH = WAKE_DIR / "make_task.sh"
_MONDAY = "2026-12-14"
_SATURDAY = "2026-12-12"
_TEST_KEY = "deadbeef" * 8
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


def test_workflow_has_no_schedule_trigger() -> None:
    """The workflow does not use a Schedule Trigger node."""
    workflow = _load_workflow()
    schedules = [
        node
        for node in workflow["nodes"]
        if str(node.get("type", "")).endswith("scheduleTrigger")
    ]
    assert schedules == []
    assert "Digest webhook" in workflow["connections"]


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
    for path in (
        MORNING_PATH,
        TASK_SCRIPT_PATH,
        DIGEST_KEY_SCRIPT,
        WAKE_DIR / "device.sh",
        WAKE_DIR / "taps.sh",
        WAKE_DIR / "telegram_taps.py",
    ):
        text = path.read_text(encoding="utf-8")
        assert find_secret_issues(text) == []
        assert find_host_paths(text) == []


def _local_epoch(day: str, clock: str) -> int:
    """
    Parse a local date and time to a Unix epoch.

    Args:
        day: A date string that GNU date accepts, for example 2026-12-14.
        clock: A time of day, for example 10:45.

    Returns:
        Seconds since the Unix epoch.
    """
    result = subprocess.run(
        ["date", "-d", f"{day} {clock}", "+%s"],
        check=True,
        capture_output=True,
        text=True,
    )
    return int(result.stdout.strip())


@dataclass(frozen=True)
class _FakeWakeBin:
    """Paths for fake morning digest helpers."""

    bin_dir: Path
    curl_log: Path
    systemd_log: Path
    sleep_gate: Path
    sleep_release: Path
    taps_runner: Path
    taps_log: Path


def _install_fake_wake_bin(tmp_path: Path) -> _FakeWakeBin:
    """
    Write stand-in curl, systemctl, systemd-run, and sleep scripts.

    Args:
        tmp_path: A pytest temporary directory.

    Returns:
        Paths to the fake bin folder and its logs.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    curl_log = tmp_path / "curl.log"
    systemd_log = tmp_path / "systemd.log"
    sleep_gate = tmp_path / "sleep-started"
    sleep_release = tmp_path / "sleep-release"
    taps_log = tmp_path / "taps.log"
    taps_runner = bin_dir / "job-raider-taps-runner"
    taps_runner.write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail
LOG="{taps_log}"
echo "$*" >>"$LOG"
echo "taps-runner $*"
if [[ "$2" == "sync" ]]; then
  if [[ -n "${{FAKE_TAPS_SYNC_SLEEP:-}}" ]]; then
    PATH=/usr/bin:/bin command sleep "${{FAKE_TAPS_SYNC_SLEEP}}"
  fi
  exit "${{FAKE_TAPS_SYNC_EXIT:-0}}"
fi
if [[ "$2" == "attach" ]]; then
  if [[ -f "${{DIGEST_STATE_DIR}}/sent-$(date +%Y-%m-%d)" ]] || ls "${{DIGEST_STATE_DIR}}"/sent-* >/dev/null 2>&1; then
    echo "marker-present-at-attach" >>"$LOG"
  else
    echo "marker-missing-at-attach" >>"$LOG"
  fi
  if [[ -n "${{FAKE_TAPS_ATTACH_SLEEP:-}}" ]]; then
    PATH=/usr/bin:/bin command sleep "${{FAKE_TAPS_ATTACH_SLEEP}}"
  fi
  exit "${{FAKE_TAPS_ATTACH_EXIT:-0}}"
fi
exit 0
""",
        encoding="utf-8",
    )
    taps_runner.chmod(0o755)
    (bin_dir / "curl").write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail
LOG="{curl_log}"
echo "curl $*" >>"$LOG"
url=""
max_time=""
o_file=""
prev=""
for arg in "$@"; do
  if [[ "$prev" == "--max-time" ]]; then
    max_time="$arg"
  fi
  if [[ "$prev" == "-o" ]]; then
    o_file="$arg"
  fi
  prev="$arg"
  case "$arg" in
    http://*|https://*) url="$arg" ;;
  esac
done
nth_code() {{
  # One code for each call to the URL part $1, in turn; the last code repeats.
  local -a codes
  local index
  read -r -a codes <<<"$2"
  index=$(($(grep -c "$1" "$LOG") - 1))
  if ((index >= ${{#codes[@]}})); then
    index=$((${{#codes[@]}} - 1))
  fi
  printf '%s' "${{codes[$index]}}"
}}
case "$url" in
  http://127.0.0.1:8000/api/health)
    nth_code "8000/api/health" "${{FAKE_HEALTH_BACKEND:-503}}"
    exit 0
    ;;
  http://127.0.0.1:5678/healthz)
    printf '%s' "${{FAKE_HEALTH_N8N:-200}}"
    exit 0
    ;;
  http://127.0.0.1:5678/webhook/job-raider-digest)
    if [[ -n "${{FAKE_CURL_SLEEP_SEC:-}}" && -n "$max_time" && "${{FAKE_CURL_SLEEP_SEC}}" -gt "$max_time" ]]; then
      printf '000'
      exit 0
    fi
    if [[ -n "${{FAKE_CURL_SLEEP_SEC:-}}" ]]; then
      # Use the real sleep: the fake sleep on PATH waits for the test.
      PATH=/usr/bin:/bin command sleep "${{FAKE_CURL_SLEEP_SEC}}"
    fi
    if [[ -n "$o_file" ]]; then
      printf '%s' "${{FAKE_WEBHOOK_BODY:-{{\\"message_id\\":1,\\"chat\\":{{\\"id\\":1}},\\"text\\":\\"digest\\"}}}}" >"$o_file"
    fi
    nth_code "webhook/job-raider-digest" "${{FAKE_WEBHOOK_CODES:-${{FAKE_WEBHOOK_CODE:-200}}}}"
    exit 0
    ;;
esac
printf '000'
exit 0
""",
        encoding="utf-8",
    )
    (bin_dir / "systemctl").write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail
LOG="{systemd_log}"
if [[ "$1" == "--user" ]]; then
  shift
fi
case "$1" in
  is-active)
    unit="$2"
    if [[ "$unit" == "--quiet" ]]; then
      unit="$3"
    fi
    echo "is-active $unit" >>"$LOG"
    if [[ "$unit" == "job-raider-n8n" ]]; then
      printf '%s' "${{FAKE_N8N_STATE:-inactive}}"
      exit 0
    fi
    if [[ "$unit" == "job-raider-taps" ]]; then
      state="${{FAKE_TAPS_STATE:-inactive}}"
      printf '%s' "$state"
      if [[ "$state" == "active" ]]; then
        exit 0
      fi
      exit 3
    fi
    printf '%s' "${{FAKE_API_STATE:-inactive}}"
    ;;
  start)
    echo "start $2" >>"$LOG"
    ;;
  restart)
    echo "restart $2" >>"$LOG"
    ;;
  enable)
    echo "enable $2" >>"$LOG"
    ;;
  daemon-reload)
    echo "daemon-reload" >>"$LOG"
    ;;
  stop)
    echo "stop $2" >>"$LOG"
    ;;
  reset-failed)
    ;;
esac
exit 0
""",
        encoding="utf-8",
    )
    (bin_dir / "systemd-run").write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail
LOG="{systemd_log}"
echo "systemd-run $*" >>"$LOG"
exit 0
""",
        encoding="utf-8",
    )
    (bin_dir / "sleep").write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail
GATE="{sleep_gate}"
RELEASE="{sleep_release}"
EPOCH_FILE="${{DIGEST_NOW_EPOCH_FILE:-}}"
# The real sleep. A bare "sleep" here would start this fake again.
REAL_SLEEP="$(PATH=/usr/bin:/bin command -v sleep)"
if [[ -n "$EPOCH_FILE" ]]; then
  touch "$GATE"
  tries=0
  while [[ ! -f "$RELEASE" ]]; do
    tries=$((tries + 1))
    if ((tries > 3000)); then
      echo "fake sleep: no release after 30 s" >&2
      exit 1
    fi
    "$REAL_SLEEP" 0.01
  done
  if [[ -n "${{DIGEST_WAKE_TO_EPOCH:-}}" ]]; then
    printf '%s' "${{DIGEST_WAKE_TO_EPOCH}}" >"$EPOCH_FILE"
  fi
  exit 0
fi
exec "$REAL_SLEEP" "$@"
""",
        encoding="utf-8",
    )
    for script in ("curl", "systemctl", "systemd-run", "sleep"):
        path = bin_dir / script
        path.chmod(0o755)
    return _FakeWakeBin(
        bin_dir=bin_dir,
        curl_log=curl_log,
        systemd_log=systemd_log,
        sleep_gate=sleep_gate,
        sleep_release=sleep_release,
        taps_runner=taps_runner,
        taps_log=taps_log,
    )


_TAPS_ENV_KEYS = (
    "HOME",
    "XDG_CONFIG_HOME",
    "TELEGRAM_BOT_TOKEN_FILE",
    "TELEGRAM_TAPS_STATE_DIR",
    "JOB_RAIDER_TAPS_RUNNER",
)


def _wake_env(
    tmp_path: Path,
    fake: _FakeWakeBin,
    *,
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    """
    Build a morning-script environment that cannot touch the user service.

    Args:
        tmp_path: Temporary folder for HOME and state.
        fake: Stand-in binaries, including the taps runner.
        extra: Extra variables to set after isolation.

    Returns:
        Environment mapping for morning.sh.
    """
    env = os.environ.copy()
    for key in _TAPS_ENV_KEYS:
        env.pop(key, None)
    home = tmp_path / "home"
    config = home / ".config"
    token = config / "job-raider" / "telegram-bot-token"
    state = tmp_path / "taps-state"
    home.mkdir(parents=True, exist_ok=True)
    config.mkdir(parents=True, exist_ok=True)
    state.mkdir(parents=True, exist_ok=True)
    env["HOME"] = str(home)
    env["XDG_CONFIG_HOME"] = str(config)
    env["TELEGRAM_BOT_TOKEN_FILE"] = str(token)
    env["TELEGRAM_TAPS_STATE_DIR"] = str(state)
    env["JOB_RAIDER_TAPS_RUNNER"] = str(fake.taps_runner)
    env["PATH"] = f"{fake.bin_dir}:/usr/bin:/bin"
    if extra:
        env.update(extra)
    return env


def _run_morning(
    tmp_path: Path,
    *,
    day: str,
    clock: str,
    marker: bool = False,
    env_extra: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], Path, _FakeWakeBin]:
    """
    Run morning.sh with a fake clock and stand-ins on PATH.

    Args:
        tmp_path: A pytest temporary directory.
        day: Local date for the fake clock.
        clock: Local time for the fake clock.
        marker: When true, create today's sent marker before the run.
        env_extra: Extra environment variables for the script.

    Returns:
        The completed process, the log file path, and fake bin paths.
    """
    fake = _install_fake_wake_bin(tmp_path)
    state_dir = tmp_path / "state"
    log_dir = tmp_path / "logs"
    key_file = tmp_path / "digest-webhook-key"
    epoch_file = tmp_path / "now.epoch"
    epoch = _local_epoch(day, clock)
    epoch_file.write_text(str(epoch), encoding="utf-8")
    key_file.write_text(_TEST_KEY, encoding="utf-8")
    key_file.chmod(0o600)
    if marker:
        state_dir.mkdir(parents=True, exist_ok=True)
        marker_name = day
        (state_dir / f"sent-{marker_name}").touch()
    env = _wake_env(
        tmp_path,
        fake,
        extra={
            "DIGEST_STATE_DIR": str(state_dir),
            "DIGEST_LOG_DIR": str(log_dir),
            "DIGEST_KEY_FILE": str(key_file),
            "DIGEST_NOW_EPOCH": str(epoch),
            "DIGEST_NOW_EPOCH_FILE": str(epoch_file),
            "FAKE_HEALTH_BACKEND": "200",
            "FAKE_N8N_STATE": "active",
        },
    )
    if env_extra:
        env.update(env_extra)
    result = subprocess.run(
        ["bash", str(MORNING_PATH)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path = log_dir / f"morning-{day}.log"
    return result, log_path, fake


def _webhook_calls(curl_log: Path) -> int:
    """
    Count digest webhook calls in the fake curl log.

    Args:
        curl_log: The log file written by the fake curl script.

    Returns:
        The number of POSTs to the digest webhook.
    """
    if not curl_log.is_file():
        return 0
    lines = curl_log.read_text(encoding="utf-8").splitlines()
    return sum(1 for line in lines if "webhook/job-raider-digest" in line)


def test_morning_decision_table_rows(tmp_path: Path) -> None:
    """R1: each handoff row gives the expected webhook and marker behaviour."""
    result, log_path, fake = _run_morning(tmp_path, day=_MONDAY, clock="10:45")
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert (tmp_path / "state" / f"sent-{_MONDAY}").is_file()
    assert _TEST_KEY not in log_path.read_text(encoding="utf-8")
    assert _TEST_KEY not in fake.curl_log.read_text(encoding="utf-8")

    result, log_path, fake = _run_morning(
        tmp_path / "m2", day=_MONDAY, clock="10:45", marker=True
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 0
    assert "digest marker exists" in log_path.read_text(encoding="utf-8")

    result, _, fake = _run_morning(tmp_path / "m3", day=_MONDAY, clock="18:30")
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 0

    result, _, fake = _run_morning(tmp_path / "m4", day=_SATURDAY, clock="11:00")
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 0

    m5 = tmp_path / "m5"
    fake = _install_fake_wake_bin(m5)
    fake.sleep_release.touch()
    (m5 / "digest-webhook-key").write_text(_TEST_KEY, encoding="utf-8")
    epoch = _local_epoch(_MONDAY, "09:50")
    epoch_file = m5 / "now.epoch"
    epoch_file.write_text(str(epoch), encoding="utf-8")
    env = _wake_env(
        m5,
        fake,
        extra={
            "DIGEST_STATE_DIR": str(m5 / "state"),
            "DIGEST_LOG_DIR": str(m5 / "logs"),
            "DIGEST_KEY_FILE": str(m5 / "digest-webhook-key"),
            "DIGEST_NOW_EPOCH": str(epoch),
            "DIGEST_NOW_EPOCH_FILE": str(epoch_file),
            "DIGEST_WAKE_TO_EPOCH": str(_local_epoch(_MONDAY, "10:00")),
            "FAKE_HEALTH_BACKEND": "200",
            "FAKE_N8N_STATE": "active",
        },
    )
    result = subprocess.run(
        ["bash", str(MORNING_PATH)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    log_path = m5 / "logs" / f"morning-{_MONDAY}.log"
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert (m5 / "state" / f"sent-{_MONDAY}").is_file()
    assert "waiting until" in log_path.read_text(encoding="utf-8")

    m6 = tmp_path / "m6"
    fake = _install_fake_wake_bin(m6)
    state_dir = m6 / "state"
    log_dir = m6 / "logs"
    key_file = m6 / "digest-webhook-key"
    epoch_file = m6 / "now.epoch"
    epoch = _local_epoch(_MONDAY, "09:50")
    epoch_file.write_text(str(epoch), encoding="utf-8")
    key_file.write_text(_TEST_KEY, encoding="utf-8")
    env = _wake_env(
        m6,
        fake,
        extra={
            "DIGEST_STATE_DIR": str(state_dir),
            "DIGEST_LOG_DIR": str(log_dir),
            "DIGEST_KEY_FILE": str(key_file),
            "DIGEST_NOW_EPOCH": str(epoch),
            "DIGEST_NOW_EPOCH_FILE": str(epoch_file),
            "DIGEST_AT": "09:51",
            "DIGEST_WAKE_TO_EPOCH": str(_local_epoch(_MONDAY, "09:51")),
            "FAKE_HEALTH_BACKEND": "200",
            "FAKE_N8N_STATE": "active",
        },
    )
    proc = subprocess.Popen(
        ["bash", str(MORNING_PATH)],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    for _ in range(200):
        if fake.sleep_gate.is_file():
            break
        subprocess.run(["sleep", "0.05"], check=False)
    (state_dir / f"sent-{_MONDAY}").touch()
    fake.sleep_release.touch()
    stdout, stderr = proc.communicate(timeout=30)
    assert proc.returncode == 0, stderr
    assert _webhook_calls(fake.curl_log) == 0

    result, log_path, fake = _run_morning(
        tmp_path / "m7",
        day=_MONDAY,
        clock="10:45",
        env_extra={"FAKE_WEBHOOK_CODE": "500"},
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert not (tmp_path / "m7" / "state" / f"sent-{_MONDAY}").is_file()
    assert "webhook answered 500" in log_path.read_text(encoding="utf-8")

    result, log_path, fake = _run_morning(
        tmp_path / "m8",
        day=_MONDAY,
        clock="10:45",
        env_extra={
            "FAKE_CURL_SLEEP_SEC": "3",
            "DIGEST_WEBHOOK_TIMEOUT_SEC": "1",
        },
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert not (tmp_path / "m8" / "state" / f"sent-{_MONDAY}").is_file()

    result, log_path, fake = _run_morning(
        tmp_path / "m9",
        day=_MONDAY,
        clock="10:45",
        env_extra={"FAKE_HEALTH_BACKEND": "200", "FAKE_N8N_STATE": "active"},
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    systemd_text = fake.systemd_log.read_text(encoding="utf-8")
    assert "systemd-run" not in systemd_text
    assert "stop job-raider-api" not in systemd_text
    assert "this script did not start the backend" in log_path.read_text(
        encoding="utf-8"
    )


def test_morning_runs_taps_sync_before_webhook(tmp_path: Path) -> None:
    """R4: taps sync runs before the digest webhook when the backend is ready."""
    result, log_path, fake = _run_morning(tmp_path, day=_MONDAY, clock="10:45")
    assert result.returncode == 0
    log_text = log_path.read_text(encoding="utf-8")
    assert log_text.index("telegram taps sync") < log_text.index("call digest webhook")
    taps_text = fake.taps_log.read_text(encoding="utf-8")
    assert "sync" in taps_text


def test_morning_attaches_buttons_after_webhook(tmp_path: Path) -> None:
    """R4: taps attach runs after a successful webhook response."""
    result, _, fake = _run_morning(tmp_path, day=_MONDAY, clock="10:45")
    assert result.returncode == 0
    taps_text = fake.taps_log.read_text(encoding="utf-8")
    assert " attach " in taps_text or taps_text.rstrip().endswith("attach")


def test_morning_writes_marker_before_attach(tmp_path: Path) -> None:
    """Script correction 1: the day marker exists before attach runs."""
    result, _, fake = _run_morning(tmp_path, day=_MONDAY, clock="10:45")
    assert result.returncode == 0
    log_text = fake.taps_log.read_text(encoding="utf-8")
    assert "marker-present-at-attach" in log_text
    assert "marker-missing-at-attach" not in log_text


def test_morning_logs_taps_output(tmp_path: Path) -> None:
    """Script correction 2: sync and attach output is in the day log."""
    result, log_path, _ = _run_morning(tmp_path, day=_MONDAY, clock="10:45")
    assert result.returncode == 0
    log_text = log_path.read_text(encoding="utf-8")
    assert "taps-runner" in log_text


def test_morning_starts_taps_service_when_token_exists(tmp_path: Path) -> None:
    """Script correction 3: morning.sh starts the tap listener when it is down."""
    token = tmp_path / "telegram-bot-token"
    token.write_text("not-a-real-token", encoding="utf-8")
    result, _, fake = _run_morning(
        tmp_path,
        day=_MONDAY,
        clock="10:45",
        env_extra={
            "TELEGRAM_BOT_TOKEN_FILE": str(token),
            "FAKE_TAPS_STATE": "inactive",
        },
    )
    assert result.returncode == 0
    systemd_text = fake.systemd_log.read_text(encoding="utf-8")
    assert "restart job-raider-taps" in systemd_text


def test_taps_up_restarts_listener_service(tmp_path: Path) -> None:
    """Handoff 4: taps.sh up restarts the systemd unit so new code loads."""
    fake = _install_fake_wake_bin(tmp_path)
    env = _wake_env(tmp_path, fake)
    token = Path(env["TELEGRAM_BOT_TOKEN_FILE"])
    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text("not-a-real-token", encoding="utf-8")
    token.chmod(0o600)
    env["DIGEST_STATE_DIR"] = str(tmp_path / "digest-state")
    result = subprocess.run(
        ["bash", str(WAKE_DIR / "taps.sh"), "up"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    lines = [
        line.strip()
        for line in fake.systemd_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert "restart job-raider-taps" in lines
    assert "start job-raider-taps" not in lines


def test_morning_taps_hang_still_one_digest(tmp_path: Path) -> None:
    """R4: a hung sync or attach still yields one webhook call and a marker."""
    result, _, fake = _run_morning(
        tmp_path,
        day=_MONDAY,
        clock="10:45",
        env_extra={
            "FAKE_TAPS_SYNC_SLEEP": "8",
            "FAKE_TAPS_ATTACH_SLEEP": "8",
            "DIGEST_TAPS_TIMEOUT_SEC": "1",
        },
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert (tmp_path / "state" / f"sent-{_MONDAY}").is_file()


def test_morning_taps_errors_still_one_digest(tmp_path: Path) -> None:
    """R4: sync or attach errors still yield one webhook call and a marker."""
    result, log_path, fake = _run_morning(
        tmp_path,
        day=_MONDAY,
        clock="10:45",
        env_extra={"FAKE_TAPS_SYNC_EXIT": "1", "FAKE_TAPS_ATTACH_EXIT": "1"},
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert (tmp_path / "state" / f"sent-{_MONDAY}").is_file()
    log_text = log_path.read_text(encoding="utf-8")
    assert "telegram taps sync error" in log_text or "sync error" in log_text


def test_morning_lock_allows_one_webhook_call(tmp_path: Path) -> None:
    """R2: two copies that start together make one webhook call."""
    fake = _install_fake_wake_bin(tmp_path)
    state_dir = tmp_path / "state"
    log_dir = tmp_path / "logs"
    key_file = tmp_path / "digest-webhook-key"
    epoch_file = tmp_path / "now.epoch"
    epoch = _local_epoch(_MONDAY, "10:45")
    epoch_file.write_text(str(epoch), encoding="utf-8")
    key_file.write_text(_TEST_KEY, encoding="utf-8")
    env = _wake_env(
        tmp_path,
        fake,
        extra={
            "DIGEST_STATE_DIR": str(state_dir),
            "DIGEST_LOG_DIR": str(log_dir),
            "DIGEST_KEY_FILE": str(key_file),
            "DIGEST_NOW_EPOCH": str(epoch),
            "DIGEST_NOW_EPOCH_FILE": str(epoch_file),
            "FAKE_CURL_SLEEP_SEC": "2",
            "FAKE_HEALTH_BACKEND": "200",
            "FAKE_N8N_STATE": "active",
        },
    )
    first = subprocess.Popen(
        ["bash", str(MORNING_PATH)],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    second = subprocess.run(
        ["bash", str(MORNING_PATH)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    first.wait(timeout=60)
    assert first.returncode == 0
    assert second.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1


def test_generated_xml_wakes_on_weekdays_without_a_password(tmp_path: Path) -> None:
    """The task file wakes the laptop at 09:50 and stores no password."""
    env = os.environ.copy()
    env["PATH"] = "/usr/bin:/bin"
    env["WAKE_OUT_DIR"] = str(tmp_path)
    # The saved choice of this computer must not change the test.
    env["DIGEST_STATE_DIR"] = str(tmp_path / "state")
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
    assert result.stdout.count("schtasks /Create") == 2
    assert result.stdout.count("Job Raider morning digest") >= 1
    assert "Job Raider digest catch-up" in result.stdout
    assert _TASK_NS in root.tag


def test_catch_up_task_xml(tmp_path: Path) -> None:
    """R4: the catch-up task runs at logon and 10:00 without waking on battery."""
    env = os.environ.copy()
    env["PATH"] = "/usr/bin:/bin"
    env["WAKE_OUT_DIR"] = str(tmp_path)
    # The saved choice of this computer must not change the test.
    env["DIGEST_STATE_DIR"] = str(tmp_path / "state")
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
    xml_path = tmp_path / "job-raider-digest-catch-up.xml"
    root = ET.parse(xml_path).getroot()
    tags = {_local_name(element.tag) for element in root.iter()}
    assert "Password" not in tags
    wake = [
        element for element in root.iter() if _local_name(element.tag) == "WakeToRun"
    ]
    assert len(wake) == 1
    assert (wake[0].text or "").strip().lower() == "false"
    on_battery = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "DisallowStartIfOnBatteries"
    ]
    assert len(on_battery) == 1
    assert (on_battery[0].text or "").strip().lower() == "false"
    start_when = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "StartWhenAvailable"
    ]
    assert len(start_when) == 1
    assert (start_when[0].text or "").strip().lower() == "true"
    logon = [
        element for element in root.iter() if _local_name(element.tag) == "LogonTrigger"
    ]
    assert len(logon) == 1
    # A logon trigger with no user means "any user", which needs admin rights.
    logon_user = [
        element for element in logon[0].iter() if _local_name(element.tag) == "UserId"
    ]
    principal_user = [
        element
        for principal in root.iter()
        if _local_name(principal.tag) == "Principal"
        for element in principal
        if _local_name(element.tag) == "UserId"
    ]
    assert len(logon_user) == 1
    assert len(principal_user) == 1
    assert (logon_user[0].text or "").strip() == (principal_user[0].text or "").strip()
    assert (logon_user[0].text or "").strip() != ""
    start = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "StartBoundary"
    ]
    assert len(start) == 1
    assert "T10:00:00" in (start[0].text or "")
    policy = [
        element
        for element in root.iter()
        if _local_name(element.tag) == "MultipleInstancesPolicy"
    ]
    assert len(policy) == 1
    assert (policy[0].text or "").strip() == "IgnoreNew"


def test_morning_retries_webhook_while_n8n_registers_it(tmp_path: Path) -> None:
    """A 404 just after n8n starts is retried until the webhook answers."""
    result, log_path, fake = _run_morning(
        tmp_path / "r1",
        day=_MONDAY,
        clock="10:45",
        env_extra={
            "FAKE_WEBHOOK_CODES": "404 404 200",
            "DIGEST_WEBHOOK_RETRY_SEC": "0",
        },
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 3
    assert (tmp_path / "r1" / "state" / f"sent-{_MONDAY}").is_file()
    text = log_path.read_text(encoding="utf-8")
    assert "webhook answered 404; try again" in text
    assert "webhook answered 200; marker written" in text


def test_morning_gives_up_after_the_404_tries(tmp_path: Path) -> None:
    """A webhook that never registers stops after the set number of tries."""
    result, log_path, fake = _run_morning(
        tmp_path / "r2",
        day=_MONDAY,
        clock="10:45",
        env_extra={
            "FAKE_WEBHOOK_CODES": "404",
            "DIGEST_WEBHOOK_RETRY_SEC": "0",
            "DIGEST_WEBHOOK_404_TRIES": "4",
        },
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 4
    assert not (tmp_path / "r2" / "state" / f"sent-{_MONDAY}").is_file()
    assert "webhook answered 404" in log_path.read_text(encoding="utf-8")


def test_morning_does_not_retry_other_errors(tmp_path: Path) -> None:
    """Only 404 is retried; a 500 ends the run as before."""
    result, _, fake = _run_morning(
        tmp_path / "r3",
        day=_MONDAY,
        clock="10:45",
        env_extra={"FAKE_WEBHOOK_CODES": "500 200", "DIGEST_WEBHOOK_RETRY_SEC": "0"},
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1


def test_morning_waits_for_a_slow_backend(tmp_path: Path) -> None:
    """A backend that answers late still gets a normal digest and a marker."""
    result, log_path, fake = _run_morning(
        tmp_path,
        day=_MONDAY,
        clock="10:00",
        env_extra={
            "FAKE_HEALTH_BACKEND": "000 000 200",
            "DIGEST_BACKEND_WAIT_SEC": "0",
            "DIGEST_BACKEND_TRIES": "3",
        },
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert (tmp_path / "state" / f"sent-{_MONDAY}").is_file()
    assert "stop job-raider-api" in fake.systemd_log.read_text(encoding="utf-8")
    assert "marker written" in log_path.read_text(encoding="utf-8")


def test_morning_writes_no_marker_when_the_backend_never_answers(
    tmp_path: Path,
) -> None:
    """The user gets the warning message, and a later run can still send."""
    result, log_path, fake = _run_morning(
        tmp_path,
        day=_MONDAY,
        clock="10:00",
        env_extra={
            "FAKE_HEALTH_BACKEND": "000",
            "DIGEST_BACKEND_WAIT_SEC": "0",
            "DIGEST_BACKEND_TRIES": "2",
        },
    )
    assert result.returncode == 0
    assert _webhook_calls(fake.curl_log) == 1
    assert not (tmp_path / "state" / f"sent-{_MONDAY}").is_file()
    text = log_path.read_text(encoding="utf-8")
    assert "the backend was not running; no marker" in text
    assert "marker written" not in text


def test_morning_does_not_start_a_backend_that_is_still_starting(
    tmp_path: Path,
) -> None:
    """A live unit that does not answer yet is waited for, not started again."""
    result, log_path, fake = _run_morning(
        tmp_path,
        day=_MONDAY,
        clock="10:00",
        env_extra={
            "FAKE_HEALTH_BACKEND": "000 200",
            "FAKE_API_STATE": "active",
            "DIGEST_BACKEND_WAIT_SEC": "0",
            "DIGEST_BACKEND_TRIES": "2",
        },
    )
    assert result.returncode == 0
    assert "systemd-run" not in fake.systemd_log.read_text(encoding="utf-8")
    assert "still starting" in log_path.read_text(encoding="utf-8")
    assert (tmp_path / "state" / f"sent-{_MONDAY}").is_file()


def _default_state_snapshot() -> dict[str, float]:
    """
    Record names and mtimes in the default tap state folder.

    Returns:
        Mapping of file name to modification time. Empty when the folder is missing.
    """
    state_dir = WAKE_DIR / "state"
    if not state_dir.is_dir():
        return {}
    snapshot: dict[str, float] = {}
    for path in state_dir.iterdir():
        if path.is_file():
            snapshot[path.name] = path.stat().st_mtime
    return snapshot


def test_wake_tests_do_not_write_home_or_default_state(tmp_path: Path) -> None:
    """Handoff 3 fault 2: wake tests must not write the user service or default state."""
    if os.environ.get("WAKE_TASK_ISOLATION_CHILD") == "1":
        return
    home = tmp_path / "home"
    token = home / ".config" / "job-raider" / "telegram-bot-token"
    token.parent.mkdir(parents=True)
    token.write_text("not-a-real-token", encoding="utf-8")
    token.chmod(0o600)
    before = _default_state_snapshot()
    env = os.environ.copy()
    env["HOME"] = str(home)
    env.pop("XDG_CONFIG_HOME", None)
    env.pop("TELEGRAM_BOT_TOKEN_FILE", None)
    env.pop("TELEGRAM_TAPS_STATE_DIR", None)
    env.pop("JOB_RAIDER_TAPS_RUNNER", None)
    env["WAKE_TASK_ISOLATION_CHILD"] = "1"
    env["JOB_RAIDER_API_BASE"] = "http://127.0.0.1:1"
    env["TELEGRAM_API_BASE"] = "http://127.0.0.1:1/bot"
    basetemp = tmp_path / "pytest-tmp"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/unit/test_wake_task.py",
            "-q",
            f"--basetemp={basetemp}",
            "-k",
            "not test_wake_tests_do_not_write_home_or_default_state",
        ],
        cwd=str(Path(__file__).resolve().parents[2]),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    service = home / ".config" / "systemd" / "user" / "job-raider-taps.service"
    home_state = list(home.rglob("taps.json"))
    after = _default_state_snapshot()
    assert not service.exists(), "wake tests wrote a service file in HOME"
    assert home_state == [], "wake tests wrote taps.json under HOME"
    assert after == before, "wake tests changed the default tap state folder"
    assert result.returncode == 0, result.stdout + result.stderr


def test_taps_token_refuses_invalid_characters(tmp_path: Path) -> None:
    """Small correction 3: taps.sh token keeps the old file when the token is refused."""
    token_path = tmp_path / "telegram-bot-token"
    token_path.write_text("old-token-value", encoding="utf-8")
    token_path.chmod(0o600)
    env = os.environ.copy()
    env["TELEGRAM_BOT_TOKEN_FILE"] = str(token_path)
    env["HOME"] = str(tmp_path / "home")
    env["XDG_CONFIG_HOME"] = str(tmp_path / "xdg")
    result = subprocess.run(
        [
            "script",
            "-q",
            "-e",
            "-c",
            f"bash {WAKE_DIR / 'taps.sh'} token",
            "/dev/null",
        ],
        cwd=REPO_ROOT,
        env=env,
        input="bad token!\n",
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode != 0
    assert token_path.read_text(encoding="utf-8") == "old-token-value"
