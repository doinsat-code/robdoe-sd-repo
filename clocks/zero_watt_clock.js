const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const CRYSTAL_HZ = 32768;
const DIVIDER = 32768; // 1.000 Hz tick
const INTERVAL_MS = Math.round(1000 / (CRYSTAL_HZ / DIVIDER));
const WATTS = process.env.WATTS || '0.00W';
const ZERO_WATT_MODE = WATTS === '0.00W';
const TOTAL_TICKS = Number(process.env.TICKS || 60);
const LOG_FILE = process.env.ZERO_WATT_LOG || path.join(process.env.HOME || '.', 'zero_watt_clock.jsonl');
const SEAL_FILE = LOG_FILE.replace(/\.jsonl$/, '.seal.json');

fs.writeFileSync(LOG_FILE, '');

const startNs = process.hrtime.bigint();
let tick = 0;
let root = '0x' + crypto.createHash('sha3-256').update(`0W:${CRYSTAL_HZ}:${DIVIDER}:${WATTS}`).digest('hex');
let timer = null;

function writeSeal(reason) {
  const elapsedMs = Number(process.hrtime.bigint() - startNs) / 1e6;
  const logSha256 = fs.existsSync(LOG_FILE)
    ? crypto.createHash('sha256').update(fs.readFileSync(LOG_FILE)).digest('hex')
    : null;

  const seal = {
    script: 'zero_watt_clock.js',
    status: reason,
    watts: WATTS,
    zeroWattMode: ZERO_WATT_MODE,
    ticksCompleted: tick,
    ticksTarget: TOTAL_TICKS,
    crystalHz: CRYSTAL_HZ,
    divider: DIVIDER,
    elapsedMs: Number(elapsedMs.toFixed(2)),
    logFile: LOG_FILE,
    logSha256,
    finalRootSha3_256: root,
    sealedAt: new Date().toISOString()
  };

  fs.writeFileSync(SEAL_FILE, JSON.stringify(seal, null, 2) + '\n');
  console.log(`\n[0W_CLOCK ${reason}] ticks=${tick}/${TOTAL_TICKS} watts=${WATTS} root=${root.slice(0, 18)} seal=${SEAL_FILE}`);
}

function step() {
  if (tick >= TOTAL_TICKS) {
    writeSeal('COMPLETE');
    return;
  }

  const driftMs = Number(((Number(process.hrtime.bigint() - startNs) / 1e6) - ((tick + 1) * INTERVAL_MS)).toFixed(2));
  const payload = `${tick + 1}:${CRYSTAL_HZ}:${WATTS}:drift=${driftMs}:${root}`;
  root = '0x' + crypto.createHash('sha3-256').update(payload).digest('hex');

  const row = {
    tick: tick + 1,
    watts: WATTS,
    zeroWattMode: ZERO_WATT_MODE,
    crystalHz: CRYSTAL_HZ,
    divider: DIVIDER,
    driftMs,
    rootSha3_256: root,
    ts: new Date().toISOString()
  };

  fs.appendFileSync(LOG_FILE, JSON.stringify(row) + '\n');
  process.stdout.write(`\r[0W TICK ${String(tick + 1).padStart(2, '0')}/${TOTAL_TICKS}] watts=${WATTS} drift=${driftMs >= 0 ? '+' : ''}${driftMs}ms root=${root.slice(0, 16)}`);

  tick++;
  timer = setTimeout(step, INTERVAL_MS);
}

for (const sig of ['SIGINT', 'SIGTERM']) {
  process.on(sig, () => {
    if (timer) clearTimeout(timer);
    writeSeal(sig);
    process.exit(0);
  });
}

step();
