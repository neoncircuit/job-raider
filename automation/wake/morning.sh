#!/usr/bin/env bash
# Run the morning digest once per weekday through the n8n webhook.
# A failed step is logged. The script still exits 0.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
STATE_DIR="${DIGEST_STATE_DIR:-${SCRIPT_DIR}/state}"
LOG_DIR="${DIGEST_LOG_DIR:-${SCRIPT_DIR}/logs}"
LOCK_FILE="${STATE_DIR}/morning.lock"
BACKEND_DIR="${REPO_ROOT}/apps/backend-py"
API_UNIT="job-raider-api"
N8N_UNIT="job-raider-n8n"
DIGEST_AT="${DIGEST_AT:-10:00}"
DIGEST_CUTOFF="${DIGEST_CUTOFF:-18:00}"
DIGEST_KEY_HEADER="${DIGEST_KEY_HEADER:-X-Digest-Key}"
KEY_FILE="${DIGEST_KEY_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/job-raider/digest-webhook-key}"
WEBHOOK_URL="${DIGEST_WEBHOOK_URL:-http://127.0.0.1:5678/webhook/job-raider-digest}"
WEBHOOK_TIMEOUT_SEC="${DIGEST_WEBHOOK_TIMEOUT_SEC:-900}"
TAPS_TIMEOUT_SEC="${DIGEST_TAPS_TIMEOUT_SEC:-60}"
TAPS_UNIT="job-raider-taps"
TOKEN_FILE="${TELEGRAM_BOT_TOKEN_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/job-raider/telegram-bot-token}"
# n8n answers its health check a few seconds before it registers the
# webhook, so a 404 just after a start is tried again: 36 x 5 s = 3 min.
WEBHOOK_404_TRIES="${DIGEST_WEBHOOK_404_TRIES:-36}"
WEBHOOK_RETRY_SEC="${DIGEST_WEBHOOK_RETRY_SEC:-5}"
# A busy laptop can take minutes to start the backend: 9 x 300 s = 45 min.
# The Windows task stops the script after 2 hours.
BACKEND_WAIT_SEC="${DIGEST_BACKEND_WAIT_SEC:-300}"
BACKEND_TRIES="${DIGEST_BACKEND_TRIES:-9}"
STARTED_API=0
BACKEND_READY=0

mkdir -p "${STATE_DIR}" "${LOG_DIR}"
LOG_FILE=""

log_file() {
  if [[ -z "${LOG_FILE}" ]]; then
    LOG_FILE="${LOG_DIR}/morning-$(today_id).log"
  fi
  printf '%s' "${LOG_FILE}"
}

log_line() {
  printf '%s %s\n' "$(now_stamp)" "$*" >>"$(log_file)"
}

now_epoch() {
  if [[ -n "${DIGEST_NOW_EPOCH_FILE:-}" && -f "${DIGEST_NOW_EPOCH_FILE}" ]]; then
    tr -d '\n\r' <"${DIGEST_NOW_EPOCH_FILE}"
    return 0
  fi
  if [[ -n "${DIGEST_NOW_EPOCH:-}" ]]; then
    printf '%s' "${DIGEST_NOW_EPOCH}"
    return 0
  fi
  date +%s
}

now_stamp() {
  date -d "@$(now_epoch)" '+%Y-%m-%d %H:%M:%S'
}

today_id() {
  if [[ -n "${DIGEST_NOW_EPOCH:-}" ]]; then
    date -d "@${DIGEST_NOW_EPOCH}" '+%Y-%m-%d'
    return 0
  fi
  date '+%Y-%m-%d'
}

weekday_num() {
  date -d "@$(now_epoch)" '+%u'
}

marker_path() {
  printf '%s/sent-%s' "${STATE_DIR}" "$(today_id)"
}

time_today_epoch() {
  local hm="$1"
  local day
  day="$(date -d "@$(now_epoch)" '+%Y-%m-%d' 2>/dev/null || true)"
  if [[ -z "${day}" ]]; then
    return 0
  fi
  date -d "${day} ${hm}" +%s 2>/dev/null || true
}

prune_old_files() {
  local pattern="$1"
  local files=()
  local file
  shopt -s nullglob
  for file in ${pattern}; do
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
  deadline="$(($(now_epoch) + seconds))"
  while (("$deadline" > "$(now_epoch)")); do
    code="$(health_code "${url}")"
    if [[ "${code}" == "200" ]]; then
      log_line "${label} health 200"
      return 0
    fi
    sleep 1
  done
  log_line "${label} health did not reach 200"
  return 1
}

start_backend() {
  local python_bin="${BACKEND_DIR}/.venv/bin/python"
  local state
  state="$(systemctl --user is-active "${API_UNIT}" || true)"
  if [[ "${state}" == "active" || "${state}" == "activating" ]]; then
    log_line "${API_UNIT} is still starting"
    return 0
  fi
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
  local url="http://127.0.0.1:8000/api/health"
  local code try
  log_line "step: check backend"
  for ((try = 1; try <= BACKEND_TRIES; try++)); do
    code="$(health_code "${url}")"
    if [[ "${code}" == "200" ]]; then
      log_line "backend is running"
      BACKEND_READY=1
      return 0
    fi
    log_line "backend health ${code} (try ${try} of ${BACKEND_TRIES})"
    start_backend
    if wait_for_health "${url}" "${BACKEND_WAIT_SEC}" "backend"; then
      BACKEND_READY=1
      return 0
    fi
  done
  return 1
}

step_n8n() {
  local state
  log_line "step: check n8n"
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

wait_until_digest_time() {
  local target now
  target="$(time_today_epoch "${DIGEST_AT}")"
  now="$(now_epoch)"
  if [[ -z "${target}" ]]; then
    log_line "digest time ${DIGEST_AT} is invalid"
    return 0
  fi
  if (("$now" >= "$target")); then
    return 0
  fi
  log_line "waiting until ${DIGEST_AT}"
  sleep "$((target - now))"
  log_line "wait finished at ${DIGEST_AT}"
}

taps_runner() {
  printf '%s' "${JOB_RAIDER_TAPS_RUNNER:-${BACKEND_DIR}/.venv/bin/python}"
}

run_taps_sync() {
  local runner
  runner="$(taps_runner)"
  if [[ ! -x "${runner}" ]]; then
    return 0
  fi
  log_line "step: telegram taps sync"
  timeout "${TAPS_TIMEOUT_SEC}" "${runner}" "${SCRIPT_DIR}/telegram_taps.py" sync \
    >>"$(log_file)" 2>&1 || log_line "telegram taps sync error"
}

start_taps_listener() {
  if [[ "$(DIGEST_STATE_DIR="${STATE_DIR}" bash "${SCRIPT_DIR}/device.sh")" == "desktop" ]]; then
    return 0
  fi
  if [[ ! -f "${TOKEN_FILE}" ]]; then
    return 0
  fi
  if systemctl --user is-active --quiet "${TAPS_UNIT}"; then
    return 0
  fi
  log_line "step: start telegram tap listener"
  if bash "${SCRIPT_DIR}/taps.sh" up >>"$(log_file)" 2>&1; then
    log_line "tap listener started"
  else
    log_line "tap listener start error"
  fi
}

run_taps_attach() {
  local reply_file="$1"
  local runner
  runner="$(taps_runner)"
  if [[ ! -x "${runner}" || ! -f "${reply_file}" ]]; then
    return 0
  fi
  log_line "step: telegram taps attach"
  timeout "${TAPS_TIMEOUT_SEC}" "${runner}" "${SCRIPT_DIR}/telegram_taps.py" attach "${reply_file}" \
    >>"$(log_file)" 2>&1 || log_line "telegram taps attach error"
}

call_digest_webhook() {
  local header_file code response_file
  if [[ ! -f "${KEY_FILE}" ]]; then
    log_line "digest key file is missing"
    return 0
  fi
  header_file="$(mktemp)"
  response_file="$(mktemp)"
  chmod 600 "${header_file}" "${response_file}"
  printf 'header = "%s: %s"\n' "${DIGEST_KEY_HEADER}" "$(tr -d '\n\r' <"${KEY_FILE}")" >"${header_file}"
  log_line "step: call digest webhook"
  local try=1
  while true; do
    code="$(
      curl -sS -o "${response_file}" -w '%{http_code}' \
        --config "${header_file}" \
        --max-time "${WEBHOOK_TIMEOUT_SEC}" \
        -X POST "${WEBHOOK_URL}" || echo "000"
    )"
    if [[ "${code}" != "404" || "${try}" -ge "${WEBHOOK_404_TRIES}" ]]; then
      break
    fi
    log_line "webhook answered 404; try again (${try} of ${WEBHOOK_404_TRIES})"
    try=$((try + 1))
    if [[ "${WEBHOOK_RETRY_SEC}" -gt 0 ]]; then
      sleep "${WEBHOOK_RETRY_SEC}"
    fi
  done
  rm -f "${header_file}"
  if [[ ! "${code}" =~ ^2[0-9][0-9]$ ]]; then
    log_line "webhook answered ${code}"
    rm -f "${response_file}"
  elif [[ "${BACKEND_READY}" -eq 1 ]]; then
    touch "$(marker_path)"
    log_line "webhook answered ${code}; marker written"
    run_taps_attach "${response_file}" || log_line "telegram taps attach error"
    rm -f "${response_file}"
  else
    # n8n answers 200 also when it only sends the "not running" message.
    rm -f "${response_file}"
    log_line "webhook answered ${code}, but the backend was not running; no marker"
  fi
}

step_stop_backend() {
  log_line "step: stop backend if this script started it"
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

should_skip_today() {
  local weekday now cutoff_at
  if [[ "$(DIGEST_STATE_DIR="${STATE_DIR}" bash "${SCRIPT_DIR}/device.sh")" == "desktop" ]]; then
    log_line "this computer is set as the desktop; the laptop sends the digest"
    return 0
  fi
  weekday="$(weekday_num)"
  if [[ "${weekday}" == "6" || "${weekday}" == "7" ]]; then
    log_line "weekend; no digest"
    return 0
  fi
  if [[ -f "$(marker_path)" ]]; then
    log_line "digest marker exists for today"
    return 0
  fi
  now="$(now_epoch)"
  cutoff_at="$(time_today_epoch "${DIGEST_CUTOFF}")"
  if [[ -n "${cutoff_at}" && "$now" -ge "$cutoff_at" ]]; then
    log_line "after cut-off ${DIGEST_CUTOFF}"
    return 0
  fi
  return 1
}

main() {
  prune_old_files "${LOG_DIR}/morning-*.log"
  prune_old_files "${STATE_DIR}/sent-*"

  exec 9>"${LOCK_FILE}"
  if ! flock -n 9; then
    log_line "another copy is running; exit"
    exit 0
  fi

  log_line "digest script started"
  if should_skip_today; then
    log_line "digest script finished"
    exit 0
  fi

  wait_until_digest_time
  if should_skip_today; then
    log_line "digest script finished"
    exit 0
  fi

  step_backend || log_line "backend step error"
  step_n8n || log_line "n8n step error"
  start_taps_listener || log_line "tap listener start error"
  if [[ "${BACKEND_READY}" -eq 1 ]]; then
    run_taps_sync || log_line "telegram taps sync step error"
  fi
  call_digest_webhook || log_line "webhook step error"
  step_stop_backend || log_line "stop backend step error"
  log_line "digest script finished"
}

main || log_line "digest script error"
exit 0