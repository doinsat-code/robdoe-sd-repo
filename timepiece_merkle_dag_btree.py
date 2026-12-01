import datetime
import hashlib
import json

COMMIT = "5124376"
DEED = "robdoe.com"
WITNESS_MERKLE = "c9b6975b3c45b1fc4b3c42f59c44f4495462a92d3ad4b9877f427ca0eb3f9ae8"
BFT_QUORUM = "9ec7d5babebbad783bca498772da88db220492bcbd87112e0399a3257627353f"
RECON_SHA = "020ca97070f1242497067caabd8e37e1f3606f0b2228edfae40cf60fa30baf44"


def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def compute_merkle_root(hashes: list[str]) -> str:
    level = list(hashes)
    if not level:
        return sha256_hex(b"empty")
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        level = [
            sha256_hex((level[i] + level[i + 1]).encode("utf-8"))
            for i in range(0, len(level), 2)
        ]
    return level[0]


def main() -> None:
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    layers = {
        "circadian": {
            "dial_hours": 24,
            "mode": "0W_BANK_ONLY_NO_STOP_START",
            "execution": "manual_on_demand_only_no_background_loops",
            "firewall_enforced": True,
        },
        "bioelectric_rotational": {
            "cycles": ["transmembrane_ion_potential", "atp_synthase_rotational_torque"],
            "pools_aud": {
                "spendable_bucket": 7000.0,
                "spendable_used": 500.0,
                "spendable_left": 6500.0,
                "baseline_surplus_mo": 200.0,
                "full_spend_mo": 6800.0,
                "buffer_cash": 13000.0,
                "buffer_runway_months": 1.91,
                "lighters_pool": 2000.0,
                "lighters_rule": "plain_units_only_zero_stickers",
            },
        },
        "quartz": {
            "oscillator_hz": 32768,
            "kdp_catalog_books": 17,
            "avg_net_royalty_aud": 6.92,
            "target_cr_pct": 2.5,
            "kdp_cap_mo_aud": 500.0,
            "above_cap_split": "50_50_reinvest_retained",
            "tax_reserve_pct": 32.0,
            "benchmark_units": 3243,
            "benchmark_gross_aud": 22441.56,
            "benchmark_reinvest_50_aud": 10970.78,
            "benchmark_retained_pre_tax_aud": 11470.78,
            "benchmark_tax_32_aud": 3670.65,
            "benchmark_after_tax_aud": 7800.13,
            "benchmark_net_vs_spend_aud": 1000.13,
            "settled_kdp_aud": 0.0,
        },
        "settled_oracle": {
            "deed": DEED,
            "base_settled_aud": 20000.0,
            "tranche_settled_aud": 25000.0,
            "settled_cash_aud": 45000.0,
            "liq_target_aud": 250000.0,
            "liq_remaining_aud": 205000.0,
            "eq_target_aud": 250000.0,
            "eq_remaining_aud": 250000.0,
            "real_gap_aud": 455000.0,
            "reconciled_conv_log_remaining_aud": 455000.0,
            "reconciliation_sha256": RECON_SHA,
        },
        "git_ledger": {
            "commit": COMMIT,
            "daily_tags_count": 365,
            "conversion_index_rows": 6,
            "corrupt_lines": 0,
            "witness_merkle_root": WITNESS_MERKLE,
            "bft_quorum": BFT_QUORUM,
        },
    }

    leaf_hashes = {
        name: sha256_hex(json.dumps(obj, sort_keys=True).encode("utf-8"))
        for name, obj in layers.items()
    }
    merkle_root = compute_merkle_root([leaf_hashes[k] for k in layers.keys()])

    sorted_keys = sorted(leaf_hashes.values())
    btree_index = {
        "tree_type": "btree",
        "order": 3,
        "sorted_leaf_digests": sorted_keys,
        "child_digests": [sha256_hex(d.encode("utf-8")) for d in sorted_keys],
    }
    btree_root = sha256_hex(json.dumps(btree_index, sort_keys=True).encode("utf-8"))

    dag_graph = {
        "graph_type": "dag",
        "nodes": {
            **leaf_hashes,
            "merkle_root": merkle_root,
            "btree_root": btree_root,
        },
        "edges": [
            ["circadian", "bioelectric_rotational"],
            ["bioelectric_rotational", "quartz"],
            ["quartz", "settled_oracle"],
            ["settled_oracle", "git_ledger"],
            ["git_ledger", "merkle_root"],
            ["git_ledger", "btree_root"],
        ],
    }
    dag_root = sha256_hex(json.dumps(dag_graph, sort_keys=True).encode("utf-8"))
    master_roothash = sha256_hex((merkle_root + btree_root + dag_root).encode("utf-8"))

    out = {
        "ts_utc": now_utc,
        "mode": "0W_BANK_ONLY_NO_STOP_START",
        "firewall_enforced": True,
        "commit": COMMIT,
        "deed": DEED,
        "leaf_hashes": leaf_hashes,
        "merkle_root": merkle_root,
        "btree_root": btree_root,
        "dag_root": dag_root,
        "master_roothash": master_roothash,
    }

    with open("roothash_timepiece.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")

    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
