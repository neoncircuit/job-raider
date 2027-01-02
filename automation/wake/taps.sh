#!/usr/bin/env bash
# Control the Telegram digest tap listener and store the bot token.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
BACKEND_DIR="${REPO_ROOT}/apps/backend-py"
UNIT_NAME="job-raider-taps"
STATE_DIR="${DIGEST_STATE_DIR:-${SCRIPT_DIR}/state}"

token_file() {
  printf '%s\n' "${TELEGRAM_BOT_TOKEN_FILE:-${XDG_CONFIG_HOME:-${HOME}/.config}/job-raider/telegram-bot-token}"
}

unit_file() {
  local config_home="${XDG_CONFIG_HOME:-${HOME}/.config}"
  printf '%s\n' "${config_home}/systemd/user/${UNIT_NAME}.service"
}

taps_python() {
  printf '%s\n' "${JOB_RAIDER_TAPS_RUNNER:-${BACKEND_DIR}/.venv/bin/python}"
}

is_desktop() {
  [[ "$(DIGEST_STATE_DIR="${STATE_DIR}" bash "${SCRIPT_DIR}/device.sh")" == "desktop" ]]
}

cmd_token() {
  local path target
  path="$(token_file)"
  target="$(dirname "${path}")"
  mkdir -p "${target}"
  chmod 700 "${target}"
  read -r -s -p "Paste the Telegram bot token: " token </dev/tty
  echo
  token="$(printf '%s' "${token}" | tr -d '\n\r')"
  if [[ -z "${token}" ]]; then
    echo "The token is empty. The old file is unchanged." >&2
    exit 1
  fi
  if [[ ! "${token}" =~ ^[A-Za-z0-9:_-]+$ ]]; then
    echo "The token has a character that is not allowed. The old file is unchanged." >&2
    exit 1
  fi
  printf '%s' "${token}" >"${path}"
  chmod 600 "${path}"
  echo "Token saved."
}

cmd_up() {
  if is_desktop; then
    echo "This computer is the desktop; the laptop runs the tap listener."
    exit 0
  fi
  local py unit
  py="$(taps_python)"
  if [[ ! -x "${py}" ]]; then
    echo "Backend Python is missing. Run make dev-deps." >&2
    exit 1
  fi
  if [[ ! -f "$(token_file)" ]]; then
    echo "Bot token file is missing. Run make taps-token." >&2
    exit 1
  fi
  unit="$(unit_file)"
  mkdir -p "$(dirname "${unit}")" "${STATE_DIR}"
  cat >"${unit}" <<EOF
[Unit]
Description=Job Raider Telegram digest tap listener
After=network.target

[Service]
Type=simple
WorkingDirectory=${SCRIPT_DIR}
Environment=TELEGRAM_TAPS_STATE_DIR=${STATE_DIR}
ExecStart=${py} ${SCRIPT_DIR}/telegram_taps.py listen
Restart=on-failure

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable "${UNIT_NAME}" >/dev/null 2>&1 || true
  systemctl --user restart "${UNIT_NAME}"
}

cmd_down() {
  systemctl --user stop "${UNIT_NAME}" 2>/dev/null || true
}

cmd_status() {
  systemctl --user status "${UNIT_NAME}" --no-pager || true
}

usage() {
  echo "Usage: taps.sh token|up|down|status" >&2
  exit 1
}

main() {
  case "${1:-}" in
    token) cmd_token ;;
    up) cmd_up ;;
    down) cmd_down ;;
    status) cmd_status ;;
    *) usage ;;
  esac
}

main "$@"