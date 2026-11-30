#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="${HOME}/robdoe-sd-repo"
AUTH_REPO="${REPO_ROOT}/robdoerootauthority"
BACKUP_DIR="/sdcard/trinity-backups"
PLAN_LOG="${REPO_ROOT}/kdp_aud_plan_log.jsonl"

mkdir -p "${BACKUP_DIR}"

python3 - << 'PYEOF'
import json, math
from datetime import datetime, timezone
from pathlib import Path

plan_log = Path.home() / "robdoe-sd-repo" / "kdp_aud_plan_log.jsonl"

launch_budget_aud = 500.0
blended_net_royalty_aud = 6.50
target_cr = 0.025

breakeven_units = math.ceil(launch_budget_aud / blended_net_royalty_aud)
views_needed_at_target_cr = math.ceil(breakeven_units / target_cr)

record = {
    "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "firewall_enforced": True,
    "real_cash_pool_aud": 20000.0,
    "active_spendable_bucket_aud": 7000.0,
    "cash_buffer_aud": 13000.0,
    "monthly_living_bills_discretionary_aud": {
        "living_aud": 2400.0,
        "bills_aud": 2650.0,
        "kdp_pack_launch_aud": launch_budget_aud,
        "dining_and_leisure_aud": 1250.0,
        "unspent_surplus_aud": 200.0
    },
    "kdp_model": {
        "blended_net_royalty_aud": blended_net_royalty_aud,
        "target_conversion_rate": target_cr,
        "breakeven_units": breakeven_units,
        "views_needed_at_target_cr": views_needed_at_target_cr
    },
    "fx_and_page_rules": {
        "fx_check": "track_mid_market_spread_and_fees_per_usd_to_aud_payout",
        "page_check": "clear_bundle_promise_scannable_bullets_sample_preview_mobile_cover",
        "ato_retention_min_years": 5,
        "austrac_physical_cash_ttr_aud": 10000
    }
}

with plan_log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(record) + "\n")

print(json.dumps(record, indent=2))
PYEOF

if [ -d "${AUTH_REPO}/.git" ]; then
  BUNDLE_OUT="${BACKUP_DIR}/trinity_$(date -u +%Y%m%dT%H%M%SZ).bundle"
  git -C "${AUTH_REPO}" bundle create "${BUNDLE_OUT}" --all
  git -C "${AUTH_REPO}" bundle verify "${BUNDLE_OUT}"
  sha256sum "${BUNDLE_OUT}"
else
  echo "Auth repo not found at ${AUTH_REPO}; skipped bundle export."
fi
