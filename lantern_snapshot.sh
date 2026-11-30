#!/data/data/com.termux/files/usr/bin/sh
set -eu

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKUP_DIR="/sdcard/trinity-backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BUNDLE_PATH="$BACKUP_DIR/trinity-witness-$STAMP.bundle"
LATEST_BUNDLE="/sdcard/trinity-witness-erc1155.bundle"

mkdir -p "$BACKUP_DIR"
python3 "$REPO_DIR/verify_trinity.py"

git -C "$REPO_DIR" bundle create "$BUNDLE_PATH" --all
git -C "$REPO_DIR" bundle verify "$BUNDLE_PATH"
cp "$BUNDLE_PATH" "$LATEST_BUNDLE"
sha256sum "$BUNDLE_PATH" > "$BUNDLE_PATH.sha256"

echo "SNAPSHOT_OK: $BUNDLE_PATH"
cat "$BUNDLE_PATH.sha256"
