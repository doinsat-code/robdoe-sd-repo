import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent
RECEIPT_PATH = REPO / "trinity_receipt.json"
CHAIN_PATH = REPO / "trinity_chain.jsonl"
EDITIONS_PATH = REPO / "erc1155_editions.json"
SUBREPOS_PATH = REPO / "subrepo_heads.json"


def compute_manifest_digest() -> str:
    h = hashlib.sha256()
    for p in [RECEIPT_PATH, CHAIN_PATH, SUBREPOS_PATH]:
        if p.exists():
            h.update(p.name.encode("utf-8"))
            h.update(p.read_bytes())
    return "0x" + h.hexdigest()


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python3 append_witness.py <scope_or_subrepo> <next_receipt_cid> [supply]")
        return 1

    scope = sys.argv[1]
    next_cid = sys.argv[2]
    supply = int(sys.argv[3]) if len(sys.argv) > 3 else 1

    # Gate 1: Run existing verifier first
    res = subprocess.run([sys.executable, str(REPO / "verify_trinity.py")], cwd=REPO)
    if res.returncode != 0:
        print("ABORT: verify_trinity.py failed; refusing to append witness record.")
        return 1

    records = []
    with CHAIN_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))

    last = records[-1]
    next_seq = int(last["seq"]) + 1
    prev_cid = last["receipt_cid"]
    ts = int(datetime.now(timezone.utc).timestamp())
    state_digest = compute_manifest_digest()

    new_record = {
        "seq": next_seq,
        "timestamp_unix": ts,
        "prev_cid": prev_cid,
        "receipt_cid": next_cid,
        "merkle_root_keccak256": last["merkle_root_keccak256"],
        "domain_token_id": last["domain_token_id"],
        "erc1155_token_id": str(next_seq),
        "erc1155_supply": supply,
        "scope": scope,
        "control_plane_sha256": state_digest,
    }

    with CHAIN_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(new_record) + "\n")

    editions_data = json.loads(EDITIONS_PATH.read_text(encoding="utf-8"))
    editions_data["editions"].append({
        "token_id": str(next_seq),
        "seq": next_seq,
        "scope": scope,
        "supply": supply,
        "merkle_root_keccak256": last["merkle_root_keccak256"],
        "receipt_cid": next_cid,
        "prev_cid": prev_cid,
        "control_plane_sha256": state_digest,
        "timestamp_unix": ts,
    })
    EDITIONS_PATH.write_text(json.dumps(editions_data, indent=2) + "\n", encoding="utf-8")

    print(f"APPENDED seq={next_seq} | erc1155_token_id={next_seq} | supply={supply} | prev_cid={prev_cid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
