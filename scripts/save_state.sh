#!/data/data/com.termux/files/usr/bin/bash
set -u

BACKUP_ROOT="$HOME/robdoerootauthority/backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="$BACKUP_ROOT/snap-$STAMP"

mkdir -p "$DEST"

for f in \
  "$HOME/tig/symPyTeNeT/.markov_transition_state.json" \
  "$HOME/tig/symPyTeNeT/.merkle_counter_state.json" \
  "$HOME/tig/symPyTeNeT/MERKLE_TREE_ROOT_PROOF.md" \
  "$HOME/tig/symPyTeNeT/witness.py" \
  "$HOME/tig/symPyTeNeT/wireless_scrape.py" \
  "$HOME/tig/symPyTeNeT/watch_scrape.sh" \
  "$HOME/tig/symPyTeNeT/device_guard.sh"
do
  [ -f "$f" ] && cp -p "$f" "$DEST/"
done

sha256sum "$DEST"/* > "$DEST/SHA256SUMS"
echo ">>> Groove vault saved: locked snapshot at $DEST <<<"
