#!/usr/bin/env bash
# Write a Task Scheduler file for the morning digest.
# The script does not create the Windows task.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
OUT_DIR="${WAKE_OUT_DIR:-${SCRIPT_DIR}/out}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --out)
      OUT_DIR="${2:?--out needs a folder}"
      shift 2
      ;;
    *)
      echo "Usage: make_task.sh [--out DIR]" >&2
      exit 1
      ;;
  esac
done

mkdir -p "${OUT_DIR}"
OUT_FILE="${OUT_DIR}/job-raider-digest.xml"

DISTRO="${WSL_DISTRO_NAME:-}"
if [[ -z "${DISTRO}" ]]; then
  echo "WSL_DISTRO_NAME is not set." >&2
  exit 1
fi

if command -v whoami.exe >/dev/null 2>&1; then
  # whoami.exe reads stdin; give it none so it cannot consume a caller's input.
  WINDOWS_USER="$(whoami.exe </dev/null | tr -d '\r')"
else
  WINDOWS_USER="placeholder"
fi

xml_escape() {
  local value="$1"
  value="${value//&/&amp;}"
  value="${value//</&lt;}"
  value="${value//>/&gt;}"
  printf '%s' "${value}"
}

REPO_XML="$(xml_escape "${REPO_ROOT}")"
DISTRO_XML="$(xml_escape "${DISTRO}")"
USER_XML="$(xml_escape "${WINDOWS_USER}")"
ARGUMENTS="-NoProfile -NonInteractive -WindowStyle Hidden -Command \"wsl.exe -d ${DISTRO_XML} -- bash -lc '${REPO_XML}/automation/wake/morning.sh'\""

python3 -c 'import sys; sys.stdout.buffer.write(sys.stdin.read().encode("utf-16"))' >"${OUT_FILE}" <<EOF
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Wake the laptop and start the Job Raider morning digest.</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>2026-01-01T09:50:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByWeek>
        <DaysOfWeek>
          <Monday />
          <Tuesday />
          <Wednesday />
          <Thursday />
          <Friday />
        </DaysOfWeek>
        <WeeksInterval>1</WeeksInterval>
      </ScheduleByWeek>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>${USER_XML}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>false</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <WakeToRun>true</WakeToRun>
    <Enabled>true</Enabled>
    <ExecutionTimeLimit>PT2H</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>powershell.exe</Command>
      <Arguments>${ARGUMENTS}</Arguments>
    </Exec>
  </Actions>
</Task>
EOF

# schtasks.exe is a Windows program and needs a Windows path to the file.
if command -v wslpath >/dev/null 2>&1; then
  OUT_FILE_WINDOWS="$(wslpath -w "${OUT_FILE}")"
else
  OUT_FILE_WINDOWS="${OUT_FILE}"
fi

echo "schtasks /Create /TN \"Job Raider morning digest\" /XML \"${OUT_FILE_WINDOWS}\""
echo "schtasks /Delete /TN \"Job Raider morning digest\""
