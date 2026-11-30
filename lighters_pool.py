#!/usr/bin/env python3
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def run_lighters_pool(pool_alloc_aud: float = 0.0, spend_used_aud: float = 0.0, units_count: int = 0):
    if pool_alloc_aud < 0 or spend_used_aud < 0 or units_count < 0:
        raise ValueError("Inputs must be non-negative.")

    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_root = Path.home() / "robdoe-sd-repo"
    plan_log = repo_root / "kdp_aud_plan_log.jsonl"
    parcel_log = repo_root / "parcels_ledger.jsonl"
    backup_dir = Path("/sdcard/trinity-backups")
    r2_dir = backup_dir / "external_witness"
    r3_dir = Path(os.environ.get("EXTERNAL_WITNESS_DIR", "/sdcard/Documents/trinity_witness_r3"))

    remaining_pool = round(max(0.0, pool_alloc_aud - spend_used_aud), 2)

    bundles = sorted(backup_dir.glob("trinity_*.bundle"), key=lambda p: p.stat().st_mtime, reverse=True)
    assert bundles, "No trinity_*.bundle found in /sdcard/trinity-backups"
    latest_bundle = bundles[0]
    b_name = latest_bundle.name

    replicas = [latest_bundle, r2_dir / b_name, r3_dir / b_name]
    shas = [hashlib.sha256(p.read_bytes()).hexdigest() for p in replicas]
    assert len(set(shas)) == 1, f"3/3 BFT mismatch: {shas}"

    record = {
        "ts_utc": ts_utc,
        "pool_id": "LIGHTERS_POOL",
        "mode": "BANK_ONLY_NO_STOP_START",
        "kinetic_watts": 0,
        "firewall_enforced": True,
        "separate_from_aud_20k_pool": True,
        "lighters_pool": {
            "allocated_aud": round(pool_alloc_aud, 2),
            "spend_used_aud": round(spend_used_aud, 2),
            "remaining_aud": remaining_pool,
            "units_count": units_count,
        },
        "bft_witness": {
            "quorum": "3/3_IDENTICAL",
            "bundle_name": b_name,
            "bundle_sha256": shas[0],
        },
        "compliance": {
            "ato_retention_min_years": 5,
            "austrac_physical_cash_ttr_aud": 10000,
        },
    }

    with plan_log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    with parcel_log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for wdir in (r2_dir, r3_dir):
        wdir.mkdir(parents=True, exist_ok=True)
        (wdir / f"lighters_pool_{stamp}.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )

    print("==================================================================")
    print("POOL ID              : LIGHTERS_POOL (BANK_ONLY_NO_STOP_START, 0W)")
    print(f"POOL ALLOC / REM     : A${pool_alloc_aud:,.2f} / A${remaining_pool:,.2f} (spent A${spend_used_aud:,.2f})")
    print(f"LIGHTER UNITS        : {units_count}")
    print(f"3/3 BFT QUORUM       : {shas[0]}")
    print("==================================================================")


if __name__ == "__main__":
    alloc = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
    spent = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    u = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    run_lighters_pool(alloc, spent, u)
