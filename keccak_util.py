from __future__ import annotations

from seal_trinity import keccak256 as _seal_keccak256
from seal_trinity import merkle_root as _seal_merkle_root


def keccak256(data: bytes) -> bytes:
    return _seal_keccak256(data)


def keccak256_hex(data: bytes) -> str:
    return "0x" + _seal_keccak256(data).hex()


def compute_leaf_keccak(rel_path: str, size: int, sha256_hex: str) -> str:
    return "0x" + _seal_keccak256(f"{rel_path}:{size}:{sha256_hex}".encode("utf-8")).hex()


def merkle_root(leaves_hex: list[str]) -> str:
    return _seal_merkle_root(leaves_hex)
