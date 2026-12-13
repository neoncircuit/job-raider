#!/usr/bin/env bash
# Start the backend and n8n for the morning digest, then wait.
# A failed step is logged. The script still exits 0.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
LOG_DIR="${SCRIPT_DIR}/logs"
mkdir -p "${LOG_DIR}"
LOG_FILE="${LOG_DIR}/morning-$(date +%Y-%m-%d).log"
BACKEND_DIR="${REPO_ROOT}/apps/backend-py"
API_UNIT="job-raider-api"
N8N_UNIT="job-raider-n8n"
STARTED_API=0

log_line() {
  printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*" >>"${LOG_FILE}"
}

prune_logs() {
  local files=()
  local file
  shopt -s nullglob
  for file in "${LOG_DIR}"/morning-*.log; do
    files+=("${file}")
  done
  shopt -u nullglob
  if (("${#files[@]}" <= 14)); then
    return 0
  fi
  mapfile -t files < <(printf '%s\n' "${files[@]}" | sort)
  local extra=$((${#files[@]} - 14))
  local index
  for ((index = 0; index < extra; index++)); do
    rm -f "${files[$index]}"
  done
}

health_code() {
  local url="$1"
  curl -s -o /dev/null -w '%{http_code}' --connect-timeout 2 --max-time 2 "${url}" || true
}

wait_for_health() {
  local url="$1"
  local seconds="$2"
  local label="$3"
  local deadline code
  deadline="$(($(date +%s) + seconds))"
  while (("$deadline" > "$(date +%s)")); do
    code="$(health_code "${url}")"
    if [[ "${code}" == "200" ]]; then
      log_line "${label} health 200"
      return 0
    fi
    sleep 1
  done
  log_line "${label} health did not reach 200"
  return 0
}

start_backend() {
  local python_bin="${BACKEND_DIR}/.venv/bin/python"
  systemctl --user reset-failed "${API_UNIT}" >/dev/null 2>&1 || true
  if systemd-run --user --unit="${API_UNIT}" --collect \
    -p WorkingDirectory="${BACKEND_DIR}" \
    -p Environment=PYTHONPATH=. \
    -- \
    "${python_bin}" -m uvicorn src.api.main:app \
    --host 127.0.0.1 --port 8000 \
    --env-file "${BACKEND_DIR}/.env"; then
    STARTED_API=1
    log_line "started ${API_UNIT} on port 8000"
  else
    log_line "failed to start ${API_UNIT}"
  fi
}

step_backend() {
  local code
  log_line "step 1: check backend"
  code="$(health_code "http://127.0.0.1:8000/api/health")"
  if [[ "${code}" == "200" ]]; then
    log_line "backend already running"
    return 0
  fi
  log_line "backend health ${code}"
  start_backend
  wait_for_health "http://127.0.0.1:8000/api/health" 90 "backend"
}

step_n8n() {
  local state
  log_line "step 2: check n8n"
  state="$(systemctl --user is-active "${N8N_UNIT}" || true)"
  if [[ "${state}" == "active" ]]; then
    log_line "n8n already active"
  else
    log_line "n8n is ${state}"
    if bash "${REPO_ROOT}/automation/n8n/n8n.sh" up; then
      log_line "n8n start requested"
    else
      log_line "n8n start failed"
    fi
  fi
  wait_for_health "http://127.0.0.1:5678/healthz" 60 "n8n"
}

step_wait() {
  local until_hm target now
  until_hm="${WAKE_UNTIL:-10:50}"
  log_line "step 3: wait until ${until_hm}"
  target="$(date -d "today ${until_hm}" +%s 2>/dev/null || true)"
  now="$(date +%s)"
  if [[ -z "${target}" ]]; then
    log_line "end time ${until_hm} is not a clock time; not waiting"
    return 0
  fi
  if (("${target}" <= "${now}")); then
    log_line "end time ${until_hm} has passed; not waiting"
    return 0
  fi
  log_line "waiting until ${until_hm}"
  sleep "$((target - now))"
  log_line "wait finished"
}

step_stop_backend() {
  log_line "step 4: stop backend if this script started it"
  if [[ "${STARTED_API}" -eq 1 ]]; then
    if systemctl --user stop "${API_UNIT}"; then
      log_line "stopped ${API_UNIT}"
    else
      log_line "failed to stop ${API_UNIT}"
    fi
  else
    log_line "this script did not start the backend; left it running"
  fi
}

main() {
  prune_logs
  log_line "wake script started"
  step_backend || log_line "step 1 error"
  step_n8n || log_line "step 2 error"
  step_wait || log_line "step 3 error"
  step_stop_backend || log_line "step 4 error"
  log_line "wake script finished"
}

main || log_line "wake script error"
exit 0
