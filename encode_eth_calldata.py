from __future__ import annotations

import json
import subprocess
import sys

from keccak_util import keccak256 as _trinity_keccak256


def evm_keccak256(data: bytes) -> bytes:
    try:
        from Crypto.Hash import keccak

        h = keccak.new(digest_bits=256)
        h.update(data)
        return h.digest()
    except ImportError:
        return _trinity_keccak256(data)


def selector(sig: str) -> bytes:
    return evm_keccak256(sig.encode("utf-8"))[:4]


def pad_uint(val: int) -> bytes:
    return int(val).to_bytes(32, "big")


def pad_bool(val: bool) -> bytes:
    return (1 if val else 0).to_bytes(32, "big")


def pad_address(addr: str) -> bytes:
    clean = addr.lower().removeprefix("0x")
    return bytes.fromhex(clean.rjust(64, "0"))


def pad_bytes32(h: str) -> bytes:
    clean = h.lower().removeprefix("0x")
    return bytes.fromhex(clean.rjust(64, "0"))


def encode_bytes(data: bytes) -> bytes:
    length = pad_uint(len(data))
    rem = len(data) % 32
    padded = data + (b"\x00" * ((32 - rem) % 32))
    return length + padded


def encode_mint(m: dict) -> str:
    sel = selector("mintWitnessEdition(address,uint256,uint256,bytes32,string,string,uint64)")
    cid_bytes = encode_bytes(m["receiptCid"].encode("utf-8"))
    arc_bytes = encode_bytes(m["arcLabel"].encode("utf-8"))
    base_offset = 7 * 32
    arc_offset = base_offset + len(cid_bytes)

    head = (
        pad_address(m["recipient"])
        + pad_uint(m["tokenId"])
        + pad_uint(m["amount"])
        + pad_bytes32(m["merkleRoot"])
        + pad_uint(base_offset)
        + pad_uint(arc_offset)
        + pad_uint(m["timestampUnix"])
    )
    return "0x" + (sel + head + cid_bytes + arc_bytes).hex()


def encode_verify_inclusion(p: dict) -> str:
    sel = selector("verifyOrderedInclusion(uint256,bytes32,bytes32[],bool[])")
    siblings = p["siblings"]
    flags = p["isRightSibling"]

    # 4 static slots: tokenId, leaf, offset(siblings), offset(isRightSibling)
    sib_offset = 4 * 32
    sib_encoded = pad_uint(len(siblings)) + b"".join(pad_bytes32(s) for s in siblings)
    flags_offset = sib_offset + len(sib_encoded)
    flags_encoded = pad_uint(len(flags)) + b"".join(pad_bool(bool(b)) for b in flags)

    head = (
        pad_uint(p["tokenId"])
        + pad_bytes32(p["leaf"])
        + pad_uint(sib_offset)
        + pad_uint(flags_offset)
    )
    return "0x" + (sel + head + sib_encoded + flags_encoded).hex()


def main() -> int:
    seq = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    recipient = sys.argv[2] if len(sys.argv) > 2 else "0x0000000000000000000000000000000000000000"
    raw = subprocess.check_output(
        [sys.executable, "build_eth_payload.py", "--seq", str(seq), "--recipient", recipient],
        text=True,
    )
    data = json.loads(raw)
    print("mintWitnessEdition calldata:")
    print(encode_mint(data["mint_call"]))
    print("\nverifyOrderedInclusion calldata:")
    print(encode_verify_inclusion(data["proof_call"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
