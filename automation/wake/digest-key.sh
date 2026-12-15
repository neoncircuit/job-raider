#!/usr/bin/env bash
# Create the digest webhook key file when it does not exist yet.

set -euo pipefail

DIGEST_KEY_HEADER="${DIGEST_KEY_HEADER:-X-Digest-Key}"
CONFIG_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/job-raider"
KEY_FILE="${CONFIG_DIR}/digest-webhook-key"

mkdir -p "${CONFIG_DIR}"
chmod 700 "${CONFIG_DIR}"

if [[ -f "${KEY_FILE}" ]]; then
  exit 0
fi

key="$(openssl rand -hex 32)"
umask 077
printf '%s\n' "${key}" >"${KEY_FILE}"
chmod 600 "${KEY_FILE}"
printf '%s: %s\n' "${DIGEST_KEY_HEADER}" "${key}"