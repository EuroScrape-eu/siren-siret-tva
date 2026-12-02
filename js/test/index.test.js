'use strict';

// Run: node --test test/index.test.js (Node.js 18 or later)

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const sst = require('../index.js');

const KEYS = ['kind', 'valid', 'reason', 'normalized', 'siren', 'siret', 'vat'];
const CLI = path.join(__dirname, '..', 'cli.js');

/** Independent Luhn check, written differently from the module's. */
function textbookLuhn(digits) {
  let checksum = 0;
  let double = false;
  for (const char of digits.split('').reverse()) {
    let n = Number(char);
    if (double) {
      n *= 2;
      n = Math.floor(n / 10) + (n % 10);
    }
    checksum += n;
    double = !double;
  }
  return checksum % 10 === 0;
}

function complete(prefix) {
  for (const digit of '0123456789') {
    if (textbookLuhn(prefix + digit)) {
      return prefix + digit;
    }
  }
  throw new Error('no check digit');
}

function key(siren) {
  return String((12 + 3 * (Number(siren) % 97)) % 97).padStart(2, '0');
}

/** Small seeded generator (mulberry32), so failures can be replayed. */
function seeded(seed) {
  let state = seed >>> 0;
  return (n) => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return Math.floor((((t ^ (t >>> 14)) >>> 0) / 4294967296) * n);
  };
}

function pad(number, width) {
  return String(number).padStart(width, '0');
}

test('clean removes separators', () => {
  for (const text of [
    '542 051 180',
    '542.051.180',
    '542-051-180',
    '542_051_180',
    '542\u00a0051\u00a0180',
    '542\u202f051\u202f180',
    '\t542051180\r\n',
    '\ufeff542051180',
    ' 542 . 051 - 180 _ ',
  ]) {
    assert.equal(sst.clean(text), '542051180', JSON.stringify(text));
  }
});

test('clean upper-cases ASCII letters only', () => {
  assert.equal(sst.clean('fr 59 542 051 180'), 'FR59542051180');
  assert.equal(sst.clean('Fr1a542051180'), 'FR1A542051180');
  assert.equal(sst.clean('\u00df'), '\u00df');
  assert.equal(sst.clean('\u0131'), '\u0131');
});

test('other characters stay', () => {
  for (const text of ['542\u200b051180', '542\u0085051180', '542/051/180', '542,051,180']) {
    assert.equal(sst.clean(text), text);
    assert.equal(sst.check(text).reason, 'invalid_format', JSON.stringify(text));
  }
  assert.equal(sst.isSiren('\uff15' + '42051180'), false);
  assert.equal(sst.isSiren('\u0665' + '42051180'), false);
});

test('clean accepts non-negative integers', () => {
  assert.equal(sst.clean(542051180), '542051180');
  assert.equal(sst.clean(BigInt(542051180)), '542051180');
  assert.equal(sst.clean(0), '0');
  assert.equal(sst.clean(2 ** 60), '1152921504606846976');
  assert.equal(sst.isSiren(542051180), true);
});

test('clean rejects other values', () => {
  for (const value of [null, undefined, 1.5, NaN, Infinity, true, false, [542051180], {}, Symbol('x')]) {
    assert.throws(() => sst.clean(value), TypeError, String(value));
  }
  assert.throws(() => sst.clean(-1), RangeError);
  assert.throws(() => sst.clean(BigInt(-1)), RangeError);
});

test('valid SIREN', () => {
  for (const [siren, vat] of [
    ['542051180', 'FR59542051180'],
    ['552081317', 'FR03552081317'],
    ['356000000', 'FR39356000000'],
  ]) {
    assert.equal(sst.isSiren(siren), true);
    assert.equal(sst.vatNumber(siren), vat);
    assert.deepEqual(sst.check(siren), {
      kind: 'siren',
      valid: true,
      reason: 'ok',
      normalized: siren,
      siren,
      siret: null,
      vat,
    });
  }
});

test('invalid SIREN', () => {
  assert.equal(sst.isSiren('542051181'), false);
  assert.deepEqual(sst.check('542051181'), {
    kind: 'siren',
    valid: false,
    reason: 'invalid_siren',
    normalized: '542051181',
    siren: null,
    siret: null,
    vat: null,
  });
});

test('wrong lengths', () => {
  for (const text of ['', '54205118', '5420511800', '5420511800006', '542051180000660']) {
    const result = sst.check(text);
    assert.equal(result.kind, null, text);
    assert.equal(result.reason, 'invalid_format', text);
    assert.equal(sst.isSiren(text), false);
    assert.equal(sst.isSiret(text), false);
  }
});

test('random SIREN and single-digit errors', () => {
  const random = seeded(20261202);
  for (let i = 0; i < 2000; i += 1) {
    const siren = complete(pad(random(1e8), 8));
    assert.equal(sst.isSiren(siren), true, siren);
    assert.equal(sst.vatNumber(siren), 'FR' + key(siren) + siren);
    const position = random(9);
    const wrong = String((Number(siren[position]) + 1 + random(9)) % 10);
    const mutated = siren.slice(0, position) + wrong + siren.slice(position + 1);
    assert.equal(sst.isSiren(mutated), false, mutated);
  }
});

test('the VAT key is zero-padded', () => {
  let number = 100000000;
  while (!(number % 97 === 93 && textbookLuhn(String(number)))) {
    number += 1;
  }
  assert.equal(sst.vatNumber(String(number)), 'FR00' + number);
});

test('valid SIRET', () => {
  assert.deepEqual(sst.check('542 051 180 00066'), {
    kind: 'siret',
    valid: true,
    reason: 'ok',
    normalized: '54205118000066',
    siren: '542051180',
    siret: '54205118000066',
    vat: 'FR59542051180',
  });
  assert.equal(sst.isSiret('54205118000066'), true);
  assert.equal(sst.vatNumber('54205118000066'), 'FR59542051180');
});

test('SIRET with a wrong check digit', () => {
  const result = sst.check('54205118000067');
  assert.equal(result.valid, false);
  assert.equal(result.reason, 'invalid_siret');
  assert.equal(result.siren, '542051180');
  assert.equal(result.vat, 'FR59542051180');
  assert.equal(result.siret, null);
  assert.equal(sst.isSiret('54205118000067'), false);
});

test('SIRET with a wrong SIREN part', () => {
  const result = sst.check('54205118100066');
  assert.equal(result.reason, 'invalid_siren');
  assert.equal(result.siren, null);
  assert.equal(result.vat, null);
});

test('La Poste establishments', () => {
  for (const siret of ['35600000049639', '35600000052798', '35600000067814', '35600000066793', '35600000000001']) {
    assert.equal(sst.isSiret(siret), true, siret);
  }
  assert.equal(textbookLuhn('35600000049639'), false);
  assert.equal(sst.isSiret('35600000000002'), false);
  assert.equal(sst.isSiret('35600000049638'), false);
});

test('La Poste head office follows the usual rule', () => {
  assert.equal(textbookLuhn('35600000000048'), true);
  assert.notEqual('35600000000048'.split('').reduce((a, c) => a + Number(c), 0) % 5, 0);
  assert.equal(sst.isSiret('35600000000048'), true);
});

test('random SIRET and single-digit errors', () => {
  const random = seeded(14);
  for (let i = 0; i < 2000; i += 1) {
    const siren = complete(pad(random(1e8), 8));
    if (siren === '356000000') {
      continue;
    }
    const siret = complete(siren + pad(random(1e4), 4));
    assert.equal(sst.isSiret(siret), true, siret);
    const position = 9 + random(5);
    const wrong = String((Number(siret[position]) + 1 + random(9)) % 10);
    const mutated = siret.slice(0, position) + wrong + siret.slice(position + 1);
    assert.equal(sst.check(mutated).reason, 'invalid_siret', mutated);
  }
});

test('valid VAT numbers', () => {
  for (const text of ['FR59542051180', 'fr59542051180', 'FR 59 542 051 180', 'FR-59-542.051.180']) {
    assert.equal(sst.isVat(text), true, text);
    assert.equal(sst.vatNumber(text), 'FR59542051180');
  }
  assert.deepEqual(sst.check('FR59542051180'), {
    kind: 'vat',
    valid: true,
    reason: 'ok',
    normalized: 'FR59542051180',
    siren: '542051180',
    siret: null,
    vat: 'FR59542051180',
  });
});

test('VAT key mismatch gives the right number', () => {
  const result = sst.check('FR58542051180');
  assert.equal(result.valid, false);
  assert.equal(result.reason, 'vat_key_mismatch');
  assert.equal(result.siren, '542051180');
  assert.equal(result.vat, 'FR59542051180');
  assert.equal(sst.isVat('FR58542051180'), false);
});

test('VAT number with a bad SIREN', () => {
  const result = sst.check('FR59542051181');
  assert.equal(result.reason, 'invalid_siren');
  assert.equal(result.siren, null);
  assert.equal(result.vat, null);
});

test('Monaco VAT numbers', () => {
  const result = sst.check('FR53000004605');
  assert.equal(result.valid, true);
  assert.equal(result.siren, null);
  assert.equal(result.vat, 'FR53000004605');
  const mismatch = sst.check('FR54000004605');
  assert.equal(mismatch.reason, 'vat_key_mismatch');
  assert.equal(mismatch.siren, null);
  assert.equal(mismatch.vat, 'FR53000004605');
});

test('VAT key with a letter', () => {
  for (const text of ['FR1A542051180', 'FRAB542051180', 'FRZ9542051180']) {
    const result = sst.check(text);
    assert.equal(result.kind, 'vat');
    assert.equal(result.valid, null);
    assert.equal(result.reason, 'vat_key_unverifiable');
    assert.equal(result.siren, null);
    assert.equal(result.vat, null);
    assert.equal(sst.isVat(text), null);
  }
});

test('not VAT numbers', () => {
  for (const text of ['542051180', 'DE123456789', 'FR5954205118', 'FR595420511800', 'FR!9542051180']) {
    assert.equal(sst.isVat(text), false, text);
  }
});

test('every wrong key is caught', () => {
  for (const digits of ['542051180', '000004605']) {
    const right = key(digits);
    for (let k = 0; k < 100; k += 1) {
      const text = 'FR' + pad(k, 2) + digits;
      const result = sst.check(text);
      if (pad(k, 2) === right) {
        assert.equal(result.valid, true, text);
      } else {
        assert.equal(result.reason, 'vat_key_mismatch', text);
      }
    }
  }
});

test('result keys come in a fixed order', () => {
  for (const value of ['542051180', '54205118000066', 'FR59542051180', 'FR1A542051180', 'x', null]) {
    assert.deepEqual(Object.keys(sst.check(value)), KEYS);
  }
});

test('check never throws for a bad input', () => {
  for (const value of [null, undefined, 1.5, -1, true, {}, [], '', '\ud800', '\u{1d7d3}'.repeat(9), Symbol('x')]) {
    const result = sst.check(value);
    assert.equal(result.valid, false);
    assert.equal(result.reason, 'invalid_format');
  }
  for (const value of [null, 1.5, -1, true]) {
    assert.equal(sst.check(value).normalized, null);
  }
});

test('vatNumber errors carry the reason', () => {
  for (const [value, reason] of [
    ['542051181', 'invalid_siren'],
    ['54205118000067', 'invalid_siret'],
    ['FR58542051180', 'vat_key_mismatch'],
    ['FR1A542051180', 'vat_key_unverifiable'],
    ['hello', 'invalid_format'],
    [null, 'invalid_format'],
  ]) {
    assert.throws(
      () => sst.vatNumber(value),
      (error) =>
        error instanceof sst.InvalidNumberError &&
        error instanceof Error &&
        error.name === 'InvalidNumberError' &&
        error.reason === reason &&
        error.message.length > 0,
    );
  }
  assert.equal(sst.vatNumber('FR53000004605'), 'FR53000004605');
  assert.equal(sst.vatNumber(542051180), 'FR59542051180');
});

test('exports', () => {
  assert.equal(sst.version, '0.1.0');
  assert.equal(sst.version, require('../package.json').version);
  for (const name of ['InvalidNumberError', 'clean', 'isSiren', 'isSiret', 'isVat', 'vatNumber', 'check']) {
    assert.equal(typeof sst[name], 'function', name);
  }
});

function runCli(args, input) {
  return spawnSync(process.execPath, [CLI, ...args], { input, encoding: 'utf8' });
}

test('command line: arguments', () => {
  const done = runCli(['542051180', '54205118000066', 'FR59542051180'], '');
  assert.equal(done.status, 0, done.stderr);
  const lines = done.stdout.trim().split('\n').map((line) => JSON.parse(line));
  assert.equal(lines.length, 3);
  assert.deepEqual(Object.keys(lines[0]), ['input', ...KEYS]);
  assert.equal(lines[1].vat, 'FR59542051180');
});

test('command line: exit status', () => {
  assert.equal(runCli(['542051180', '542051181'], '').status, 1);
  assert.equal(runCli(['FR1A542051180'], '').status, 1);
  const done = runCli(['542051181'], '');
  assert.equal(JSON.parse(done.stdout).reason, 'invalid_siren');
});

test('command line: help and version', () => {
  const version = runCli(['--version'], '');
  assert.equal(version.status, 0);
  assert.equal(version.stdout.trim(), '0.1.0');
  const help = runCli(['-h'], '');
  assert.equal(help.status, 0);
  assert.match(help.stdout, /usage:/);
});

test('command line: numbers on stdin', () => {
  const done = runCli([], '542051180\r\n\n  \n\u00a0\nFR59542051180\n');
  assert.equal(done.status, 0, done.stderr);
  const inputs = done.stdout.trim().split('\n').map((line) => JSON.parse(line).input);
  assert.deepEqual(inputs, ['542051180', 'FR59542051180']);
});

test('command line: empty stdin is a usage error', () => {
  const done = runCli([], '\n \n');
  assert.equal(done.status, 2);
  assert.match(done.stderr, /usage:/);
  assert.equal(done.stdout, '');
});
