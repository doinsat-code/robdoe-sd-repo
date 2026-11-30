#!/data/data/com.termux/files/usr/bin/bash
set -u

DAG_ROOT="$HOME/robdoerootauthority/dag"
OBJECTS_DIR="$DAG_ROOT/objects"
HEAD_FILE="$DAG_ROOT/HEAD"
LOG_FILE="$DAG_ROOT/dag_save.log"
LEDGER_DIR="$HOME/src-ledger"

mkdir -p "$OBJECTS_DIR"

INPUT_FILES=(
  "$HOME/tig/symPyTeNeT/.markov_transition_state.json"
  "$HOME/tig/symPyTeNeT/.merkle_counter_state.json"
  "$HOME/tig/symPyTeNeT/MERKLE_TREE_ROOT_PROOF.md"
  "$HOME/tig/symPyTeNeT/witness.py"
  "$HOME/tig/symPyTeNeT/wireless_scrape.py"
  "$HOME/tig/symPyTeNeT/watch_scrape.sh"
  "$HOME/tig/symPyTeNeT/device_guard.sh"
  "$HOME/tig/symPyTeNeT/save_state.sh"
  "$HOME/tig/symPyTeNeT/dag_save.sh"
  "/storage/3149-12F3/Robdoe_Sovereign_Archive/robdoe_archive_manifest.sha256"
  "$HOME/robdoerootauthority/dag/MASTER_PROOF.txt"
  "/storage/3149-12F3/Robdoe_Sovereign_Archive/cache/solidity-files-cache.json"
)

parent_hash="GENESIS"
[ -f "$HEAD_FILE" ] && parent_hash="$(cat "$HEAD_FILE")"

ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
tmp_node="$(mktemp)"

{
  echo "type=merkle-dag-node"
  echo "timestamp=$ts"
  echo "parent=$parent_hash"
  for repo in bbolt boxo merkletree; do
    if [ -d "$LEDGER_DIR/$repo/.git" ]; then
      rev="$(git -C "$LEDGER_DIR/$repo" rev-parse HEAD 2>/dev/null || echo unknown)"
      echo "ledger-ref $repo $rev"
    fi
  done
  echo "---"
  for f in "${INPUT_FILES[@]}"; do
    if [ -f "$f" ]; then
      blob_hash="$(sha256sum "$f" | awk '{print $1}')"
      blob_path="$OBJECTS_DIR/$blob_hash"
      [ -f "$blob_path" ] || cp -p "$f" "$blob_path"
      echo "link $blob_hash $f"
    fi
  done
} > "$tmp_node"

node_hash="$(sha256sum "$tmp_node" | awk '{print $1}')"
node_path="$OBJECTS_DIR/$node_hash"
mv "$tmp_node" "$node_path"
printf '%s\n' "$node_hash" > "$HEAD_FILE"

echo "[$ts] >>> Groove DAG locked: node $node_hash (parent ${parent_hash:0:12}) <<<" | tee -a "$LOG_FILE"
