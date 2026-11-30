#!/usr/bin/env python3
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

REPO = Path.home() / "robdoe-sd-repo"
CHAIN_FILE = REPO / "trinity_chain.jsonl"
RECEIPT_FILE = REPO / "trinity_receipt.json"
DOMAIN = "aiagency101.xyo"
LANTERN_HOST = "robdoe.com"

def keccak256(data: bytes) -> bytes:
    rate = 136
    state = [0] * 25
    rc = [
        0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
        0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
        0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
        0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
        0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
        0x8000000080008081, 0x0000000000008080, 0x0000000080000001, 0x8000000080008008,
    ]
    rot = [
        [0, 36, 3, 41, 18], [1, 44, 10, 45, 2],
        [62, 6, 43, 15, 61], [28, 55, 25, 21, 56],
        [27, 20, 39, 8, 14],
    ]
    mask = (1 << 64) - 1
    rol64 = lambda v, n: ((v << n) & mask) | (v >> (64 - n))
    padded = bytearray(data) + b"\x01"
    while len(padded) % rate != (rate - 1):
        padded.append(0x00)
    padded.append(0x80)
    for offset in range(0, len(padded), rate):
        block = padded[offset:offset + rate]
        for i in range(17):
            state[i] ^= int.from_bytes(block[i * 8:(i + 1) * 8], "little")
        for rnd in range(24):
            c = [state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20] for x in range(5)]
            d = [c[(x + 4) % 5] ^ rol64(c[(x + 1) % 5], 1) for x in range(5)]
            for i in range(25):
                state[i] ^= d[i % 5]
            b = [0] * 25
            for y in range(5):
                for x in range(5):
                    b[((2 * x + 3 * y) % 5) * 5 + x] = rol64(state[y * 5 + x], rot[y][x])
            for y in range(5):
                row = y * 5
                for x in range(5):
                    state[row + x] = b[row + x] ^ ((~b[row + ((x + 1) % 5)]) & b[row + ((x + 2) % 5)])
            state[0] ^= rc[rnd]
    return b"".join(state[i].to_bytes(8, "little") for i in range(4))

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()

def run(cmd, timeout=10):
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return res.stdout.strip().splitlines()[-1] if res.returncode == 0 and res.stdout.strip() else ""
    except Exception:
        return ""

def capture_sensor_pulse():
    raw = run(["termux-sensor", "-s", "Accelerometer", "-n", "1"], timeout=5)
    if raw:
        try:
            return {"source": "termux-sensor:Accelerometer", "reading": json.loads(raw)}
        except Exception:
            return {"source": "termux-sensor:raw", "reading": raw[:256]}
    return {"source": "clock_monotonic_ns", "reading": time.monotonic_ns()}

def merkle_root(leaves_hex):
    if not leaves_hex:
        return "0x" + ("0" * 64)
    level = [bytes.fromhex(h.removeprefix("0x")) for h in sorted(leaves_hex)]
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        level = [keccak256(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return "0x" + level[0].hex()

def main():
    os.chdir(REPO)
    ts = int(time.time())
    domain_digest = keccak256(DOMAIN.encode("utf-8"))
    domain_hex = "0x" + domain_digest.hex()
    token_id = str(int.from_bytes(domain_digest, "big"))

    prev_cid = "GENESIS"
    seq = 1
    if CHAIN_FILE.exists():
        lines = [l.strip() for l in CHAIN_FILE.read_text().splitlines() if l.strip()]
        if lines:
            last = json.loads(lines[-1])
            prev_cid = last.get("receipt_cid", "GENESIS")
            seq = int(last.get("seq", 0)) + 1

    targets = []
    for ext in ("*.json", "*.jsonl", "*.wav"):
        targets.extend(REPO.rglob(ext))

    artifacts = {}
    leaves = []
    for p in sorted(set(targets)):
        if ".git" in p.parts or p.name in ("trinity_receipt.json", "trinity_chain.jsonl") or not p.is_file():
            continue
        rel = str(p.relative_to(REPO))
        size = p.stat().st_size
        s_hex = sha256_file(p)
        leaf_k = "0x" + keccak256(f"{rel}:{size}:{s_hex}".encode("utf-8")).hex()
        artifacts[rel] = {"bytes": size, "sha256": s_hex, "leaf_keccak256": leaf_k}
        leaves.append(leaf_k)
        print(f"Hashed {rel} ({size} bytes)")

    root_hash = merkle_root(leaves)
    pulse = capture_sensor_pulse()

    receipt = {
        "protocol": "TRINITY_WITNESS_V1",
        "seq": seq,
        "timestamp_unix": ts,
        "prev_cid": prev_cid,
        "domain": {
            "name": DOMAIN,
            "registry": "unstoppable_domains",
            "standard": "ERC-721",
            "edition": "1-of-1",
            "keccak256": domain_hex,
            "token_id_uint256": token_id,
            "lantern_host": LANTERN_HOST,
        },
        "physical_pulse": pulse,
        "artifact_count": len(artifacts),
        "merkle_root_keccak256": root_hash,
        "artifacts": artifacts,
    }

    RECEIPT_FILE.write_text(json.dumps(receipt, indent=2) + "\n")
    receipt_cid = run(["ipfs", "add", "-Q", "--fast-provide-root=false", str(RECEIPT_FILE)]) or "IPFS_OFFLINE"

    chain_entry = {
        "seq": seq,
        "timestamp_unix": ts,
        "prev_cid": prev_cid,
        "receipt_cid": receipt_cid,
        "merkle_root_keccak256": root_hash,
        "domain_token_id": token_id,
    }
    with CHAIN_FILE.open("a") as f:
        f.write(json.dumps(chain_entry) + "\n")

    chain_cid = run(["ipfs", "add", "-Q", "--fast-provide-root=false", str(CHAIN_FILE)]) or "IPFS_OFFLINE"
    repo_cid = run(["ipfs", "add", "-r", "--ignore=.git", "-Q", "--fast-provide-root=false", "."], timeout=25) or "IPFS_OFFLINE"

    print("\n================ TRINITY WITNESS SEAL ================")
    print(f"Sequence:         #{seq} (prev: {prev_cid})")
    print(f"Domain:           {DOMAIN} (1-of-1 ERC-721)")
    print(f"Token ID uint256: {token_id}")
    print(f"Artifacts Sealed: {len(artifacts)}")
    print(f"Merkle Root:      {root_hash}")
    print(f"Receipt CID:      {receipt_cid}")
    print(f"Chain Ledger CID: {chain_cid}")
    print(f"Repo Root CID:    {repo_cid}")
    print(f"DNSLink Target:   dnslink=/ipfs/{receipt_cid}")
    print("======================================================\n")

if __name__ == "__main__":
    main()
