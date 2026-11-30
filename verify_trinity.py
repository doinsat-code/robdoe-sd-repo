from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from keccak_util import compute_leaf_keccak, merkle_root

REPO = Path(__file__).resolve().parent
RECEIPT_PATH = REPO / "trinity_receipt.json"
CHAIN_PATH = REPO / "trinity_chain.jsonl"
SUBREPOS_PATH = REPO / "subrepo_heads.json"
EDITIONS_PATH = REPO / "erc1155_editions.json"

EXPECTED_ROOT = "0x73ed2ab125eb4a9a2b6223fee67cc3f4e2b5f7691b763622bb78d377770ef0fe"
EXPECTED_CID = "QmZHHzMhY9iqjHLTkRbAVbUHAC4cjsbzZC2Y5g9oL7hP1v"
EXPECTED_TOKEN_ID = "23265368770215002797535824755483335265611191279016202908190967489528951110311"
DEFAULT_ARC_WINDOW_SEC = 129600


def sha256_file(path: Path) -> tuple[str, int]:
    sha = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            sha.update(chunk)
            size += len(chunk)
    return sha.hexdigest(), size


def main() -> int:
    strict_merkle = "--strict-merkle" in sys.argv

    if not RECEIPT_PATH.exists() or not CHAIN_PATH.exists():
        print("FAIL: Missing trinity_receipt.json or trinity_chain.jsonl")
        return 1

    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
    root_val = str(receipt.get("merkle_root_keccak256", "")).lower()
    if root_val != EXPECTED_ROOT.lower():
        print(f"FAIL: Receipt root mismatch -> got {root_val}, expected {EXPECTED_ROOT}")
        return 1

    domain = receipt.get("domain", {})
    token_id = str(domain.get("token_id_uint256", ""))
    if token_id != EXPECTED_TOKEN_ID:
        print(f"FAIL: Domain token ID mismatch -> got {token_id}")
        return 1

    artifacts = receipt.get("artifacts", {})
    declared_count = receipt.get("artifact_count")
    if declared_count is not None and int(declared_count) != len(artifacts):
        print(f"FAIL: artifact_count ({declared_count}) != artifacts dict length ({len(artifacts)})")
        return 1

    verified = 0
    computed_leaves: list[str] = []
    all_have_leaf_keccak = True

    for rel_path, meta in artifacts.items():
        target = (REPO / rel_path).resolve()
        if not target.is_file():
            print(f"FAIL: Missing artifact file -> {rel_path}")
            return 1

        actual_sha, actual_bytes = sha256_file(target)
        expected_sha = str(meta.get("sha256", "")).lower()
        if actual_sha.lower() != expected_sha:
            print(f"FAIL: SHA-256 mismatch on {rel_path} -> expected {expected_sha}, got {actual_sha}")
            return 1

        expected_bytes = meta.get("bytes")
        if expected_bytes is not None and actual_bytes != int(expected_bytes):
            print(f"FAIL: Size mismatch on {rel_path} -> expected {expected_bytes}, got {actual_bytes}")
            return 1

        actual_leaf = compute_leaf_keccak(rel_path, actual_bytes, actual_sha)
        leaf_k = meta.get("leaf_keccak256")
        if leaf_k:
            if str(leaf_k).lower() != actual_leaf.lower():
                print(f"FAIL: leaf_keccak256 mismatch on {rel_path} -> expected {leaf_k}, got {actual_leaf}")
                return 1
            computed_leaves.append(actual_leaf)
        else:
            all_have_leaf_keccak = False

        verified += 1

    merkle_status = "stored-only"
    if all_have_leaf_keccak and len(computed_leaves) == len(artifacts):
        recomputed_root = merkle_root(computed_leaves).lower()
        if recomputed_root == root_val:
            merkle_status = "recomputed-match"
        elif strict_merkle:
            print(f"FAIL: Recomputed Merkle root {recomputed_root} != expected {root_val}")
            return 1
        else:
            merkle_status = "recomputed-diff"

    chain_records: list[dict] = []
    with CHAIN_PATH.open("r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if line:
                chain_records.append(json.loads(line))

    if not chain_records:
        print("FAIL: trinity_chain.jsonl is empty")
        return 1

    first_rec = chain_records[0]
    if str(first_rec.get("receipt_cid", "")) != EXPECTED_CID:
        print(f"FAIL: Chain[0] receipt_cid mismatch -> got {first_rec.get('receipt_cid')}")
        return 1
    if str(first_rec.get("merkle_root_keccak256", "")).lower() != EXPECTED_ROOT.lower():
        print(f"FAIL: Chain[0] merkle_root_keccak256 mismatch -> got {first_rec.get('merkle_root_keccak256')}")
        return 1

    editions_by_seq: dict[int, dict] = {}
    if EDITIONS_PATH.exists():
        ed_data = json.loads(EDITIONS_PATH.read_text(encoding="utf-8"))
        for ed in ed_data.get("editions", []):
            editions_by_seq[int(ed["seq"])] = ed

    prev_rec: dict | None = None
    for idx, rec in enumerate(chain_records, start=1):
        seq = int(rec.get("seq", -1))
        if seq != idx:
            print(f"FAIL: Chain sequence out of order at line {idx} -> got seq={seq}")
            return 1
        if not rec.get("receipt_cid"):
            print(f"FAIL: Missing receipt_cid at seq={seq}")
            return 1

        if prev_rec is not None:
            expected_prev = str(prev_rec.get("receipt_cid", ""))
            got_prev = str(rec.get("prev_cid", ""))
            if got_prev != expected_prev:
                print(f"FAIL: prev_cid break at seq={seq} -> got {got_prev}, expected {expected_prev}")
                return 1

        if "erc1155_token_id" in rec:
            if str(rec["erc1155_token_id"]) != str(seq):
                print(f"FAIL: erc1155_token_id mismatch at seq={seq} -> got {rec['erc1155_token_id']}")
                return 1
            supply = int(rec.get("erc1155_supply", 0))
            if supply < 1:
                print(f"FAIL: Invalid erc1155_supply ({supply}) at seq={seq}")
                return 1

        if editions_by_seq and seq in editions_by_seq:
            ed = editions_by_seq[seq]
            if str(ed.get("receipt_cid", "")) != str(rec.get("receipt_cid", "")):
                print(f"FAIL: ERC-1155 edition receipt_cid mismatch at seq={seq}")
                return 1
            if str(ed.get("merkle_root_keccak256", "")).lower() != str(rec.get("merkle_root_keccak256", "")).lower():
                print(f"FAIL: ERC-1155 edition root mismatch at seq={seq}")
                return 1

        prev_rec = rec

    subrepo_count = 0
    if SUBREPOS_PATH.exists():
        pinned = json.loads(SUBREPOS_PATH.read_text(encoding="utf-8"))
        for name, expected in pinned.items():
            sub_dir = REPO / name
            if not (sub_dir / ".git").exists():
                print(f"FAIL: Nested repo missing .git -> {name}")
                return 1
            cur_head = subprocess.check_output(
                ["git", "-C", str(sub_dir), "rev-parse", "HEAD"], text=True
            ).strip()
            cur_dirty = bool(
                subprocess.check_output(
                    ["git", "-C", str(sub_dir), "status", "--porcelain"], text=True
                ).strip()
            )
            exp_head = str(expected.get("head", "")).strip()
            exp_dirty = bool(expected.get("dirty", False))
            if cur_head != exp_head:
                print(f"FAIL: Subrepo {name} HEAD drifted -> got {cur_head}, expected {exp_head}")
                return 1
            if cur_dirty != exp_dirty:
                print(f"FAIL: Subrepo {name} dirty state changed -> got {cur_dirty}, expected {exp_dirty}")
                return 1
            subrepo_count += 1

    print(
        f"PASS: Root={EXPECTED_ROOT[:14]}... | CID={EXPECTED_CID} | "
        f"Artifacts={verified}/{len(artifacts)} verified | Merkle={merkle_status} | "
        f"Chain records={len(chain_records)} | Subrepos={subrepo_count} pinned | "
        f"ARC_WINDOW={DEFAULT_ARC_WINDOW_SEC}s"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
