from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from keccak_util import compute_leaf_keccak, keccak256, merkle_root

REPO = Path(__file__).resolve().parent
RECEIPT_PATH = REPO / "trinity_receipt.json"


def build_proof(leaves_hex: list[str], target_leaf: str) -> list[dict[str, str]]:
    norm_target = target_leaf.lower()
    level = sorted(h.lower() for h in leaves_hex)
    if norm_target not in level:
        raise ValueError("Target leaf not present in leaf set")

    idx = level.index(norm_target)
    proof: list[dict[str, str]] = []

    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        is_left = (idx % 2 == 0)
        sibling_idx = idx + 1 if is_left else idx - 1
        proof.append({
            "position": "right" if is_left else "left",
            "hash": level[sibling_idx],
        })
        nxt: list[str] = []
        for i in range(0, len(level), 2):
            a = bytes.fromhex(level[i].removeprefix("0x"))
            b = bytes.fromhex(level[i + 1].removeprefix("0x"))
            nxt.append("0x" + keccak256(a + b).hex())
        level = nxt
        idx //= 2

    return proof


def verify_proof(leaf_hex: str, proof: list[dict[str, str]], expected_root: str) -> bool:
    cur = bytes.fromhex(leaf_hex.lower().removeprefix("0x"))
    for step in proof:
        sib = bytes.fromhex(step["hash"].lower().removeprefix("0x"))
        if step["position"] == "right":
            cur = keccak256(cur + sib)
        elif step["position"] == "left":
            cur = keccak256(sib + cur)
        else:
            return False
    return ("0x" + cur.hex()).lower() == expected_root.lower()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or verify a Trinity Merkle inclusion proof.")
    parser.add_argument("artifact_rel_path", help="Relative artifact path inside ~/robdoe-sd-repo")
    parser.add_argument("--out", help="Optional JSON file path to write the proof")
    args = parser.parse_args()

    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
    artifacts = receipt.get("artifacts", {})
    if args.artifact_rel_path not in artifacts:
        print(f"FAIL: Artifact not found in receipt -> {args.artifact_rel_path}")
        return 1

    all_leaves = [str(meta["leaf_keccak256"]).lower() for meta in artifacts.values()]
    expected_root = str(receipt["merkle_root_keccak256"]).lower()
    recomputed = merkle_root(all_leaves).lower()
    if recomputed != expected_root:
        print(f"FAIL: Receipt root mismatch -> {recomputed} != {expected_root}")
        return 1

    target_file = (REPO / args.artifact_rel_path).resolve()
    import hashlib
    h = hashlib.sha256()
    with target_file.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    actual_sha = h.hexdigest()
    actual_size = target_file.stat().st_size
    leaf = compute_leaf_keccak(args.artifact_rel_path, actual_size, actual_sha).lower()

    proof = build_proof(all_leaves, leaf)
    valid = verify_proof(leaf, proof, expected_root)

    payload = {
        "protocol": "TRINITY_MERKLE_PROOF_V1",
        "artifact": args.artifact_rel_path,
        "bytes": actual_size,
        "sha256": actual_sha,
        "leaf_keccak256": leaf,
        "merkle_root_keccak256": expected_root,
        "proof_steps": len(proof),
        "proof": proof,
        "verified": valid,
    }

    if args.out:
        Path(args.out).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(payload, indent=2))
    return 0 if valid else 1


if __name__ == "__main__":
    sys.exit(main())
