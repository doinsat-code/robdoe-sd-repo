#!/usr/bin/env python3
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def bank_snapshot(sold_units: int = 73, spend_used_aud: float = 500.0):
    if sold_units < 0 or spend_used_aud < 0:
        raise ValueError("Inputs must be non-negative.")

    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_root = Path.home() / "robdoe-sd-repo"
    plan_log = repo_root / "kdp_aud_plan_log.jsonl"
    parcel_log = repo_root / "parcels_ledger.jsonl"
    backup_dir = Path("/sdcard/trinity-backups")
    r2_dir = backup_dir / "external_witness"
    r3_dir = Path(os.environ.get("EXTERNAL_WITNESS_DIR", "/sdcard/Documents/trinity_witness_r3"))

    avg_royalty = round((9 * 8.50 + 5 * 4.50 + 3 * 6.20) / 17.0, 2)  # A$6.92
    kdp_cap = 500.0
    est_royalty = round(sold_units * avg_royalty, 2)
    above_cap = round(max(0.0, est_royalty - kdp_cap), 2)
    bank_reinvest_50 = round(above_cap * 0.50, 2)
    bank_retained_50 = round(above_cap - bank_reinvest_50, 2)

    total_pool = 20000.0
    active_bucket = 7000.0
    buffer_pool = 13000.0
    rem_bucket = round(max(0.0, active_bucket - spend_used_aud), 2)

    bundles = sorted(backup_dir.glob("trinity_*.bundle"), key=lambda p: p.stat().st_mtime, reverse=True)
    assert bundles, "No trinity_*.bundle found in /sdcard/trinity-backups"
    latest_bundle = bundles[0]
    b_name = latest_bundle.name

    replicas = [latest_bundle, r2_dir / b_name, r3_dir / b_name]
    shas = [hashlib.sha256(p.read_bytes()).hexdigest() for p in replicas]
    assert len(set(shas)) == 1, f"3/3 BFT mismatch: {shas}"

    record = {
        "ts_utc": ts_utc,
        "mode": "BANK_ONLY_NO_STOP_START",
        "daemons_or_loops_started": False,
        "firewall_enforced": True,
        "banking": {
            "sold_units": sold_units,
            "est_royalty_aud": est_royalty,
            "kdp_cap_aud": kdp_cap,
            "above_cap_aud": above_cap,
            "banked_reinvest_50pct_aud": bank_reinvest_50,
            "banked_retained_50pct_aud": bank_retained_50,
            "real_cash_pool_aud": total_pool,
            "remaining_spendable_bucket_aud": rem_bucket,
            "cash_buffer_aud": buffer_pool,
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
        (wdir / f"bank_only_{stamp}.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )

    print("==================================================================")
    print("MODE                 : BANK_ONLY_NO_STOP_START (NO LOOPS)")
    print(f"ROYALTIES BANKED     : {sold_units} u -> A${est_royalty:,.2f} (50% reinv A${bank_reinvest_50:,.2f} | 50% ret A${bank_retained_50:,.2f})")
    print(f"BUCKET / BUFFER      : A${rem_bucket:,.2f} rem / A${buffer_pool:,.2f} buffer (Pool A${total_pool:,.2f})")
    print(f"3/3 BFT QUORUM       : {shas[0]}")
    print("==================================================================")


if __name__ == "__main__":
    u = int(sys.argv[1]) if len(sys.argv) > 1 else 73
    s = float(sys.argv[2]) if len(sys.argv) > 2 else 500.0
    bank_snapshot(u, s)
