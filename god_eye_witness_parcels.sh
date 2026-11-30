#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="${HOME}/robdoe-sd-repo"
AUTH_REPO="${REPO_ROOT}/robdoerootauthority"
BACKUP_DIR="/sdcard/trinity-backups"
WITNESS_DIR="${BACKUP_DIR}/external_witness"
PARCEL_LOG="${REPO_ROOT}/parcels_ledger.jsonl"
PLAN_LOG="${REPO_ROOT}/kdp_aud_plan_log.jsonl"

mkdir -p "${BACKUP_DIR}" "${WITNESS_DIR}"

TS_NOW="$(date -u +%Y%m%dT%H%M%SZ)"
BUNDLE_OUT="${BACKUP_DIR}/trinity_${TS_NOW}.bundle"

if [ -d "${AUTH_REPO}/.git" ]; then
  git -C "${AUTH_REPO}" bundle create "${BUNDLE_OUT}" --all
  git -C "${AUTH_REPO}" bundle verify "${BUNDLE_OUT}"
fi

BUNDLE_SHA256=""
if [ -f "${BUNDLE_OUT}" ]; then
  BUNDLE_SHA256="$(sha256sum "${BUNDLE_OUT}" | awk '{print $1}')"
fi

python3 - << PYEOF
import hashlib, json, os
from datetime import datetime, timezone
from pathlib import Path

ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
repo_root = Path(os.environ["HOME"]) / "robdoe-sd-repo"
witness_dir = Path("/sdcard/trinity-backups/external_witness")
parcel_log = repo_root / "parcels_ledger.jsonl"
plan_log = repo_root / "kdp_aud_plan_log.jsonl"
bundle_path = Path("${BUNDLE_OUT}")
bundle_sha = "${BUNDLE_SHA256}"

# Top-down ("God's-eye") parcel & artifact inventory across local repo, backups, and 17-book catalog lanes
tracked_items = [
    ("PARCEL-01", "git_bundle", str(bundle_path), "sealed_and_verified"),
    ("PARCEL-02", "plan_log", str(plan_log), "active_append_only"),
    ("PARCEL-03", "parcel_ledger", str(parcel_log), "active_append_only"),
    ("PARCEL-04", "catalog_lane_flash", "9_books_at_8.50_aud_net", "tracked_wushu_pump"),
    ("PARCEL-05", "catalog_lane_sketch", "5_books_at_4.50_aud_net", "tracked_wushu_pump"),
    ("PARCEL-06", "catalog_lane_compendium", "3_books_at_6.20_aud_net", "tracked_wushu_pump"),
]

parcels = []
for pid, kind, target, status in tracked_items:
    p = Path(target)
    if p.exists() and p.is_file():
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        size_bytes = p.stat().st_size
    else:
        digest = hashlib.sha256(f"{pid}:{kind}:{target}:{status}".encode("utf-8")).hexdigest()
        size_bytes = 0
    parcels.append({
        "parcel_id": pid,
        "kind": kind,
        "target": target,
        "status": status,
        "size_bytes": size_bytes,
        "sha256": digest,
        "observed_utc": ts_utc
    })

god_eye_root = hashlib.sha256(
    ("|".join(f"{x['parcel_id']}:{x['sha256']}:{x['status']}" for x in parcels)).encode("utf-8")
).hexdigest()

witness_record = {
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
    "bundle_ref": {
        "bundle_path": str(bundle_path),
        "bundle_sha256": bundle_sha
    },
    "god_eye_parcel_view": {
        "god_eye_root_sha256": god_eye_root,
        "parcel_count": len(parcels),
        "parcels": parcels
    },
    "compliance": {
        "ato_retention_min_years": 5,
        "austrac_physical_cash_ttr_aud": 10000
    }
}

with parcel_log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(witness_record) + "\n")

with plan_log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(witness_record) + "\n")

out_json = witness_dir / f"god_eye_witness_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
out_json.write_text(json.dumps(witness_record, indent=2) + "\n", encoding="utf-8")
print("External witness JSON:", out_json)
print("God's-eye parcel root SHA-256:", god_eye_root)
PYEOF

cd "${REPO_ROOT}"
git add god_eye_witness_parcels.sh parcels_ledger.jsonl kdp_aud_plan_log.jsonl
git commit -m "Add external witness and top-down parcel tracker" || true

if [ -n "${EXTERNAL_WITNESS_DIR:-}" ]; then
  mkdir -p "${EXTERNAL_WITNESS_DIR}"
  cp -f "${BUNDLE_OUT}" "${WITNESS_DIR}"/god_eye_witness_*.json "${PARCEL_LOG}" "${EXTERNAL_WITNESS_DIR}/"
  sha256sum "${EXTERNAL_WITNESS_DIR}"/* > "${EXTERNAL_WITNESS_DIR}/SHA256SUMS.txt"
  echo "Mirrored external witness parcels to: ${EXTERNAL_WITNESS_DIR}"
fi
