#!/usr/bin/env bash
# Write Task Scheduler files for the wake and catch-up digest tasks.
# The script does not create the Windows tasks.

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

if [[ "$(bash "${SCRIPT_DIR}/device.sh")" == "desktop" ]]; then
  echo "This computer is set as the desktop, so it does not send the digest." >&2
  echo "To change that, run: make device DEVICE=laptop" >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"
WAKE_FILE="${OUT_DIR}/job-raider-digest.xml"
CATCH_UP_FILE="${OUT_DIR}/job-raider-digest-catch-up.xml"

DISTRO="${WSL_DISTRO_NAME:-}"
if [[ -z "${DISTRO}" ]]; then
  echo "WSL_DISTRO_NAME is not set." >&2
  exit 1
fi

if command -v whoami.exe >/dev/null 2>&1; then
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

write_task_file() {
  local path="$1"
  local description="$2"
  local triggers_xml="$3"
  local settings_xml="$4"
  python3 -c 'import sys; sys.stdout.buffer.write(sys.stdin.read().encode("utf-16"))' >"${path}" <<EOF
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>${description}</Description>
  </RegistrationInfo>
  <Triggers>
${triggers_xml}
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
${settings_xml}
    <AllowHardTerminate>true</AllowHardTerminate>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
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
}

WAKE_TRIGGERS="    <CalendarTrigger>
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
    </CalendarTrigger>"
WAKE_SETTINGS="    <DisallowStartIfOnBatteries>true</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>false</StartWhenAvailable>
    <WakeToRun>true</WakeToRun>"

CATCH_UP_TRIGGERS="    <CalendarTrigger>
      <StartBoundary>2026-01-01T10:00:00</StartBoundary>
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
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>${USER_XML}</UserId>
    </LogonTrigger>"
CATCH_UP_SETTINGS="    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <WakeToRun>false</WakeToRun>"

write_task_file \
  "${WAKE_FILE}" \
  "Wake the laptop and run the Job Raider morning digest." \
  "${WAKE_TRIGGERS}" \
  "${WAKE_SETTINGS}"

write_task_file \
  "${CATCH_UP_FILE}" \
  "Run the Job Raider morning digest when the laptop starts late on a working day." \
  "${CATCH_UP_TRIGGERS}" \
  "${CATCH_UP_SETTINGS}"

wslpath_w() {
  local path="$1"
  if command -v wslpath >/dev/null 2>&1; then
    wslpath -w "${path}"
  else
    printf '%s' "${path}"
  fi
}

WAKE_FILE_WINDOWS="$(wslpath_w "${WAKE_FILE}")"
CATCH_UP_FILE_WINDOWS="$(wslpath_w "${CATCH_UP_FILE}")"

echo "schtasks /Create /TN \"Job Raider morning digest\" /XML \"${WAKE_FILE_WINDOWS}\""
echo "schtasks /Delete /TN \"Job Raider morning digest\""
echo "schtasks /Create /TN \"Job Raider digest catch-up\" /XML \"${CATCH_UP_FILE_WINDOWS}\""
echo "schtasks /Delete /TN \"Job Raider digest catch-up\""