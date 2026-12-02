#!/usr/bin/env node
'use strict';

const tty = require('tty');
const { version, check } = require('./index.js');

const USAGE = `usage: siren-siret-tva NUMBER [NUMBER ...]
       siren-siret-tva < numbers.txt   (one number per line)

Checks French SIREN, SIRET and FR VAT numbers offline: format and check digits.
Prints one JSON object per number. Exit status: 0 when every number is valid,
1 otherwise, 2 for a usage error.`;

function toLines(data) {
  return data
    .split('\n')
    .map((line) => (line.endsWith('\r') ? line.slice(0, -1) : line))
    .filter((line) => line.trim() !== '');
}

function run(numbers) {
  if (numbers.length === 0) {
    process.stderr.write(USAGE + '\n');
    return 2;
  }
  let allValid = true;
  const lines = [];
  for (const input of numbers) {
    const result = Object.assign({ input }, check(input));
    if (result.valid !== true) {
      allValid = false;
    }
    lines.push(JSON.stringify(result));
  }
  process.stdout.write(lines.join('\n') + '\n');
  return allValid ? 0 : 1;
}

function main(args) {
  if (args.length > 0 && (args[0] === '-h' || args[0] === '--help')) {
    process.stdout.write(USAGE + '\n');
    process.exitCode = 0;
    return;
  }
  if (args.length > 0 && args[0] === '--version') {
    process.stdout.write(version + '\n');
    process.exitCode = 0;
    return;
  }
  if (args.length > 0) {
    process.exitCode = run(args);
    return;
  }
  if (tty.isatty(0)) {
    process.stderr.write(USAGE + '\n');
    process.exitCode = 2;
    return;
  }
  const chunks = [];
  process.stdin.on('data', (chunk) => chunks.push(chunk));
  process.stdin.on('end', () => {
    process.exitCode = run(toLines(Buffer.concat(chunks).toString('utf8')));
  });
  process.stdin.on('error', () => {
    process.exitCode = run([]);
  });
}

main(process.argv.slice(2));
