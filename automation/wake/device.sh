#!/usr/bin/env bash
# Show or save which computer this is: "laptop" or "desktop".
# Only the laptop sends the morning digest, so two computers do not send two.
# With no saved choice, the digest works as on the laptop.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEVICE_FILE="${DIGEST_STATE_DIR:-${SCRIPT_DIR}/state}/device"

case "${1:-}" in
  "")
    if [[ -f "${DEVICE_FILE}" ]]; then
      tr -d '[:space:]' <"${DEVICE_FILE}"
      echo
    fi
    ;;
  laptop | desktop)
    mkdir -p "$(dirname "${DEVICE_FILE}")"
    printf '%s\n' "$1" >"${DEVICE_FILE}"
    if [[ "$1" == "laptop" ]]; then
      echo "This computer is the laptop. It can send the morning digest."
    else
      echo "This computer is the desktop. It does not send the morning digest."
    fi
    ;;
  *)
    echo "Usage: device.sh [laptop|desktop]" >&2
    exit 2
    ;;
esac
