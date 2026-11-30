#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="${HOME}/robdoe-sd-repo"
AUTH_REPO="${REPO_ROOT}/robdoerootauthority"
BACKUP_DIR="/sdcard/trinity-backups"
WITNESS_DIR="${BACKUP_DIR}/witness"
PLAN_LOG="${REPO_ROOT}/kdp_aud_plan_log.jsonl"

mkdir -p "${BACKUP_DIR}" "${WITNESS_DIR}"

python3 - << 'PYEOF'
import json, math
from datetime import datetime, timezone
from pathlib import Path

books = [("flash", 8.50)] * 9 + [("sketch", 4.50)] * 5 + [("compendium", 6.20)] * 3
avg_royalty = round(sum(r for _, r in books) / len(books), 2)
cr = 0.025
cap = 500.0
reinvest_rate = 0.50

breakeven_units = math.ceil(cap / avg_royalty)
views_for_cap = math.ceil(breakeven_units / cr)

units_p1 = 2000
roy_p1 = round(units_p1 * avg_royalty, 2)
net_p1 = round(max(0.0, roy_p1 - cap), 2)
reinv_p1 = round(net_p1 * reinvest_rate, 2)

units_p2 = math.ceil(2000.0 / avg_royalty)
roy_p2 = round(units_p2 * avg_royalty, 2)
net_p2 = round(max(0.0, roy_p2 - cap), 2)
reinv_p2 = round(net_p2 * reinvest_rate, 2)

entry = {
    "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "run_status": "STARTED",
    "firewall_enforced": True,
    "real_cash_pool_aud": 20000.0,
    "active_spendable_bucket_aud": 7000.0,
    "cash_buffer_aud": 13000.0,
    "tattoo_catalog": {
        "total_books": 17,
        "groups": {"flash_9": 8.50, "sketch_5": 4.50, "compendium_3": 6.20},
        "avg_net_royalty_aud": avg_royalty,
        "monthly_kdp_cap_aud": cap,
        "target_conversion_rate": cr,
        "cap_breakeven_units": breakeven_units,
        "cap_views_needed": views_for_cap,
        "baseline_17u_per_month": {
            "units": 17,
            "est_net_royalty_aud": round(sum(r for _, r in books), 2),
            "est_views_needed": math.ceil(17 / cr)
        },
        "path_1_2000_units": {
            "units": units_p1,
            "est_net_royalty_aud": roy_p1,
            "est_views_needed": math.ceil(units_p1 / cr),
            "reinvest_50pct_above_cap_aud": reinv_p1,
            "retained_50pct_above_cap_aud": round(net_p1 - reinv_p1, 2)
        },
        "path_2_a2000_royalty": {
            "target_royalty_aud": 2000.0,
            "est_units_needed": units_p2,
            "est_net_royalty_aud": roy_p2,
            "est_views_needed": math.ceil(units_p2 / cr),
            "reinvest_50pct_above_cap_aud": reinv_p2,
            "retained_50pct_above_cap_aud": round(net_p2 - reinv_p2, 2)
        }
    },
    "markets": ["kdp_print_ebook", "digital_flash_packs", "sketch_lettering_channels"],
    "keccak_merkle_dag_btree_ref": {
        "merkle_dag_root": "eebd33602c1e9eb4e8c6c762088be353a9d285b6deea0a1fff8454459c686cc3",
        "btree_order": 4,
        "btree_root_hash": "860dd1fe7fc53e9db85d695ad6a9585f77d3c2dff50b4c17fbcd03bb048b415b"
    },
    "compliance": {
        "ato_retention_min_years": 5,
        "austrac_physical_cash_ttr_aud": 10000
    }
}

log_path = Path.home() / "robdoe-sd-repo" / "kdp_aud_plan_log.jsonl"
with log_path.open("a", encoding="utf-8") as f:
    f.write(json.dumps(entry) + "\n")

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
witness_file = Path("/sdcard/trinity-backups/witness") / f"start_run_{stamp}.json"
witness_file.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
print("Started & logged witness:", witness_file)
PYEOF

cd "${REPO_ROOT}"
git add start_tattoo_run.sh kdp_aud_plan_log.jsonl
git commit -m "Start 17-book tattoo catalog run with DAG/B-tree & witness log" || true

REMOTE_NAME="${GIT_REMOTE:-origin}"
BRANCH_NAME="${GIT_BRANCH:-$(git rev-parse --abbrev-ref HEAD)}"
if git remote get-url "${REMOTE_NAME}" >/dev/null 2>&1; then
  git push "${REMOTE_NAME}" "${BRANCH_NAME}"
fi

TS_NOW="$(date -u +%Y%m%dT%H%M%SZ)"
BUNDLE_OUT="${BACKUP_DIR}/trinity_${TS_NOW}.bundle"
if [ -d "${AUTH_REPO}/.git" ]; then
  git -C "${AUTH_REPO}" bundle create "${BUNDLE_OUT}" --all
  git -C "${AUTH_REPO}" bundle verify "${BUNDLE_OUT}"
  sha256sum "${BUNDLE_OUT}" | tee "${WITNESS_DIR}/trinity_${TS_NOW}.bundle.sha256"
fi

if [ -n "${EXTERNAL_WITNESS_DIR:-}" ]; then
  mkdir -p "${EXTERNAL_WITNESS_DIR}"
  cp -f "${BUNDLE_OUT}" "${WITNESS_DIR}/trinity_${TS_NOW}.bundle.sha256" "${EXTERNAL_WITNESS_DIR}/"
fi
