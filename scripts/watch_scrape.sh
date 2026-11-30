#!/data/data/com.termux/files/usr/bin/bash
set -u

URL="${1:-https://example.com}"
INTERVAL="${2:-300}"   # seconds between runs (default: 5 min)
LOG_DIR="$HOME/robdoerootauthority"
OUT_LOG="$LOG_DIR/wireless_scrape_watch.log"
STATUS_LOG="$LOG_DIR/watch_scrape_status.log"

mkdir -p "$LOG_DIR"
termux-wake-lock
echo ">>> Groove lock engaged: cruising on $URL every ${INTERVAL}s <<<" | tee -a "$STATUS_LOG"

while true; do
  ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  if python3 "$HOME/tig/symPyTeNeT/wireless_scrape.py" "$URL" >> "$OUT_LOG" 2>&1; then
    echo "[$ts] ~*~ Smooth sailin' on $URL — next spin in ${INTERVAL}s ~*~" | tee -a "$STATUS_LOG"
    sleep "$INTERVAL"
  else
    backoff="$((INTERVAL * 2))"
    echo "[$ts] ! Hit a bump on $URL — chill back off for ${backoff}s !" | tee -a "$STATUS_LOG"
    sleep "$backoff"
  fi
done
