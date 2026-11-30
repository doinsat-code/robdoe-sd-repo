#!/usr/bin/env python3
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def track_auspost(alloc_aud: float = 0.0, spend_used_aud: float = 0.0, parcels_count: int = 0):
    if alloc_aud < 0 or spend_used_aud < 0 or parcels_count < 0:
        raise ValueError("Inputs must be non-negative.")

    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_root = Path.home() / "robdoe-sd-repo"
    plan_log = repo_root / "kdp_aud_plan_log.jsonl"
    parcel_log = repo_root / "parcels_ledger.jsonl"
    backup_dir = Path("/sdcard/trinity-backups")
    r2_dir = backup_dir / "external_witness"
    r3_dir = Path(os.environ.get("EXTERNAL_WITNESS_DIR", "/sdcard/Documents/trinity_witness_r3"))

    rem_alloc = round(max(0.0, alloc_aud - spend_used_aud), 2)
    avg_per_parcel = round(spend_used_aud / parcels_count, 2) if parcels_count > 0 else 0.0

    bundles = sorted(backup_dir.glob("trinity_*.bundle"), key=lambda p: p.stat().st_mtime, reverse=True)
    assert bundles, "No trinity_*.bundle found in /sdcard/trinity-backups"
    latest_bundle = bundles[0]
    b_name = latest_bundle.name

    replicas = [latest_bundle, r2_dir / b_name, r3_dir / b_name]
    shas = [hashlib.sha256(p.read_bytes()).hexdigest() for p in replicas]
    assert len(set(shas)) == 1, f"3/3 BFT mismatch: {shas}"

    record = {
        "ts_utc": ts_utc,
        "pool_id": "AUSPOST_POOL",
        "mode": "BANK_ONLY_NO_STOP_START",
        "kinetic_watts": 0,
        "firewall_enforced": True,
        "separate_from_aud_20k_pool": True,
        "auspost": {
            "allocated_aud": round(alloc_aud, 2),
            "spend_used_aud": round(spend_used_aud, 2),
            "remaining_aud": rem_alloc,
            "parcels_count": parcels_count,
            "avg_cost_per_parcel_aud": avg_per_parcel,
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
        (wdir / f"auspost_tracker_{stamp}.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )

    print("==================================================================")
    print("POOL ID              : AUSPOST_POOL (BANK_ONLY_NO_STOP_START, 0W)")
    print(f"POSTAGE ALLOC / REM  : A${alloc_aud:,.2f} / A${rem_alloc:,.2f} (Spent A${spend_used_aud:,.2f})")
    print(f"PARCELS & AVG COST   : {parcels_count} parcels | Avg A${avg_per_parcel:,.2f}/parcel")
    print(f"3/3 BFT QUORUM       : {shas[0]}")
    print("==================================================================")


if __name__ == "__main__":
    a = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
    s = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    p = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    track_auspost(a, s, p)
