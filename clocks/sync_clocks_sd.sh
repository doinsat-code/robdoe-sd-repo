#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

SD_DIR="/storage/3149-12F3/Robdoe_Sovereign_Archive/clocks"
FILES=("$HOME/def_clock.jsonl" "$HOME/def_clock.seal.json" "$HOME/zero_watt_clock.jsonl" "$HOME/zero_watt_clock.seal.json")

for f in "${FILES[@]}"; do
  if [ -f "$f" ]; then
    sha256sum "$f"
  fi
done

if [ -d "/storage/3149-12F3/Robdoe_Sovereign_Archive" ]; then
  mkdir -p "$SD_DIR"
  for f in "${FILES[@]}"; do
    if [ -f "$f" ]; then
      cp -f "$f" "$SD_DIR/"
    fi
  done
  echo "SYNCED -> $SD_DIR"
else
  echo "SD_UNMOUNTED -> skipped copy (local files and hashes intact)"
fi
