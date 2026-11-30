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

DEFAULT_ERC721_TOKEN_ID = (
    "23265368770215002797535824755483335265611191279016202908190967489528951110311"
)
ZERO_ADDR = "0x0000000000000000000000000000000000000000"


def canonical_sha256(obj: dict) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate a signed Wealth Oracle attestation with ERC-20, ERC-721, and ERC-1155 references."
    )
    parser.add_argument("--seq", type=int, default=3, help="Witness sequence number / ERC-1155 tokenId")
    parser.add_argument("--currency", default="USD", help="Valuation currency code (e.g. USD, AUD, EUR)")
    parser.add_argument("--liquid-reserves", type=float, default=0.0, help="Liquid cash / treasury reserves")
    parser.add_argument("--invested-assets", type=float, default=0.0, help="Invested / equity / tokenised assets")
    parser.add_argument("--liabilities", type=float, default=0.0, help="Total debt / liabilities")

    # Separate real-world spendable cash tracking
    parser.add_argument(
        "--actual-spendable-cash",
        type=float,
        default=0.0,
        help="Cleared, legally spendable cash separate from attested equity and model tiers",
    )
    parser.add_argument(
        "--spendable-cash-currency",
        default="",
        help="Currency code for actual spendable cash (defaults to --currency)",
    )
    parser.add_argument(
        "--spendable-cash-note",
        default="",
        help="Optional note on account/rail/settlement status (no secrets)",
    )

    # 96% / 4% model split
    parser.add_argument("--liquidity-matter-pct", type=float, default=96.0, help="Liquidity matter share (%)")
    parser.add_argument("--personal-me-pct", type=float, default=4.0, help="Personal (me) carve-out share (%)")

    # ERC-721 identity anchor
    parser.add_argument("--erc721-contract", default=ZERO_ADDR, help="ERC-721 domain/identity contract address")
    parser.add_argument("--erc721-token-id", default="", help="ERC-721 tokenId uint256 string")

    # ERC-1155 witness edition reference
    parser.add_argument("--erc1155-contract", default=ZERO_ADDR, help="TrinityWitnessEditions ERC-1155 address")
    parser.add_argument("--erc1155-token-id", type=int, default=0, help="ERC-1155 tokenId (defaults to --seq)")

    # ERC-20 equity & reserve reference
    parser.add_argument("--erc20-contract", default=ZERO_ADDR, help="ERC-20 equity/reserve token contract address")
    parser.add_argument("--erc20-symbol", default="RBD-EQ", help="ERC-20 equity token symbol")
    parser.add_argument("--erc20-decimals", type=int, default=18, help="ERC-20 token decimals")
    parser.add_argument(
        "--erc20-equity-units",
        type=float,
        default=None,
        help="Fungible ERC-20 equity balance (defaults to invested_assets)",
    )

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
    spendable_cash = round(args.actual_spendable_cash, 8)
    spendable_currency = (args.spendable_cash_currency or args.currency).upper()

    erc721_token_id = (
        args.erc721_token_id.strip()
        or str(receipt.get("domain", {}).get("token_id_uint256") or DEFAULT_ERC721_TOKEN_ID)
    )
    erc1155_token_id = args.erc1155_token_id if args.erc1155_token_id > 0 else int(rec["seq"])
    erc20_equity_units = (
        args.erc20_equity_units if args.erc20_equity_units is not None else args.invested_assets
    )

    oracle_body = {
        "protocol": "TRINITY_WEALTH_ORACLE_V2",
        "attested_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "actual_spendable_cash": {
            "amount": spendable_cash,
            "currency": spendable_currency,
            "separate_from_attested_equity": True,
            "note": args.spendable_cash_note,
        },
        "standards": {
            "erc721_identity": {
                "standard": "ERC-721",
                "domain": "aiagency101.xyo",
                "contract": args.erc721_contract,
                "token_id": erc721_token_id,
            },
            "erc1155_witness_edition": {
                "standard": "ERC-1155",
                "contract": args.erc1155_contract,
                "token_id": erc1155_token_id,
                "supply": int(rec.get("erc1155_supply", 1)),
                "merkle_root_keccak256": rec.get("merkle_root_keccak256"),
                "receipt_cid": rec.get("receipt_cid"),
                "arc_label": rec.get("arc_label"),
            },
            "erc20_equity": {
                "standard": "ERC-20",
                "contract": args.erc20_contract,
                "symbol": args.erc20_symbol,
                "decimals": args.erc20_decimals,
                "equity_balance": erc20_equity_units,
                "liquid_reserve_balance": args.liquid_reserves,
                "currency": args.currency.upper(),
            },
        },
        "witness_anchor": {
            "seq": int(rec["seq"]),
            "merkle_root_keccak256": rec.get("merkle_root_keccak256"),
            "receipt_cid": rec.get("receipt_cid"),
            "arc_label": rec.get("arc_label"),
        },
        "liquidity_split": {
            "liquidity_matter_pct": args.liquidity_matter_pct,
            "personal_me_pct": args.personal_me_pct,
            "liquidity_matter_value": round(net_worth * (args.liquidity_matter_pct / 100.0), 8),
            "personal_me_value": round(net_worth * (args.personal_me_pct / 100.0), 8),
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
    print(
        f"WEALTH_ORACLE_SIGNED seq={args.seq} net_worth={net_worth} {args.currency.upper()} "
        f"spendable_cash={spendable_cash} {spendable_currency} "
        f"erc20={args.erc20_symbol}:{erc20_equity_units} erc1155_id={erc1155_token_id} -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
