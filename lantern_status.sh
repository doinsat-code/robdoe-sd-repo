#!/data/data/com.termux/files/usr/bin/sh
set -eu

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKUP_DIR="/sdcard/trinity-backups"

python3 "$REPO_DIR/verify_trinity.py"

LATEST_BUNDLE="$(ls -1t "$BACKUP_DIR"/trinity-witness-*.bundle 2>/dev/null | head -n 1 || true)"
if [ -n "$LATEST_BUNDLE" ]; then
  git -C "$REPO_DIR" bundle verify "$LATEST_BUNDLE"
  if [ -f "$LATEST_BUNDLE.sha256" ]; then
    (cd "$BACKUP_DIR" && sha256sum -c "$(basename "$LATEST_BUNDLE.sha256")")
  fi
else
  echo "WARN: No timestamped bundle found in $BACKUP_DIR"
fi

echo "HEAD: $(git -C "$REPO_DIR" rev-parse --short HEAD) | TAGS: $(git -C "$REPO_DIR" tag --points-at HEAD | tr '\n' ' ')"
