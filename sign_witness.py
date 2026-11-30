from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent
CHAIN_PATH = REPO / "trinity_chain.jsonl"
DEFAULT_KEY = Path.home() / ".ssh" / "trinity_witness_ed25519"
SIGS_PATH = REPO / "witness_signatures.json"


def canonical_message(rec: dict) -> bytes:
    fields = {
        "seq": rec.get("seq"),
        "timestamp_unix": rec.get("timestamp_unix"),
        "prev_cid": rec.get("prev_cid"),
        "receipt_cid": rec.get("receipt_cid"),
        "merkle_root_keccak256": rec.get("merkle_root_keccak256"),
        "domain_token_id": rec.get("domain_token_id"),
        "erc1155_token_id": rec.get("erc1155_token_id"),
        "erc1155_supply": rec.get("erc1155_supply"),
        "arc_label": rec.get("arc_label"),
        "arc_keccak256": rec.get("arc_keccak256"),
        "control_plane_sha256": rec.get("control_plane_sha256"),
    }
    return json.dumps(fields, sort_keys=True, separators=(",", ":")).encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Sign a Trinity Witness sequence record with Ed25519.")
    parser.add_argument("--seq", type=int, help="Sequence number to sign (defaults to latest)")
    parser.add_argument("--key", default=str(DEFAULT_KEY), help="Path to Ed25519 private key")
    args = parser.parse_args()

    records = [
        json.loads(line)
        for line in CHAIN_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records:
        print("FAIL: trinity_chain.jsonl is empty")
        return 1

    target_rec = records[-1] if args.seq is None else next((r for r in records if int(r["seq"]) == args.seq), None)
    if target_rec is None:
        print(f"FAIL: seq={args.seq} not found")
        return 1

    msg = canonical_message(target_rec)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        msg_file = tmp_path / "witness.msg"
        msg_file.write_bytes(msg)

        # Sign raw message via openssl pkeyutl
        sig_bin = tmp_path / "witness.sig"
        res = subprocess.run(
            ["openssl", "pkeyutl", "-sign", "-inkey", args.key, "-rawin", "-in", str(msg_file), "-out", str(sig_bin)],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            print("FAIL: openssl signing failed ->", res.stderr.strip())
            return 1

        pub_pem = subprocess.check_output(
            ["openssl", "pkey", "-in", args.key, "-pubout"], text=True
        ).strip()

        sig_b64 = base64.b64encode(sig_bin.read_bytes()).decode("ascii")

    store = {"domain": "aiagency101.xyo", "public_key_pem": pub_pem, "signatures": {}}
    if SIGS_PATH.exists():
        store = json.loads(SIGS_PATH.read_text(encoding="utf-8"))
        store["public_key_pem"] = pub_pem

    store["signatures"][str(target_rec["seq"])] = {
        "seq": target_rec["seq"],
        "receipt_cid": target_rec.get("receipt_cid"),
        "arc_label": target_rec.get("arc_label"),
        "signature_base64": sig_b64,
    }
    SIGS_PATH.write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
    print(f"SIGNED seq={target_rec['seq']} -> saved in {SIGS_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
