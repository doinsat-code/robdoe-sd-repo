from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from keccak_util import keccak256_hex

REPO = Path(__file__).resolve().parent
RECEIPT_PATH = REPO / "trinity_receipt.json"
CHAIN_PATH = REPO / "trinity_chain.jsonl"
EDITIONS_PATH = REPO / "erc1155_editions.json"
SUBREPOS_PATH = REPO / "subrepo_heads.json"
ARC_WINDOW_SEC = 129600


def compute_manifest_digest() -> str:
    h = hashlib.sha256()
    for p in [RECEIPT_PATH, CHAIN_PATH, SUBREPOS_PATH, EDITIONS_PATH]:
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

    gate = subprocess.run([sys.executable, str(REPO / "verify_trinity.py")], cwd=REPO)
    if gate.returncode != 0:
        print("ABORT: verify_trinity.py failed; refusing to append witness record.")
        return 1

    records = [
        json.loads(line)
        for line in CHAIN_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    last = records[-1]
    next_seq = int(last["seq"]) + 1
    prev_cid = str(last["receipt_cid"])
    ts = int(datetime.now(timezone.utc).timestamp())
    arc_epoch = ts // ARC_WINDOW_SEC
    arc_label = f"SHA129600arc-E{arc_epoch}"
    arc_digest = keccak256_hex(f"{next_seq}|{scope}|{next_cid}|{arc_epoch}".encode("utf-8"))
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
        "arc_window_sec": ARC_WINDOW_SEC,
        "arc_epoch": arc_epoch,
        "arc_label": arc_label,
        "arc_keccak256": arc_digest,
        "control_plane_sha256": state_digest,
    }

    with CHAIN_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(new_record) + "\n")

    editions_data = json.loads(EDITIONS_PATH.read_text(encoding="utf-8"))
    editions_data["editions"].append(
        {
            "token_id": str(next_seq),
            "seq": next_seq,
            "scope": scope,
            "supply": supply,
            "merkle_root_keccak256": last["merkle_root_keccak256"],
            "receipt_cid": next_cid,
            "prev_cid": prev_cid,
            "arc_window_sec": ARC_WINDOW_SEC,
            "arc_epoch": arc_epoch,
            "arc_label": arc_label,
            "arc_keccak256": arc_digest,
            "control_plane_sha256": state_digest,
            "timestamp_unix": ts,
        }
    )
    EDITIONS_PATH.write_text(json.dumps(editions_data, indent=2) + "\n", encoding="utf-8")

    print(
        f"APPENDED seq={next_seq} | token_id={next_seq} | supply={supply} | "
        f"{arc_label} | prev_cid={prev_cid}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
