from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from keccak_util import compute_leaf_keccak
from merkle_proof import build_proof

REPO = Path(__file__).resolve().parent
CHAIN_PATH = REPO / "trinity_chain.jsonl"
RECEIPT_PATH = REPO / "trinity_receipt.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ERC-1155 mint & Merkle proof payload from witness chain.")
    parser.add_argument("--seq", type=int, default=3, help="Sequence / ERC-1155 tokenId to prepare")
    parser.add_argument("--recipient", default="0x0000000000000000000000000000000000000000", help="Recipient ETH address")
    parser.add_argument("--artifact", default="RobdoeDeepSeekN-V3/inference/configs/config_16B.json", help="Artifact path for proof")
    args = parser.parse_args()

    records = [
        json.loads(line)
        for line in CHAIN_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rec = next((r for r in records if int(r["seq"]) == args.seq), None)
    if rec is None:
        print(f"FAIL: seq={args.seq} not found in trinity_chain.jsonl")
        return 1

    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
    artifacts = receipt.get("artifacts", {})
    meta = artifacts.get(args.artifact)
    if not meta:
        print(f"FAIL: artifact {args.artifact} not found in trinity_receipt.json")
        return 1

    all_leaves = [str(m["leaf_keccak256"]).lower() for m in artifacts.values()]
    leaf = compute_leaf_keccak(args.artifact, int(meta["bytes"]), str(meta["sha256"])).lower()
    steps = build_proof(all_leaves, leaf)

    payload = {
        "domain_anchor": "aiagency101.xyo",
        "erc721_token_id": receipt["domain"]["token_id_uint256"],
        "mint_call": {
            "function": "mintWitnessEdition(address,uint256,uint256,bytes32,string,string,uint64)",
            "recipient": args.recipient,
            "tokenId": int(rec["seq"]),
            "amount": int(rec.get("erc1155_supply", 1)),
            "merkleRoot": rec["merkle_root_keccak256"],
            "receiptCid": rec.get("receipt_cid", ""),
            "arcLabel": rec.get("arc_label", ""),
            "timestampUnix": int(rec.get("timestamp_unix", 0)),
        },
        "proof_call": {
            "function": "verifyOrderedInclusion(uint256,bytes32,bytes32[],bool[])",
            "tokenId": int(rec["seq"]),
            "leaf": leaf,
            "siblings": [s["hash"] for s in steps],
            "isRightSibling": [s["position"] == "right" for s in steps],
        },
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
