#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

SD_DIR="/storage/3149-12F3/Robdoe_Sovereign_Archive/clocks"
PAIRS=(
  "$HOME/def_clock.jsonl:$HOME/def_clock.seal.json"
  "$HOME/zero_watt_clock.jsonl:$HOME/zero_watt_clock.seal.json"
)

for pair in "${PAIRS[@]}"; do
  jsonl="${pair%%:*}"
  seal="${pair##*:}"

  if [ ! -f "$jsonl" ] || [ ! -f "$seal" ]; then
    echo "SKIP -> missing $jsonl or $seal"
    continue
  fi

  actual_sha256=$(sha256sum "$jsonl" | awk '{print $1}')
  expected_sha256=$(node -e "const fs=require('fs'); const s=JSON.parse(fs.readFileSync(process.argv[1],'utf8')); console.log(s.logSha256 || '');" "$seal")

  if [ "$actual_sha256" = "$expected_sha256" ]; then
    echo "OK   -> $jsonl matches seal logSha256 ($actual_sha256)"
  else
    echo "FAIL -> $jsonl SHA-256 mismatch (actual=$actual_sha256 expected=$expected_sha256)"
    exit 1
  fi

  node -e '
    const fs = require("fs");
    const lines = fs.readFileSync(process.argv[1], "utf8").trim().split("\n").filter(Boolean);
    const seal = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
    const last = JSON.parse(lines[lines.length - 1]);
    if (lines.length !== seal.ticksCompleted) {
      console.error(`FAIL -> line count ${lines.length} != ticksCompleted ${seal.ticksCompleted}`);
      process.exit(1);
    }
    if (last.rootSha3_256 !== seal.finalRootSha3_256) {
      console.error(`FAIL -> final root mismatch (${last.rootSha3_256} != ${seal.finalRootSha3_256})`);
      process.exit(1);
    }
    console.log(`OK   -> ${lines.length} ticks verified, root=${last.rootSha3_256.slice(0, 18)}`);
  ' "$jsonl" "$seal"

  base=$(basename "$jsonl")
  base_seal=$(basename "$seal")
  if [ -d "$SD_DIR" ] && [ -f "$SD_DIR/$base" ]; then
    local_h=$(sha256sum "$jsonl" | awk '{print $1}')
    sd_h=$(sha256sum "$SD_DIR/$base" | awk '{print $1}')
    if [ "$local_h" = "$sd_h" ]; then
      echo "OK   -> SD mirror matches $base"
    else
      echo "DRIFT -> SD mirror differs for $base (local=$local_h sd=$sd_h)"
    fi
  fi
  if [ -d "$SD_DIR" ] && [ -f "$SD_DIR/$base_seal" ]; then
    l_seal=$(sha256sum "$seal" | awk '{print $1}')
    s_seal=$(sha256sum "$SD_DIR/$base_seal" | awk '{print $1}')
    [ "$l_seal" = "$s_seal" ] && echo "OK   -> SD mirror matches $base_seal" || echo "DRIFT -> SD mirror differs for $base_seal"
  fi
done
