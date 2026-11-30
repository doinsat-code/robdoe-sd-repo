from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent
DIST_DIR = REPO / "lantern_dist"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    receipt = json.loads((REPO / "trinity_receipt.json").read_text(encoding="utf-8"))
    chain = [
        json.loads(line)
        for line in (REPO / "trinity_chain.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    editions = json.loads((REPO / "erc1155_editions.json").read_text(encoding="utf-8"))
    subrepos = json.loads((REPO / "subrepo_heads.json").read_text(encoding="utf-8"))
    sigs = json.loads((REPO / "witness_signatures.json").read_text(encoding="utf-8")) if (REPO / "witness_signatures.json").exists() else {}

    DIST_DIR.mkdir(parents=True, exist_ok=True)

    summary = {
        "protocol": "TRINITY_WITNESS_LANTERN_EXPORT_V1",
        "exported_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "identity": {
            "domain": "aiagency101.xyo",
            "erc721_token_id": receipt.get("domain", {}).get("token_id_uint256"),
            "lantern_host": "robdoe.com",
        },
        "genesis": {
            "merkle_root_keccak256": receipt.get("merkle_root_keccak256"),
            "receipt_cid": chain[0].get("receipt_cid") if chain else None,
            "artifact_count": receipt.get("artifact_count"),
        },
        "chain_length": len(chain),
        "latest_sequence": chain[-1] if chain else None,
        "erc1155_editions_count": len(editions.get("editions", [])),
        "pinned_subrepos": {k: v.get("head") for k, v in subrepos.items()},
        "signed_sequences": sorted(sigs.get("signatures", {}).keys(), key=int),
    }

    (DIST_DIR / "lantern_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    (DIST_DIR / "trinity_chain.jsonl").write_text((REPO / "trinity_chain.jsonl").read_text(encoding="utf-8"))
    (DIST_DIR / "erc1155_editions.json").write_text(json.dumps(editions, indent=2) + "\n", encoding="utf-8")
    if sigs:
        (DIST_DIR / "witness_signatures.json").write_text(json.dumps(sigs, indent=2) + "\n", encoding="utf-8")

    files_manifest = {}
    for p in sorted(DIST_DIR.iterdir()):
        if p.is_file() and p.name != "export_manifest.json":
            files_manifest[p.name] = {"bytes": p.stat().st_size, "sha256": sha256_bytes(p.read_bytes())}

    (DIST_DIR / "export_manifest.json").write_text(
        json.dumps({"files": files_manifest}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"EXPORTED {len(files_manifest)} files to {DIST_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
