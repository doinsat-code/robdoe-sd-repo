#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="${HOME}/robdoe-sd-repo"
AUTH_REPO="${REPO_ROOT}/robdoerootauthority"
BUNDLE_FILE="/sdcard/trinity-backups/trinity_20261130T223319Z.bundle"
LOG_FILE="${REPO_ROOT}/reinvest_markov_log.jsonl"
QI_LEVEL="${QI_LEVEL:-49}"

if [ ! -d "${AUTH_REPO}/.git" ]; then
  echo "Missing git repo at ${AUTH_REPO}" >&2
  exit 1
fi

echo "--- Git Status & HEAD ---"
git -C "${AUTH_REPO}" status -s
git -C "${AUTH_REPO}" rev-parse --short HEAD

if [ -f "${BUNDLE_FILE}" ]; then
  echo "--- Bundle Verify & SHA-256 ---"
  git -C "${AUTH_REPO}" bundle verify "${BUNDLE_FILE}"
  sha256sum "${BUNDLE_FILE}"
else
  echo "Bundle not found at ${BUNDLE_FILE}; skipping verify."
fi

QI_LEVEL="${QI_LEVEL}" LOG_FILE="${LOG_FILE}" python3 - << 'PYEOF'
import json, os
from datetime import datetime, timezone
from pathlib import Path

lvl = int(os.environ.get("QI_LEVEL", "49"))
if not (1 <= lvl <= 72):
    raise SystemExit("QI_LEVEL must be between 1 and 72")

band = (
    "1-24_integrity_and_bundles" if lvl <= 24
    else "25-48_markov_and_allocation_flow" if lvl <= 48
    else "49-72_nsw_cash_and_cgt_stewardship"
)

entry = {
    "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "qi_level": lvl,
    "qi_cycle_total": 72,
    "ritual_band": band,
    "firewall_enforced": True,
    "markov_state": 0,
    "state_label": "HOLD_ACCUMULATE",
    "actual_spendable_cash_aud": 20000.0,
    "active_spendable_bucket_aud": 7000.0,
    "cash_buffer_aud": 13000.0,
    "ato_cgt_retention_min_years": 5,
    "austrac_physical_cash_ttr_aud": 10000
}

log_path = Path(os.environ["LOG_FILE"])
with log_path.open("a", encoding="utf-8") as f:
    f.write(json.dumps(entry) + "\n")

print(json.dumps(entry, indent=2))
PYEOF
