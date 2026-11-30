from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent
LEDGER_PATH = REPO / "git_witness_ledger.jsonl"
CHAIN_PATH = REPO / "trinity_chain.jsonl"
BACKUP_DIR = Path("/sdcard/trinity-backups")


def run_git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True).strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def latest_bundle_info() -> dict | None:
    if not BACKUP_DIR.exists():
        return None
    bundles = sorted(
        BACKUP_DIR.glob("trinity-witness-*.bundle"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not bundles:
        return None
    b = bundles[0]
    sidecar = Path(f"{b}.sha256")
    recorded_sha = None
    if sidecar.exists():
        parts = sidecar.read_text(encoding="utf-8").strip().split()
        if parts:
            recorded_sha = parts[0].lower()
    actual_sha = sha256_file(b).lower()
    return {
        "bundle_file": str(b),
        "bundle_bytes": b.stat().st_size,
        "bundle_sha256": actual_sha,
        "sidecar_sha256": recorded_sha,
        "sidecar_match": (recorded_sha == actual_sha) if recorded_sha else False,
    }


def latest_chain_seq() -> dict | None:
    if not CHAIN_PATH.exists():
        return None
    lines = [ln for ln in CHAIN_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return None
    return json.loads(lines[-1])


def record_witness() -> int:
    head_commit = run_git("rev-parse", "HEAD")
    head_tree = run_git("rev-parse", "HEAD^{tree}")
    tags = [t for t in run_git("tag", "--points-at", "HEAD").splitlines() if t.strip()]
    dirty = bool(run_git("status", "--porcelain"))
    chain_tail = latest_chain_seq() or {}
    bundle = latest_bundle_info()

    entry = {
        "protocol": "TRINITY_GIT_EXTERNAL_WITNESS_V1",
        "recorded_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "domain": "aiagency101.xyo",
        "git_head": head_commit,
        "git_tree": head_tree,
        "head_tags": tags,
        "working_tree_dirty": dirty,
        "chain_seq": chain_tail.get("seq"),
        "chain_receipt_cid": chain_tail.get("receipt_cid"),
        "chain_arc_label": chain_tail.get("arc_label"),
        "bundle": bundle,
    }

    with LEDGER_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, separators=(",", ":")) + "\n")

    print(f"GIT_WITNESS_RECORDED head={head_commit[:7]} seq={chain_tail.get('seq')} tags={tags}")
    return 0


def verify_ledger() -> int:
    if not LEDGER_PATH.exists():
        print("FAIL: git_witness_ledger.jsonl missing")
        return 1
    lines = [ln for ln in LEDGER_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        print("FAIL: git_witness_ledger.jsonl empty")
        return 1

    last = json.loads(lines[-1])
    current_head = run_git("rev-parse", "HEAD")
    bundle = last.get("bundle") or {}
    b_path = Path(bundle.get("bundle_file", ""))

    if not b_path.exists():
        print(f"FAIL: Witnessed bundle missing -> {b_path}")
        return 1

    actual_sha = sha256_file(b_path).lower()
    expected_sha = str(bundle.get("bundle_sha256", "")).lower()
    if actual_sha != expected_sha:
        print(f"FAIL: Bundle SHA-256 mismatch -> {actual_sha} != {expected_sha}")
        return 1

    v = subprocess.run(
        ["git", "-C", str(REPO), "bundle", "verify", str(b_path)],
        capture_output=True,
        text=True,
    )
    if v.returncode != 0:
        print("FAIL: git bundle verify failed")
        return 1

    print(
        f"GIT_WITNESS_OK entries={len(lines)} witnessed_head={last.get('git_head', '')[:7]} "
        f"current_head={current_head[:7]} bundle_sha256=match"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Record or verify Git as an external witness.")
    parser.add_argument("--verify", action="store_true", help="Verify latest Git witness entry and bundle")
    args = parser.parse_args()
    return verify_ledger() if args.verify else record_witness()


if __name__ == "__main__":
    sys.exit(main())
