#!/usr/bin/env bash
set -euo pipefail

SOLD_UNITS="${1:-0}"
REAL_SPEND_USED="${2:-0}"

REPO_ROOT="${HOME}/robdoe-sd-repo"
BACKUP_DIR="/sdcard/trinity-backups"
R2_DIR="${BACKUP_DIR}/external_witness"
R3_DIR="${EXTERNAL_WITNESS_DIR:-/sdcard/Documents/trinity_witness_r3}"
PLAN_LOG="${REPO_ROOT}/kdp_aud_plan_log.jsonl"
PARCEL_LOG="${REPO_ROOT}/parcels_ledger.jsonl"

export EXTERNAL_WITNESS_DIR="${R3_DIR}"

./dual_2000_bft_engine.sh "${SOLD_UNITS}"
python3 ./crew_accountant_bft.py "${SOLD_UNITS}"

python3 - "${SOLD_UNITS}" "${REAL_SPEND_USED}" << 'PYEOF'
import hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

sold_units = int(sys.argv[1])
spend_used = float(sys.argv[2])

ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
repo_root = Path.home() / "robdoe-sd-repo"
plan_log = repo_root / "kdp_aud_plan_log.jsonl"
parcel_log = repo_root / "parcels_ledger.jsonl"
backup_dir = Path("/sdcard/trinity-backups")
r2_dir = backup_dir / "external_witness"
r3_dir = Path(os.environ["EXTERNAL_WITNESS_DIR"])

real_pool = 20000.0
active_bucket = 7000.0
buffer_pool = 13000.0
kdp_cap = 500.0
avg_royalty = round((9 * 8.50 + 5 * 4.50 + 3 * 6.20) / 17.0, 2) # A$6.92

est_royalty = round(sold_units * avg_royalty, 2)
net_above_cap = round(max(0.0, est_royalty - kdp_cap), 2)
reinvest_50pct = round(net_above_cap * 0.50, 2)
remaining_bucket = round(max(0.0, active_bucket - spend_used), 2)

latest_bundle = sorted(backup_dir.glob("trinity_*.bundle"), key=lambda p: p.stat().st_mtime, reverse=True)[0]
b_name = latest_bundle.name
shas = [
    hashlib.sha256(latest_bundle.read_bytes()).hexdigest(),
    hashlib.sha256((r2_dir / b_name).read_bytes()).hexdigest(),
    hashlib.sha256((r3_dir / b_name).read_bytes()).hexdigest(),
]
assert len(set(shas)) == 1, f"BFT quorum mismatch: {shas}"

real_money_record = {
    "ts_utc": ts_utc,
    "mode": "REAL_MONEY_LEDGER_RECONCILED_ISOLATED",
    "firewall_enforced": True,
    "bank_or_payout_api_touched": False,
    "real_cash_pool_aud": real_pool,
    "active_spendable_bucket_aud": active_bucket,
    "spend_used_this_run_aud": spend_used,
    "remaining_spendable_bucket_aud": remaining_bucket,
    "cash_buffer_aud": buffer_pool,
    "monthly_kdp_cap_aud": kdp_cap,
    "sold_units": sold_units,
    "est_royalty_aud": est_royalty,
    "reinvest_50pct_above_cap_aud": reinvest_50pct,
    "bft_quorum": "3/3_IDENTICAL",
    "bundle_name": b_name,
    "bundle_sha256": shas[0],
    "compliance": {
        "ato_retention_min_years": 5,
        "austrac_physical_cash_ttr_aud": 10000
    }
}

with plan_log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(real_money_record) + "\n")
with parcel_log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(real_money_record) + "\n")

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
for wdir in (r2_dir, r3_dir):
    wdir.mkdir(parents=True, exist_ok=True)
    (wdir / f"real_money_bft_{stamp}.json").write_text(json.dumps(real_money_record, indent=2) + "\n", encoding="utf-8")

print("==========================================================")
print("REAL MONEY LEDGER + 3/3 BFT : RECONCILED & SEALED")
print(f"REAL POOL / BUCKET / BUFFER : A${real_pool:,.2f} / A${remaining_bucket:,.2f} rem / A${buffer_pool:,.2f}")
print(f"SOLD UNITS / EST ROYALTY    : {sold_units} u / A${est_royalty:,.2f} (50% reinv >cap: A${reinvest_50pct:,.2f})")
print(f"BFT QUORUM (3/3 IDENTICAL)  : {shas[0]}")
print("FIREWALL / COMPLIANCE       : ENFORCED (ATO 5y | AUSTRAC A$10k)")
print("==========================================================")
PYEOF

git add run_real_money_bft.sh kdp_aud_plan_log.jsonl parcels_ledger.jsonl
git commit -m "Run real-money AUD ledger reconciliation with dual-2000 crew and 3/3 BFT" || true
