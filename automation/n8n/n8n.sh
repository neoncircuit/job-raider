#!/usr/bin/env bash
# Start and stop the local n8n process for the morning digest.
# The script finds Node and the n8n binary when it runs. It does not store
# those paths in this file.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT_NAME="job-raider-n8n"

load_nvm() {
  local nvm_dir="${NVM_DIR:-${HOME}/.nvm}"
  if [[ -s "${nvm_dir}/nvm.sh" ]]; then
    # shellcheck disable=SC1091
    source "${nvm_dir}/nvm.sh"
  fi
}

require_node_24() {
  load_nvm
  if ! command -v node >/dev/null 2>&1; then
    echo "Node is not on PATH. Install Node 24 with nvm." >&2
    exit 1
  fi
  local major
  major="$(node -v | sed 's/^v//' | cut -d. -f1)"
  if [[ "${major}" -lt 24 ]]; then
    echo "Node 24 or later is required. This Node is $(node -v)." >&2
    exit 1
  fi
}

unit_file() {
  local config_home="${XDG_CONFIG_HOME:-${HOME}/.config}"
  printf '%s\n' "${config_home}/systemd/user/${UNIT_NAME}.service"
}

cmd_install() {
  require_node_24
  cd "${SCRIPT_DIR}"
  npm ci
}

cmd_up() {
  require_node_24
  local node_bin node_dir n8n_bin unit
  node_bin="$(command -v node)"
  node_dir="$(dirname "${node_bin}")"
  n8n_bin="${SCRIPT_DIR}/node_modules/.bin/n8n"
  if [[ ! -x "${n8n_bin}" ]]; then
    echo "n8n is not installed. Run make n8n-install." >&2
    exit 1
  fi
  unit="$(unit_file)"
  mkdir -p "$(dirname "${unit}")"
  cat >"${unit}" <<EOF
[Unit]
Description=Job Raider n8n morning digest
After=network.target

[Service]
Type=simple
WorkingDirectory=${SCRIPT_DIR}
Environment=PATH=${node_dir}:/usr/local/bin:/usr/bin:/bin
Environment=N8N_LISTEN_ADDRESS=127.0.0.1
Environment=N8N_PORT=5678
Environment=GENERIC_TIMEZONE=Asia/Singapore
Environment=TZ=Asia/Singapore
Environment=N8N_DIAGNOSTICS_ENABLED=false
Environment=N8N_VERSION_NOTIFICATIONS_ENABLED=false
Environment=N8N_TEMPLATES_ENABLED=false
ExecStart=${n8n_bin}
Restart=on-failure
EOF
  systemctl --user daemon-reload
  systemctl --user start "${UNIT_NAME}"
}

cmd_down() {
  systemctl --user stop "${UNIT_NAME}"
}

cmd_status() {
  systemctl --user status "${UNIT_NAME}" --no-pager
}

usage() {
  echo "Usage: n8n.sh install|up|down|status" >&2
  exit 1
}

main() {
  case "${1:-}" in
    install) cmd_install ;;
    up) cmd_up ;;
    down) cmd_down ;;
    status) cmd_status ;;
    *) usage ;;
  esac
}

main "$@"
