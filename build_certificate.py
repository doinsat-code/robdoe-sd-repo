from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from evm_signer import ensure_evm_key, evm_keccak256, sign_digest_hex
from keccak_util import compute_leaf_keccak, merkle_root
from merkle_proof import build_proof, verify_proof

REPO = Path(__file__).resolve().parent
CHAIN_PATH = REPO / "trinity_chain.jsonl"
RECEIPT_PATH = REPO / "trinity_receipt.json"
SIGS_PATH = REPO / "witness_signatures.json"
DIST_DIR = REPO / "lantern_dist"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a standalone cryptographic witness certificate.")
    parser.add_argument("--seq", type=int, default=3, help="Sequence number to certify")
    parser.add_argument("--artifact", default="RobdoeDeepSeekN-V3/inference/configs/config_16B.json", help="Artifact path")
    parser.add_argument("--out", help="Output path (defaults to lantern_dist/witness_certificate_seq<N>.json)")
    args = parser.parse_args()

    records = [
        json.loads(line)
        for line in CHAIN_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rec = next((r for r in records if int(r["seq"]) == args.seq), None)
    if rec is None:
        print(f"FAIL: seq={args.seq} not found")
        return 1

    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
    artifacts = receipt.get("artifacts", {})
    if args.artifact not in artifacts:
        print(f"FAIL: artifact not found -> {args.artifact}")
        return 1

    target_file = (REPO / args.artifact).resolve()
    h = hashlib.sha256()
    with target_file.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    actual_sha = h.hexdigest()
    actual_size = target_file.stat().st_size

    all_leaves = [str(m["leaf_keccak256"]).lower() for m in artifacts.values()]
    expected_root = str(receipt["merkle_root_keccak256"]).lower()
    if merkle_root(all_leaves).lower() != expected_root:
        print("FAIL: Merkle root mismatch")
        return 1

    leaf = compute_leaf_keccak(args.artifact, actual_size, actual_sha).lower()
    proof = build_proof(all_leaves, leaf)
    if not verify_proof(leaf, proof, expected_root):
        print("FAIL: Merkle inclusion proof failed self-check")
        return 1

    canonical_bytes = json.dumps(rec, sort_keys=True, separators=(",", ":")).encode("utf-8")
    evm_digest = "0x" + evm_keccak256(canonical_bytes).hex()
    evm_kp = ensure_evm_key()
    evm_sig = sign_digest_hex(evm_digest, evm_kp)

    sigs_data = json.loads(SIGS_PATH.read_text(encoding="utf-8")) if SIGS_PATH.exists() else {}
    ed25519_entry = sigs_data.get("signatures", {}).get(str(args.seq))

    cert = {
        "certificate_version": "TRINITY_WITNESS_CERT_V1",
        "identity": {
            "domain": "aiagency101.xyo",
            "erc721_token_id": receipt.get("domain", {}).get("token_id_uint256"),
            "lantern_host": "robdoe.com",
        },
        "witness_record": rec,
        "merkle_inclusion": {
            "artifact": args.artifact,
            "bytes": actual_size,
            "sha256": actual_sha,
            "leaf_keccak256": leaf,
            "merkle_root_keccak256": expected_root,
            "proof_steps": len(proof),
            "proof": proof,
            "verified": True,
        },
        "attestations": {
            "evm_secp256k1": evm_sig,
            "ed25519": {
                "public_key_pem": sigs_data.get("public_key_pem"),
                "signature": ed25519_entry,
            },
        },
    }

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_path = Path(args.out) if args.out else (DIST_DIR / f"witness_certificate_seq{args.seq}.json")
    out_path.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")
    print(f"CERTIFIED seq={args.seq} -> {out_path} (EVM signer: {evm_sig['signer_address']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
