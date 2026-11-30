#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="${HOME}/robdoe-sd-repo"
AUTH_REPO="${REPO_ROOT}/robdoerootauthority"
BACKUP_DIR="/sdcard/trinity-backups"
WITNESS_DIR="${BACKUP_DIR}/witness"
PLAN_LOG="${REPO_ROOT}/kdp_aud_plan_log.jsonl"

# Set your external git remote and/or external witness path if needed:
# export GIT_REMOTE="${GIT_REMOTE:-origin}"
# export GIT_BRANCH="${GIT_BRANCH:-main}"
# export EXTERNAL_WITNESS_DIR="${EXTERNAL_WITNESS_DIR:-/storage/emulated/0/Documents/witness}"

mkdir -p "${BACKUP_DIR}" "${WITNESS_DIR}"

python3 - << 'PYEOF'
import hashlib, json, math
from datetime import datetime, timezone
from pathlib import Path

def keccak256_hex(data: bytes) -> str:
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

books = [("flash", 8.50)] * 9 + [("sketch", 4.50)] * 5 + [("compendium", 6.20)] * 3
leaves = [keccak256_hex(f"tattoo_book:{i:02d}|group:{grp}|net_royalty_aud:{roy:.2f}".encode()) for i, (grp, roy) in enumerate(books, 1)]
layers = [leaves]
while len(layers[-1]) > 1:
    cur = layers[-1]
    nxt = [keccak256_hex(f"merkle_dag:{cur[i]}:{cur[i+1] if i+1 < len(cur) else cur[i]}".encode()) for i in range(0, len(cur), 2)]
    layers.append(nxt)
dag_root = layers[-1][0]

sorted_leaves = sorted(leaves)
nodes = [{"top_key": sorted_leaves[i:i+3][-1], "keys": sorted_leaves[i:i+3], "hash": keccak256_hex(("btree_leaf:" + "|".join(sorted_leaves[i:i+3])).encode())} for i in range(0, len(sorted_leaves), 3)]
while len(nodes) > 4:
    nxt_nodes = []
    for i in range(0, len(nodes), 4):
        grp = nodes[i:i+4]
        splits = [n["top_key"] for n in grp[:-1]]
        ch = [n["hash"] for n in grp]
        nxt_nodes.append({"top_key": grp[-1]["top_key"], "split_keys": splits, "children_hashes": ch, "hash": keccak256_hex(("btree_internal:" + "|".join(splits + ch)).encode())})
    nodes = nxt_nodes
splits = [n["top_key"] for n in nodes[:-1]]
ch = [n["hash"] for n in nodes]
btree_root = keccak256_hex(("btree_root:" + "|".join(splits + ch)).encode())

avg_royalty = round(sum(r for _, r in books) / len(books), 2)
breakeven_units = math.ceil(500.0 / avg_royalty)
views_needed = math.ceil(breakeven_units / 0.025)

entry = {
    "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "firewall_enforced": True,
    "real_cash_pool_aud": 20000.0,
    "active_spendable_bucket_aud": 7000.0,
    "cash_buffer_aud": 13000.0,
    "tattoo_catalog": {
        "total_books": 17,
        "groups": {"flash_9": 8.50, "sketch_5": 4.50, "compendium_3": 6.20},
        "avg_net_royalty_aud": avg_royalty,
        "launch_budget_aud": 500.0,
        "target_conversion_rate": 0.025,
        "breakeven_units": breakeven_units,
        "views_needed_at_target_cr": views_needed
    },
    "markets": ["kdp_print_ebook", "digital_flash_packs", "sketch_lettering_channels"],
    "keccak_merkle_dag_btree": {
        "merkle_dag_root": dag_root,
        "dag_depth": len(layers),
        "btree_order": 4,
        "btree_root_hash": btree_root
    },
    "compliance": {
        "ato_retention_min_years": 5,
        "austrac_physical_cash_ttr_aud": 10000
    }
}

log_path = Path.home() / "robdoe-sd-repo" / "kdp_aud_plan_log.jsonl"
with log_path.open("a", encoding="utf-8") as f:
    f.write(json.dumps(entry) + "\n")

witness_json = Path("/sdcard/trinity-backups/witness") / f"witness_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
witness_json.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
print("Wrote witness record:", witness_json)
PYEOF

cd "${REPO_ROOT}"
git add run_all_witness.sh kdp_aud_plan_log.jsonl
git commit -m "Lock 17 tattoo books DAG/B-tree + multi-market + witness snapshot" || true

REMOTE_NAME="${GIT_REMOTE:-origin}"
BRANCH_NAME="${GIT_BRANCH:-$(git rev-parse --abbrev-ref HEAD)}"
if git remote get-url "${REMOTE_NAME}" >/dev/null 2>&1; then
  git push "${REMOTE_NAME}" "${BRANCH_NAME}"
else
  echo "No git remote '${REMOTE_NAME}' configured yet; add one with: git remote add origin <URL>"
fi

TS_NOW="$(date -u +%Y%m%dT%H%M%SZ)"
BUNDLE_OUT="${BACKUP_DIR}/trinity_${TS_NOW}.bundle"
if [ -d "${AUTH_REPO}/.git" ]; then
  git -C "${AUTH_REPO}" bundle create "${BUNDLE_OUT}" --all
  git -C "${AUTH_REPO}" bundle verify "${BUNDLE_OUT}"
  sha256sum "${BUNDLE_OUT}" | tee "${WITNESS_DIR}/trinity_${TS_NOW}.bundle.sha256"
fi

if [ -n "${EXTERNAL_WITNESS_DIR:-}" ]; then
  mkdir -p "${EXTERNAL_WITNESS_DIR}"
  cp -f "${BUNDLE_OUT}" "${WITNESS_DIR}/trinity_${TS_NOW}.bundle.sha256" "${EXTERNAL_WITNESS_DIR}/"
  echo "Copied bundle + sha256 to external witness dir: ${EXTERNAL_WITNESS_DIR}"
fi
