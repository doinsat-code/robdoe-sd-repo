import argparse
import datetime
import hashlib
import json

COMMIT = "1c24910"
DEED = "robdoe.com"
MERKLE_ROOT = "c9b6975b3c45b1fc4b3c42f59c44f4495462a92d3ad4b9877f427ca0eb3f9ae8"
BFT_QUORUM = "9ec7d5babebbad783bca498772da88db220492bcbd87112e0399a3257627353f"

AVG_ROY = 6.92
CAP_AUD = 500.00
TAX_RATE = 0.32
FULL_SPEND_AUD = 6800.00
REAL_SETTLED_CASH_AUD = 45000.00  # A$20,000.00 base + A$25,000.00 tranche


def channel_kdp(units: int) -> dict:
    gross = round(units * AVG_ROY, 2)
    above_cap = round(max(0.0, gross - CAP_AUD), 2)
    reinvest_50 = round(0.50 * above_cap, 2)
    retained_pre_tax = round(min(gross, CAP_AUD) + 0.50 * above_cap, 2)
    tax_reserve = round(retained_pre_tax * TAX_RATE, 2)
    after_tax_retained = round(retained_pre_tax - tax_reserve, 2)
    net_vs_spend = round(after_tax_retained - FULL_SPEND_AUD, 2)
    return {
        "units": units,
        "gross_aud": gross,
        "above_cap_aud": above_cap,
        "reinvest_50_aud": reinvest_50,
        "retained_pre_tax_aud": retained_pre_tax,
        "tax_reserve_32_aud": tax_reserve,
        "after_tax_retained_aud": after_tax_retained,
        "net_after_tax_vs_spend_aud": net_vs_spend,
        "settled_kdp_aud": 0.0,
    }


def channel_cleared_aud(cleared_aud: float) -> dict:
    cleared_aud = round(max(0.0, cleared_aud), 2)
    tax_holdback = round(cleared_aud * TAX_RATE, 2)
    net_post_tax = round(cleared_aud - tax_holdback, 2)
    new_settled_cash = round(REAL_SETTLED_CASH_AUD + net_post_tax, 2)
    liq_remaining = round(max(0.0, 250000.00 - new_settled_cash), 2)
    eq_remaining = 250000.00
    real_gap = round(max(0.0, 500000.00 - new_settled_cash), 2)
    return {
        "cleared_aud_inflow": cleared_aud,
        "tax_reserve_32_aud": tax_holdback,
        "net_post_tax_channel_aud": net_post_tax,
        "projected_settled_cash_aud": new_settled_cash,
        "liq_remaining_aud": liq_remaining,
        "eq_remaining_aud": eq_remaining,
        "real_gap_aud": real_gap,
        "conv_log_remaining_aud": 475000.00,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="0W on-demand AUD & KDP channeling script")
    parser.add_argument("--units", type=int, default=3243, help="Monthly KDP units to model")
    parser.add_argument("--cleared-aud", type=float, default=0.0, help="Cleared AUD inflow to channel")
    parser.add_argument("--append-log", action="store_true", help="Append verified row to conversion_index.jsonl")
    args = parser.parse_args()

    payload = {
        "ts_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "0W_BANK_ONLY_NO_STOP_START",
        "firewall_enforced": True,
        "commit": COMMIT,
        "deed": DEED,
        "pools": {
            "spendable_bucket_aud": 7000.00,
            "spendable_used_aud": 500.00,
            "spendable_left_aud": 6500.00,
            "baseline_surplus_mo_aud": 200.00,
            "full_spend_mo_aud": FULL_SPEND_AUD,
            "buffer_cash_aud": 13000.00,
            "buffer_runway_months": 1.91,
            "lighters_pool_aud": 2000.00,
            "lighters_rule": "plain_units_only_zero_stickers",
        },
        "kdp_model": channel_kdp(args.units),
        "settled_channel": channel_cleared_aud(args.cleared_aud),
        "merkle_root": MERKLE_ROOT,
        "bft_quorum": BFT_QUORUM,
    }
    payload["record_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()

    if args.append_log:
        with open("conversion_index.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")

    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
