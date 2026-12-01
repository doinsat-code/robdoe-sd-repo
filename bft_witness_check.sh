#!/usr/bin/env bash
set -euo pipefail

AUTH_REPO="${HOME}/robdoe-sd-repo/robdoerootauthority"
BACKUP_DIR="/sdcard/trinity-backups"
PRIMARY_WITNESS="${BACKUP_DIR}/external_witness"
EXTRA_WITNESS="${EXTERNAL_WITNESS_DIR:-}"

LATEST_BUNDLE="$(ls -1t "${BACKUP_DIR}"/trinity_*.bundle 2>/dev/null | head -n 1 || true)"
LATEST_JSON="$(ls -1t "${PRIMARY_WITNESS}"/god_eye_witness_*.json 2>/dev/null | head -n 1 || true)"

if [ -z "${LATEST_BUNDLE}" ] || [ ! -f "${LATEST_BUNDLE}" ]; then
  echo "No bundle found in ${BACKUP_DIR}"
  exit 1
fi

if [ -d "${AUTH_REPO}/.git" ]; then
  git -C "${AUTH_REPO}" bundle verify "${LATEST_BUNDLE}"
fi

CANON_BUNDLE_SHA="$(sha256sum "${LATEST_BUNDLE}" | awk '{print $1}')"
echo "Canonical bundle: ${LATEST_BUNDLE}"
echo "Canonical SHA-256: ${CANON_BUNDLE_SHA}"

DIRS=("${PRIMARY_WITNESS}")
if [ -n "${EXTRA_WITNESS}" ]; then
  DIRS+=("${EXTRA_WITNESS}")
fi

B_NAME="$(basename "${LATEST_BUNDLE}")"
J_NAME="$(basename "${LATEST_JSON}")"

for d in "${DIRS[@]}"; do
  [ -n "${d}" ] || continue
  mkdir -p "${d}"
  if [ "${LATEST_BUNDLE}" != "${d}/${B_NAME}" ]; then
    cp -f "${LATEST_BUNDLE}" "${d}/${B_NAME}"
  fi
  if [ -n "${LATEST_JSON}" ] && [ -f "${LATEST_JSON}" ] && [ "${LATEST_JSON}" != "${d}/${J_NAME}" ]; then
    cp -f "${LATEST_JSON}" "${d}/${J_NAME}"
  fi
  ACTUAL_SHA="$(sha256sum "${d}/${B_NAME}" | awk '{print $1}')"
  if [ "${ACTUAL_SHA}" = "${CANON_BUNDLE_SHA}" ]; then
    echo "BFT OK [${d}/${B_NAME}]: ${ACTUAL_SHA}"
  else
    echo "BFT MISMATCH [${d}/${B_NAME}]: got ${ACTUAL_SHA}, expected ${CANON_BUNDLE_SHA}"
    exit 2
  fi
done
