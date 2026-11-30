from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from evm_signer import ensure_evm_key, evm_keccak256, sign_digest_hex

REPO = Path(__file__).resolve().parent
CHAIN_PATH = REPO / "trinity_chain.jsonl"
RECEIPT_PATH = REPO / "trinity_receipt.json"
DIST_DIR = REPO / "lantern_dist"


def canonical_sha256(obj: dict) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a signed Wealth Oracle attestation tied to a witness sequence.")
    parser.add_argument("--seq", type=int, default=3, help="Witness sequence number to anchor against")
    parser.add_argument("--currency", default="USD", help="Valuation currency code (e.g. USD, AUD, EUR)")
    parser.add_argument("--liquid-reserves", type=float, default=0.0, help="Liquid cash / treasury reserves")
    parser.add_argument("--invested-assets", type=float, default=0.0, help="Invested / digital / tokenised assets")
    parser.add_argument("--liabilities", type=float, default=0.0, help="Total debt / liabilities")
    parser.add_argument("--out", help="Output JSON path (defaults to lantern_dist/wealth_oracle_seq<N>.json)")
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

    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8")) if RECEIPT_PATH.exists() else {}
    net_worth = round((args.liquid_reserves + args.invested_assets) - args.liabilities, 8)

    oracle_body = {
        "protocol": "TRINITY_WEALTH_ORACLE_V1",
        "attested_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity": {
            "domain": "aiagency101.xyo",
            "erc721_token_id": receipt.get("domain", {}).get("token_id_uint256"),
        },
        "witness_anchor": {
            "seq": int(rec["seq"]),
            "merkle_root_keccak256": rec.get("merkle_root_keccak256"),
            "receipt_cid": rec.get("receipt_cid"),
            "arc_label": rec.get("arc_label"),
        },
        "valuation": {
            "currency": args.currency.upper(),
            "liquid_reserves": args.liquid_reserves,
            "invested_assets": args.invested_assets,
            "liabilities": args.liabilities,
            "net_worth": net_worth,
        },
    }

    payload_sha256 = canonical_sha256(oracle_body)
    canonical_bytes = json.dumps(oracle_body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest_hex = "0x" + evm_keccak256(canonical_bytes).hex()
    evm_kp = ensure_evm_key()
    evm_sig = sign_digest_hex(digest_hex, evm_kp)

    full_doc = {
        **oracle_body,
        "payload_sha256": payload_sha256,
        "evm_secp256k1_attestation": evm_sig,
    }

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_path = Path(args.out) if args.out else (DIST_DIR / f"wealth_oracle_seq{args.seq}.json")
    out_path.write_text(json.dumps(full_doc, indent=2) + "\n", encoding="utf-8")
    print(f"WEALTH_ORACLE_SIGNED seq={args.seq} net_worth={net_worth} {args.currency.upper()} -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
