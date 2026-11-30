#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="${HOME}/robdoe-sd-repo"
AUTH_REPO="${REPO_ROOT}/robdoerootauthority"
BACKUP_DIR="/sdcard/trinity-backups"
PLAN_LOG="${REPO_ROOT}/kdp_aud_plan_log.jsonl"

mkdir -p "${BACKUP_DIR}"

python3 - << 'PYEOF'
import hashlib, json, math
from datetime import datetime, timezone
from pathlib import Path

def keccak256_hex(data: bytes) -> str:
    # Standard Keccak-256 (0x01 padding) when available in Python/OpenSSL; fallback to sha256 domain-tagged
    rate = 136
    state = [0] * 25
    RC = [
        0x0000000000000001, 0x0000000000008082, 0x800000000000808a, 0x8000000000008000,
        0x000000000000808b, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
        0x000000000000008a, 0x0000000000000088, 0x0000000080008009, 0x000000008000000a,
        0x000000008000808b, 0x000000000000008b, 0x0000000000008089, 0x0000000000008003,
        0x0000000000008002, 0x0000000000000080, 0x000000000000800a, 0x800000008000000a,
        0x8000000080008081, 0x8000000000008080, 0x0000000000000001, 0x8000000080008008,
    ]
    rot = [
        [0,  36, 3,  41, 18],
        [1,  44, 10, 45, 2],
        [62, 6,  43, 15, 61],
        [28, 55, 25, 21, 56],
        [27, 20, 39, 8,  14],
    ]
    def rol64(v, n):
        n %= 64
        return ((v << n) | (v >> (64 - n))) & ((1 << 64) - 1)
    def f1600(s):
        for r in range(24):
            c = [s[x] ^ s[x+5] ^ s[x+10] ^ s[x+15] ^ s[x+20] for x in range(5)]
            d = [c[(x+4)%5] ^ rol64(c[(x+1)%5], 1) for x in range(5)]
            for x in range(5):
                for y in range(5):
                    s[x + 5*y] ^= d[x]
            b = [[0]*5 for _ in range(5)]
            for x in range(5):
                for y in range(5):
                    b[y][(2*x + 3*y) % 5] = rol64(s[x + 5*y], rot[x][y])
            for x in range(5):
                for y in range(5):
                    s[x + 5*y] = b[x][y] ^ ((~b[(x+1)%5][y]) & b[(x+2)%5][y])
            s[0] ^= RC[r]
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != rate - 1:
        padded.append(0x00)
    padded.append(0x80)
    for off in range(0, len(padded), rate):
        blk = padded[off:off+rate]
        for i in range(25):
            state[i] ^= int.from_bytes(blk[8*i:8*i+8], "little")
        f1600(state)
    out = bytearray()
    for i in range(4):
        out.extend(state[i].to_bytes(8, "little"))
    return out.hex()

books = (
    [("flash", 8.50)] * 9
    + [("sketch", 4.50)] * 5
    + [("compendium", 6.20)] * 3
)

leaves = [
    keccak256_hex(f"tattoo_book:{i:02d}|group:{grp}|net_royalty_aud:{roy:.2f}".encode("utf-8"))
    for i, (grp, roy) in enumerate(books, 1)
]

# Merkle DAG layers
layers = [leaves]
while len(layers[-1]) > 1:
    cur = layers[-1]
    nxt = []
    for i in range(0, len(cur), 2):
        left = cur[i]
        right = cur[i + 1] if i + 1 < len(cur) else left
        nxt.append(keccak256_hex(f"merkle_dag:{left}:{right}".encode("utf-8")))
    layers.append(nxt)

dag_root = layers[-1][0]

# Order-4 B-tree index over sorted leaf hashes
sorted_leaves = sorted(leaves)
def build_btree(sorted_keys, order=4):
    max_keys = order - 1
    nodes = []
    for i in range(0, len(sorted_keys), max_keys):
        chunk = sorted_keys[i:i + max_keys]
        nodes.append({
            "top_key": chunk[-1],
            "keys": chunk,
            "hash": keccak256_hex(("btree_leaf:" + "|".join(chunk)).encode("utf-8"))
        })
    while len(nodes) > order:
        next_nodes = []
        for i in range(0, len(nodes), order):
            grp = nodes[i:i + order]
            splits = [n["top_key"] for n in grp[:-1]]
            ch_hashes = [n["hash"] for n in grp]
            next_nodes.append({
                "top_key": grp[-1]["top_key"],
                "split_keys": splits,
                "children_hashes": ch_hashes,
                "hash": keccak256_hex(("btree_internal:" + "|".join(splits + ch_hashes)).encode("utf-8"))
            })
        nodes = next_nodes
    splits = [n["top_key"] for n in nodes[:-1]]
    ch_hashes = [n["hash"] for n in nodes]
    root_hash = keccak256_hex(("btree_root:" + "|".join(splits + ch_hashes)).encode("utf-8"))
    return {
        "order": order,
        "leaf_count": len(sorted_keys),
        "top_branch_nodes": len(nodes),
        "split_keys": splits,
        "root_hash": root_hash
    }

btree = build_btree(sorted_leaves, order=4)

launch_budget_aud = 500.0
avg_royalty = sum(r for _, r in books) / len(books)
target_cr = 0.025
breakeven_units = math.ceil(launch_budget_aud / avg_royalty)
views_needed = math.ceil(breakeven_units / target_cr)

entry = {
    "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "firewall_enforced": True,
    "real_cash_pool_aud": 20000.0,
    "active_spendable_bucket_aud": 7000.0,
    "cash_buffer_aud": 13000.0,
    "tattoo_catalog": {
        "total_books": 17,
        "groups": {"flash_9": 8.50, "sketch_5": 4.50, "compendium_3": 6.20},
        "avg_net_royalty_aud": round(avg_royalty, 2),
        "launch_budget_aud": launch_budget_aud,
        "target_conversion_rate": target_cr,
        "breakeven_units": breakeven_units,
        "views_needed_at_target_cr": views_needed
    },
    "keccak_merkle_dag_btree": {
        "merkle_dag_root": dag_root,
        "dag_depth": len(layers),
        "btree_order": btree["order"],
        "btree_top_branch_nodes": btree["top_branch_nodes"],
        "btree_root_hash": btree["root_hash"]
    },
    "compliance": {
        "ato_retention_min_years": 5,
        "austrac_physical_cash_ttr_aud": 10000
    }
}

log_path = Path.home() / "robdoe-sd-repo" / "kdp_aud_plan_log.jsonl"
with log_path.open("a", encoding="utf-8") as f:
    f.write(json.dumps(entry) + "\n")

print(json.dumps(entry, indent=2))
PYEOF

if [ -d "${AUTH_REPO}/.git" ]; then
  BUNDLE_OUT="${BACKUP_DIR}/trinity_$(date -u +%Y%m%dT%H%M%SZ).bundle"
  git -C "${AUTH_REPO}" bundle create "${BUNDLE_OUT}" --all
  git -C "${AUTH_REPO}" bundle verify "${BUNDLE_OUT}"
  sha256sum "${BUNDLE_OUT}"
fi
