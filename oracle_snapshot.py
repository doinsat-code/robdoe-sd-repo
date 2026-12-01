import datetime, hashlib, json, os, sys

append_flag = "--append" in sys.argv
deed = "robdoe.com"
settled_cash = 45000.00
spend_pool = 7000.00
spend_used = 500.00
spend_left = spend_pool - spend_used
full_spend = 6800.00
surplus_mo = spend_pool - full_spend
buffer_cash = 13000.00
runway_mo = round(buffer_cash / full_spend, 2)
lighters_pool = 2000.00

liq_rem = 250000.00 - settled_cash
eq_rem = 250000.00
real_gap = 500000.00 - settled_cash
conv_log_rem = 475000.00

rec = {
    "ts_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "commit": "1c24910",
    "deed": deed,
    "settled_cash_aud": settled_cash,
    "spendable_left_aud": spend_left,
    "monthly_surplus_aud": surplus_mo,
    "buffer_cash_aud": buffer_cash,
    "runway_months": runway_mo,
    "lighters_pool_aud": lighters_pool,
    "liq_remaining_aud": liq_rem,
    "eq_remaining_aud": eq_rem,
    "real_gap_aud": real_gap,
    "conv_log_remaining_aud": conv_log_rem,
    "merkle_root": "c9b6975b3c45b1fc4b3c42f59c44f4495462a92d3ad4b9877f427ca0eb3f9ae8",
    "bft_quorum": "9ec7d5babebbad783bca498772da88db220492bcbd87112e0399a3257627353f",
}
rec["record_sha256"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()

if append_flag:
    out_path = os.path.join(os.getcwd(), "conversion_index.jsonl")
    with open(out_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")

print(
    "deed:", deed,
    "settled:", settled_cash,
    "spend_left:", spend_left,
    "surplus_mo:", surplus_mo,
    "buf_mo:", runway_mo,
    "lighters:", lighters_pool,
    "liq_rem:", liq_rem,
    "eq_rem:", eq_rem,
    "real_gap:", real_gap,
    "conv_log_rem:", conv_log_rem,
)
