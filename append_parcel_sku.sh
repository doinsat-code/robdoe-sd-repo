#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 ID:KIND:TARGET:STATUS [ID:KIND:TARGET:STATUS ...]"
  echo "Example: $0 SKU-FLASH-01:digital_sku:9_flash_pack_aud8.50:active_wushu PARCEL-07:print_batch:lettering_compendium_01:tracked_wushu"
  exit 1
fi

REPO_ROOT="${HOME}/robdoe-sd-repo"
PARCEL_LOG="${REPO_ROOT}/parcels_ledger.jsonl"
PLAN_LOG="${REPO_ROOT}/kdp_aud_plan_log.jsonl"
WITNESS_DIR="/sdcard/trinity-backups/external_witness"
mkdir -p "${WITNESS_DIR}"

python3 - "$@" << 'PYEOF'
import hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path

ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
repo_root = Path(os.environ["HOME"]) / "robdoe-sd-repo"
parcel_log = repo_root / "parcels_ledger.jsonl"
plan_log = repo_root / "kdp_aud_plan_log.jsonl"
witness_dir = Path("/sdcard/trinity-backups/external_witness")

existing_parcels = []
base_record = None
if parcel_log.exists():
    lines = [ln.strip() for ln in parcel_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if lines:
        base_record = json.loads(lines[-1])
        existing_parcels = list(base_record.get("god_eye_parcel_view", {}).get("parcels", []))

for spec in sys.argv[1:]:
    parts = spec.split(":", 3)
    if len(parts) != 4:
        raise ValueError(f"Invalid spec '{spec}'. Expected ID:KIND:TARGET:STATUS")
    pid, kind, target, status = [p.strip() for p in parts]
    p = Path(target)
    if p.exists() and p.is_file():
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        size_bytes = p.stat().st_size
    else:
        digest = hashlib.sha256(f"{pid}:{kind}:{target}:{status}".encode("utf-8")).hexdigest()
        size_bytes = 0
    existing_parcels.append({
        "parcel_id": pid,
        "kind": kind,
        "target": target,
        "status": status,
        "size_bytes": size_bytes,
        "sha256": digest,
        "observed_utc": ts_utc
    })

new_root = hashlib.sha256(
    ("|".join(f"{x['parcel_id']}:{x['sha256']}:{x['status']}" for x in existing_parcels)).encode("utf-8")
).hexdigest()

updated_record = {
    "ts_utc": ts_utc,
    "firewall_enforced": True,
    "operating_rhythm": "steady_flow_wushu_default_gated_pump",
    "real_cash_pool_aud": 20000.0,
    "active_spendable_bucket_aud": 7000.0,
    "monthly_surplus_aud": 200.0,
    "cash_buffer_aud": 13000.0,
    "tattoo_catalog": {
        "total_books": 17,
        "groups": {"flash_9": 8.50, "sketch_5": 4.50, "compendium_3": 6.20},
        "avg_net_royalty_aud": 6.92,
        "monthly_kdp_cap_aud": 500.0,
        "target_conversion_rate": 0.025,
        "baseline_units_per_month": 17,
        "cap_breakeven_units": 73,
        "milestone_290_units_est_royalty_aud": 2006.80,
        "milestone_2000_units_est_royalty_aud": 13840.00,
        "reinvest_share_above_cap": 0.50
    },
    "keccak_merkle_dag_btree_ref": {
        "merkle_dag_root": "eebd33602c1e9eb4e8c6c762088be353a9d285b6deea0a1fff8454459c686cc3",
        "btree_order": 4,
        "btree_root_hash": "860dd1fe7fc53e9db85d695ad6a9585f77d3c2dff50b4c17fbcd03bb048b415b"
    },
    "god_eye_parcel_view": {
        "god_eye_root_sha256": new_root,
        "parcel_count": len(existing_parcels),
        "parcels": existing_parcels
    },
    "compliance": {
        "ato_retention_min_years": 5,
        "austrac_physical_cash_ttr_aud": 10000
    }
}

with parcel_log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(updated_record) + "\n")

with plan_log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(updated_record) + "\n")

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out_json = witness_dir / f"parcel_sku_witness_{stamp}.json"
out_json.write_text(json.dumps(updated_record, indent=2) + "\n", encoding="utf-8")
print("Appended count:", len(existing_parcels))
print("New God's-eye parcel root SHA-256:", new_root)
print("Witness JSON:", out_json)
PYEOF

git add append_parcel_sku.sh parcels_ledger.jsonl kdp_aud_plan_log.jsonl
git commit -m "Append custom SKU/parcel entries and recompute parcel root SHA-256" || true
