'use strict';

// Smoke test for every Node.js version the package supports (12 and later).
// It does not need the node:test runner. Run: node test/smoke.js

const assert = require('assert').strict;
const path = require('path');
const { spawnSync } = require('child_process');
const sst = require('../index.js');

assert.equal(sst.isSiren('542 051 180'), true);
assert.equal(sst.isSiren('542051181'), false);
assert.equal(sst.isSiret('54205118000066'), true);
assert.equal(sst.isSiret('35600000049639'), true);
assert.equal(sst.isVat('FR59542051180'), true);
assert.equal(sst.isVat('FR58542051180'), false);
assert.equal(sst.isVat('FR1A542051180'), null);
assert.equal(sst.vatNumber(542051180), 'FR59542051180');
assert.equal(sst.vatNumber(BigInt(542051180)), 'FR59542051180');
assert.equal(sst.check('FR53000004605').valid, true);
assert.equal(sst.check(null).reason, 'invalid_format');
assert.throws(() => sst.vatNumber('542051181'), sst.InvalidNumberError);

const cli = path.join(__dirname, '..', 'cli.js');
const done = spawnSync(process.execPath, [cli], { input: '542051180\r\nFR59542051180\n', encoding: 'utf8' });
assert.equal(done.status, 0, done.stderr);
assert.equal(done.stdout.trim().split('\n').length, 2);
assert.equal(spawnSync(process.execPath, [cli, '542051181'], { encoding: 'utf8' }).status, 1);

console.log('smoke ok on Node.js ' + process.version);
