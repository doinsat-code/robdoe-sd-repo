const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const CRYSTAL_HZ = 32768;
const DIVIDER = 32768; // 1.000 Hz tick
const INTERVAL_MS = Math.round(1000 / (CRYSTAL_HZ / DIVIDER));
const TOTAL_TICKS = Number(process.env.TICKS || 60);
const LOG_FILE = process.env.DEF_CLOCK_LOG || path.join(process.env.HOME || '.', 'def_clock.jsonl');
const SEAL_FILE = LOG_FILE.replace(/\.jsonl$/, '.seal.json');

fs.writeFileSync(LOG_FILE, '');

const startNs = process.hrtime.bigint();
let tick = 0;
let chainHash = '0x' + crypto.createHash('sha3-256').update(`GENESIS:${CRYSTAL_HZ}:${DIVIDER}`).digest('hex');

function writeSeal(reason) {
  const elapsedMs = Number(process.hrtime.bigint() - startNs) / 1e6;
  const logBytes = fs.existsSync(LOG_FILE) ? fs.statSync(LOG_FILE).size : 0;
  const logSha256 = fs.existsSync(LOG_FILE)
    ? crypto.createHash('sha256').update(fs.readFileSync(LOG_FILE)).digest('hex')
    : null;

  const seal = {
    script: 'def_clock.js',
    status: reason,
    ticksCompleted: tick,
    ticksTarget: TOTAL_TICKS,
    crystalHz: CRYSTAL_HZ,
    divider: DIVIDER,
    elapsedMs: Number(elapsedMs.toFixed(2)),
    logFile: LOG_FILE,
    logBytes,
    logSha256,
    finalRootSha3_256: chainHash,
    sealedAt: new Date().toISOString()
  };

  fs.writeFileSync(SEAL_FILE, JSON.stringify(seal, null, 2) + '\n');
  console.log(`\n[DEF_CLOCK ${reason}] ticks=${tick}/${TOTAL_TICKS} elapsed=${elapsedMs.toFixed(1)}ms root=${chainHash.slice(0, 18)} seal=${SEAL_FILE}`);
}

let timer = null;

function stepTick() {
  if (tick >= TOTAL_TICKS) {
    writeSeal('COMPLETE');
    return;
  }

  const nowNs = process.hrtime.bigint();
  const actualElapsedMs = Number(nowNs - startNs) / 1e6;
  const expectedElapsedMs = (tick + 1) * INTERVAL_MS;
  const driftMs = Number((actualElapsedMs - expectedElapsedMs).toFixed(2));
  const phaseDeg = Number((((tick % 60) / 60) * 360).toFixed(2));

  const payload = `${tick + 1}:${CRYSTAL_HZ}/${DIVIDER}:deg=${phaseDeg}:drift=${driftMs}:prev=${chainHash}`;
  chainHash = '0x' + crypto.createHash('sha3-256').update(payload).digest('hex');

  const row = {
    tick: tick + 1,
    crystalHz: CRYSTAL_HZ,
    divider: DIVIDER,
    phaseDeg,
    driftMs,
    rootSha3_256: chainHash,
    ts: new Date().toISOString()
  };

  fs.appendFileSync(LOG_FILE, JSON.stringify(row) + '\n');
  process.stdout.write(`\r[TICK ${String(tick + 1).padStart(2, '0')}/${TOTAL_TICKS}] phase=${String(phaseDeg).padStart(6, ' ')}° drift=${driftMs >= 0 ? '+' : ''}${driftMs}ms root=${chainHash.slice(0, 16)}`);

  tick++;
  timer = setTimeout(stepTick, INTERVAL_MS);
}

for (const sig of ['SIGINT', 'SIGTERM']) {
  process.on(sig, () => {
    if (timer) clearTimeout(timer);
    writeSeal(sig);
    process.exit(0);
  });
}

stepTick();
