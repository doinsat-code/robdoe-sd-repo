#!/usr/bin/env python3
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def log_conversion(
    target_aud: float = 500000.0,
    equity_aud: float = 250000.0,
    liquidity_aud: float = 250000.0,
    converted_aud: float = 0.0,
):
    if target_aud < 0 or equity_aud < 0 or liquidity_aud < 0 or converted_aud < 0:
        raise ValueError("Inputs must be non-negative.")

    ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_root = Path.home() / "robdoe-sd-repo"
    plan_log = repo_root / "kdp_aud_plan_log.jsonl"
    parcel_log = repo_root / "parcels_ledger.jsonl"
    backup_dir = Path("/sdcard/trinity-backups")
    r2_dir = backup_dir / "external_witness"
    r3_dir = Path(os.environ.get("EXTERNAL_WITNESS_DIR", "/sdcard/Documents/trinity_witness_r3"))

    rem_to_convert = round(max(0.0, target_aud - converted_aud), 2)

    bundles = sorted(backup_dir.glob("trinity_*.bundle"), key=lambda p: p.stat().st_mtime, reverse=True)
    assert bundles, "No trinity_*.bundle found in /sdcard/trinity-backups"
    latest_bundle = bundles[0]
    b_name = latest_bundle.name

    replicas = [latest_bundle, r2_dir / b_name, r3_dir / b_name]
    shas = [hashlib.sha256(p.read_bytes()).hexdigest() for p in replicas]
    assert len(set(shas)) == 1, f"3/3 BFT mismatch: {shas}"

    record = {
        "ts_utc": ts_utc,
        "pool_id": "EQUITY_LIQUIDITY_CONVERSION_500K",
        "mode": "BANK_ONLY_NO_STOP_START",
        "kinetic_watts": 0,
        "firewall_enforced": True,
        "separate_from_aud_20k_pool": True,
        "conversion": {
            "target_aud": round(target_aud, 2),
            "equity_leg_aud": round(equity_aud, 2),
            "liquidity_leg_aud": round(liquidity_aud, 2),
            "settled_converted_aud": round(converted_aud, 2),
            "remaining_to_convert_aud": rem_to_convert,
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
        (wdir / f"equity_liquidity_conv_{stamp}.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )

    print("==================================================================")
    print("POOL ID              : EQUITY_LIQUIDITY_CONVERSION_500K (0W)")
    print(f"TARGET / SETTLED     : A${target_aud:,.2f} (Eq A${equity_aud:,.2f} | Liq A${liquidity_aud:,.2f}) | Settled A${converted_aud:,.2f}")
    print(f"REMAINING TO CONV    : A${rem_to_convert:,.2f} (Real Cash Pool A$20,000.00 untouched)")
    print(f"3/3 BFT QUORUM       : {shas[0]}")
    print("==================================================================")


if __name__ == "__main__":
    t = float(sys.argv[1]) if len(sys.argv) > 1 else 500000.0
    e = float(sys.argv[2]) if len(sys.argv) > 2 else 250000.0
    l = float(sys.argv[3]) if len(sys.argv) > 3 else 250000.0
    c = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    log_conversion(t, e, l, c)
