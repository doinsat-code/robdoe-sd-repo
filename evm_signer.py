from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from keccak_util import keccak256 as _trinity_keccak256

DEFAULT_EVM_KEY = Path.home() / ".ssh" / "trinity_evm_secp256k1.pem"


def evm_keccak256(data: bytes) -> bytes:
    try:
        from Crypto.Hash import keccak

        h = keccak.new(digest_bits=256)
        h.update(data)
        return h.digest()
    except ImportError:
        return _trinity_keccak256(data)


def ensure_evm_key(key_path: Path = DEFAULT_EVM_KEY) -> Path:
    key_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not key_path.exists():
        subprocess.run(
            ["openssl", "ecparam", "-name", "secp256k1", "-genkey", "-noout", "-out", str(key_path)],
            check=True,
        )
        key_path.chmod(0o600)
    return key_path


def get_evm_address(key_path: Path = DEFAULT_EVM_KEY) -> str:
    der = subprocess.check_output(
        ["openssl", "ec", "-in", str(key_path), "-pubout", "-conv_form", "uncompressed", "-outform", "DER"],
    )
    # Uncompressed secp256k1 public key in DER ends with 0x04 + 32-byte X + 32-byte Y (65 bytes)
    idx = der.rfind(b"\x04")
    if idx == -1 or len(der) - idx < 65:
        raise RuntimeError("Failed to extract uncompressed secp256k1 public key")
    xy = der[idx + 1 : idx + 65]
    addr_hex = evm_keccak256(xy)[-20:].hex()
    return "0x" + addr_hex


def parse_der_ecdsa_rs(der_sig: bytes) -> tuple[str, str]:
    # DER SEQUENCE { INTEGER r, INTEGER s }
    if len(der_sig) < 8 or der_sig[0] != 0x30:
        raise RuntimeError("Invalid DER signature")
    pos = 2
    if der_sig[1] & 0x80:
        pos += der_sig[1] & 0x7F

    def read_int(p: int) -> tuple[int, int]:
        if p + 2 > len(der_sig) or der_sig[p] != 0x02:
            raise RuntimeError("Expected INTEGER tag in DER signature")
        ln = der_sig[p + 1]
        val_bytes = der_sig[p + 2 : p + 2 + ln]
        return int.from_bytes(val_bytes, "big"), p + 2 + ln

    r, pos = read_int(pos)
    s, _ = read_int(pos)
    return f"0x{r:064x}", f"0x{s:064x}"


def sign_digest_hex(digest_hex: str, key_path: Path = DEFAULT_EVM_KEY) -> dict[str, str]:
    clean = digest_hex.lower().removeprefix("0x")
    digest_bytes = bytes.fromhex(clean)
    if len(digest_bytes) != 32:
        raise ValueError("Digest must be 32 bytes")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        dgst_file = tmp_path / "digest.bin"
        sig_der = tmp_path / "sig.der"
        dgst_file.write_bytes(digest_bytes)

        subprocess.run(
            ["openssl", "pkeyutl", "-sign", "-inkey", str(key_path), "-in", str(dgst_file), "-out", str(sig_der)],
            check=True,
        )
        r_hex, s_hex = parse_der_ecdsa_rs(sig_der.read_bytes())

    return {
        "scheme": "secp256k1-ecdsa-raw-digest",
        "signer_address": get_evm_address(key_path),
        "digest_hex": "0x" + clean,
        "r": r_hex,
        "s": s_hex,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Derive EVM address or sign a 32-byte digest with secp256k1.")
    parser.add_argument("--digest", help="32-byte hex digest to sign")
    parser.add_argument("--key", default=str(DEFAULT_EVM_KEY), help="Path to secp256k1 PEM key")
    args = parser.parse_args()

    kp = ensure_evm_key(Path(args.key))
    addr = get_evm_address(kp)
    if not args.digest:
        print(json.dumps({"evm_address": addr, "key_path": str(kp)}, indent=2))
        return 0

    print(json.dumps(sign_digest_hex(args.digest, kp), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
