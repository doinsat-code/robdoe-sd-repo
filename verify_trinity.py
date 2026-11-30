import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
RECEIPT_PATH = REPO / "trinity_receipt.json"
CHAIN_PATH = REPO / "trinity_chain.jsonl"
SUBREPOS_PATH = REPO / "subrepo_heads.json"

EXPECTED_ROOT = "0x73ed2ab125eb4a9a2b6223fee67cc3f4e2b5f7691b763622bb78d377770ef0fe"
EXPECTED_CID = "QmZHHzMhY9iqjHLTkRbAVbUHAC4cjsbzZC2Y5g9oL7hP1v"
EXPECTED_TOKEN_ID = "23265368770215002797535824755483335265611191279016202908190967489528951110311"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def main() -> int:
    if not RECEIPT_PATH.exists() or not CHAIN_PATH.exists():
        print("FAIL: Missing trinity_receipt.json or trinity_chain.jsonl")
        return 1

    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
    root_val = str(receipt.get("merkle_root_keccak256", "")).lower()
    if root_val != EXPECTED_ROOT.lower():
        print(f"FAIL: Receipt root mismatch -> got {root_val}, expected {EXPECTED_ROOT}")
        return 1

    domain = receipt.get("domain", {})
    token_id = str(domain.get("token_id_uint256", ""))
    if token_id != EXPECTED_TOKEN_ID:
        print(f"FAIL: Domain token ID mismatch -> got {token_id}")
        return 1

    artifacts = receipt.get("artifacts", {})
    declared_count = receipt.get("artifact_count")
    if declared_count is not None and int(declared_count) != len(artifacts):
        print(f"FAIL: artifact_count ({declared_count}) != artifacts dict length ({len(artifacts)})")
        return 1

    verified = 0
    for rel_path, meta in artifacts.items():
        target = (REPO / rel_path).resolve()
        if not target.is_file():
            print(f"FAIL: Missing artifact file -> {rel_path}")
            return 1

        expected_sha = str(meta.get("sha256", "")).lower()
        actual_sha = sha256_file(target)
        if actual_sha != expected_sha:
            print(f"FAIL: SHA-256 mismatch on {rel_path} -> expected {expected_sha}, got {actual_sha}")
            return 1

        expected_bytes = meta.get("bytes")
        if expected_bytes is not None:
            actual_bytes = target.stat().st_size
            if actual_bytes != int(expected_bytes):
                print(f"FAIL: Size mismatch on {rel_path} -> expected {expected_bytes}, got {actual_bytes}")
                return 1

        verified += 1

    chain_records = []
    with CHAIN_PATH.open("r", encoding="utf-8") as f:
        for idx, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line:
                continue
            rec = json.loads(line)
            chain_records.append((idx, rec))

    if not chain_records:
        print("FAIL: trinity_chain.jsonl is empty")
        return 1

    _, first_rec = chain_records[0]
    first_cid = str(first_rec.get("receipt_cid", ""))
    first_root = str(first_rec.get("merkle_root_keccak256", "")).lower()
    if first_cid != EXPECTED_CID:
        print(f"FAIL: Chain[0] receipt_cid mismatch -> got {first_cid}, expected {EXPECTED_CID}")
        return 1
    if first_root != EXPECTED_ROOT.lower():
        print(f"FAIL: Chain[0] merkle_root_keccak256 mismatch -> got {first_root}")
        return 1

    subrepo_count = 0
    if SUBREPOS_PATH.exists():
        pinned = json.loads(SUBREPOS_PATH.read_text(encoding="utf-8"))
        for name, expected in pinned.items():
            sub_dir = REPO / name
            if not (sub_dir / ".git").exists():
                print(f"FAIL: Nested repo missing .git -> {name}")
                return 1
            cur_head = subprocess.check_output(
                ["git", "-C", str(sub_dir), "rev-parse", "HEAD"], text=True
            ).strip()
            cur_dirty = bool(
                subprocess.check_output(
                    ["git", "-C", str(sub_dir), "status", "--porcelain"], text=True
                ).strip()
            )
            exp_head = str(expected.get("head", "")).strip()
            exp_dirty = bool(expected.get("dirty", False))
            if cur_head != exp_head:
                print(f"FAIL: Subrepo {name} HEAD drifted -> got {cur_head}, expected {exp_head}")
                return 1
            if cur_dirty != exp_dirty:
                print(f"FAIL: Subrepo {name} dirty state changed -> got {cur_dirty}, expected {exp_dirty}")
                return 1
            subrepo_count += 1

    print(
        f"PASS: Root={EXPECTED_ROOT[:14]}... | CID={EXPECTED_CID} | "
        f"Artifacts={verified}/{len(artifacts)} verified | Chain records={len(chain_records)} | "
        f"Subrepos={subrepo_count} pinned"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
