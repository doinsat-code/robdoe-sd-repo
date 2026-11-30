#!/usr/bin/env python3
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def track_drilling(gross_aud: float = 0.0, cost_aud: float = 0.0, jobs_count: int = 0):
    if gross_aud < 0 or cost_aud < 0 or jobs_count < 0:
        raise ValueError("Inputs must be non-negative.")

    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_root = Path.home() / "robdoe-sd-repo"
    plan_log = repo_root / "kdp_aud_plan_log.jsonl"
    parcel_log = repo_root / "parcels_ledger.jsonl"
    backup_dir = Path("/sdcard/trinity-backups")
    r2_dir = backup_dir / "external_witness"
    r3_dir = Path(os.environ.get("EXTERNAL_WITNESS_DIR", "/sdcard/Documents/trinity_witness_r3"))

    net_profit_aud = round(gross_aud - cost_aud, 2)
    avg_per_job = round(net_profit_aud / jobs_count, 2) if jobs_count > 0 else 0.0

    bundles = sorted(backup_dir.glob("trinity_*.bundle"), key=lambda p: p.stat().st_mtime, reverse=True)
    assert bundles, "No trinity_*.bundle found in /sdcard/trinity-backups"
    latest_bundle = bundles[0]
    b_name = latest_bundle.name

    replicas = [latest_bundle, r2_dir / b_name, r3_dir / b_name]
    shas = [hashlib.sha256(p.read_bytes()).hexdigest() for p in replicas]
    assert len(set(shas)) == 1, f"3/3 BFT mismatch: {shas}"

    record = {
        "ts_utc": ts_utc,
        "tracker_id": "DRILLING_EARNINGS_TRACKER",
        "mode": "BANK_ONLY_NO_STOP_START",
        "kinetic_watts": 0,
        "crypto_mining_enabled": False,
        "firewall_enforced": True,
        "drilling": {
            "jobs_count": jobs_count,
            "gross_revenue_aud": round(gross_aud, 2),
            "drill_and_gear_cost_aud": round(cost_aud, 2),
            "net_profit_aud": net_profit_aud,
            "avg_net_per_job_aud": avg_per_job,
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
        (wdir / f"drilling_tracker_{stamp}.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )

    print("==================================================================")
    print("DRILLING TRACKER     : CRYPTO MINING OFF (0W, NO LOOPS)")
    print(f"JOBS & GROSS         : {jobs_count} jobs | Gross A${gross_aud:,.2f} | Cost A${cost_aud:,.2f}")
    print(f"NET DRILLING PROFIT  : A${net_profit_aud:,.2f} (Avg/Job A${avg_per_job:,.2f})")
    print(f"3/3 BFT QUORUM       : {shas[0]}")
    print("==================================================================")


if __name__ == "__main__":
    g = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
    c = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    j = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    track_drilling(g, c, j)
