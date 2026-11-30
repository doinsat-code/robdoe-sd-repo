#!/data/data/com.termux/files/usr/bin/bash
set -u

INTERVAL="${1:-300}"
GUARD_DIR="$HOME/robdoerootauthority/guard"
BASELINE_FILE="$GUARD_DIR/baseline.sha256"
GUARD_LOG="$GUARD_DIR/device_guard.log"
DAG_SAVE="$HOME/tig/symPyTeNeT/dag_save.sh"
WATCH_FILES=(
  "$HOME/tig/symPyTeNeT/witness.py"
  "$HOME/tig/symPyTeNeT/wireless_scrape.py"
  "$HOME/tig/symPyTeNeT/watch_scrape.sh"
  "$HOME/tig/symPyTeNeT/save_state.sh"
  "$HOME/tig/symPyTeNeT/dag_save.sh"
  "$HOME/tig/symPyTeNeT/.markov_transition_state.json"
  "/storage/3149-12F3/Robdoe_Sovereign_Archive/robdoe_archive_manifest.sha256"
  "/storage/3149-12F3/Robdoe_Sovereign_Archive/cache/solidity-files-cache.json"
)

mkdir -p "$GUARD_DIR"
termux-wake-lock 2>/dev/null || true

capture_snapshot() {
  {
    echo "=== INTERFACES ==="
    ip -o addr show 2>/dev/null || true
    echo "=== ROUTES ==="
    ip route show 2>/dev/null || true
    echo "=== TCP SOCKETS ==="
    cat /proc/net/tcp /proc/net/tcp6 2>/dev/null || true
    echo "=== TERMUX PROCS ==="
    ps -ef 2>/dev/null || true
  } | sha256sum | awk '{print $1}'
}

hash_watched_files() {
  for f in "${WATCH_FILES[@]}"; do
    if [ -f "$f" ]; then
      sha256sum "$f"
    else
      echo "MISSING  $f"
    fi
  done
}

current_files_hash="$(hash_watched_files | sha256sum | awk '{print $1}')"
current_net_hash="$(capture_snapshot)"

if [ ! -f "$BASELINE_FILE" ]; then
  {
    echo "NET_HASH=$current_net_hash"
    echo "FILES_HASH=$current_files_hash"
  } > "$BASELINE_FILE"
  echo ">>> Groove shield armed: baseline locked in at $BASELINE_FILE <<<" | tee -a "$GUARD_LOG"
fi

echo ">>> Groove shield cruising every ${INTERVAL}s — auto-DAG enabled <<<" | tee -a "$GUARD_LOG"

while true; do
  ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  prev_net="$(awk -F= '/^NET_HASH=/{print $2}' "$BASELINE_FILE")"
  prev_files="$(awk -F= '/^FILES_HASH=/{print $2}' "$BASELINE_FILE")"

  now_net="$(capture_snapshot)"
  now_files="$(hash_watched_files | sha256sum | awk '{print $1}')"

  alerts=""
  [ "$now_net" != "$prev_net" ] && alerts="${alerts} [NET/SOCKET SHIFT]"
  [ "$now_files" != "$prev_files" ] && alerts="${alerts} [CORE/ARCHIVE SHIFT]"

  if [ -z "$alerts" ]; then
    echo "[$ts] ~*~ All quiet on the deck — shield solid, next sweep in ${INTERVAL}s ~*~" | tee -a "$GUARD_LOG"
  else
    echo "[$ts] ! Heads up —${alerts} ! (net=${now_net:0:12} files=${now_files:0:12})" | tee -a "$GUARD_LOG"
    {
      echo "NET_HASH=$now_net"
      echo "FILES_HASH=$now_files"
    } > "$BASELINE_FILE"
    if [ -x "$DAG_SAVE" ]; then
      "$DAG_SAVE" >> "$GUARD_LOG" 2>&1 || true
    fi
  fi

  sleep "$INTERVAL"
done
