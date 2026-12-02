"""Check that the Python and JavaScript packages give the same results.

Run from anywhere:  python tools/parity.py
Node.js must be on the PATH (or set NODE to its path). About 20,000 inputs go
through check() in both languages, then a few hundred lines go through both
command lines. Exit status: 0 when everything matches, 1 on any difference
(the first ones are printed), 2 when Node.js cannot be run.
"""

import json
import os
import random
import subprocess
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY_SRC = os.path.join(ROOT, "python", "src")
JS_DIR = os.path.join(ROOT, "js")
sys.path.insert(0, PY_SRC)

import siren_siret_tva as sst  # noqa: E402

NODE = os.environ.get("NODE", "node")

# Reads [tag, value] pairs on stdin and writes the check() results as JSON.
NODE_CHECK = r"""
const sst = require(process.argv[1]);
const chunks = [];
process.stdin.on('data', (chunk) => chunks.push(chunk));
process.stdin.on('end', () => {
  const items = JSON.parse(Buffer.concat(chunks).toString('utf8'));
  const values = items.map(([tag, v]) => {
    if (tag === 'big') return BigInt(v);
    if (tag === 'nan') return NaN;
    if (tag === 'inf') return v > 0 ? Infinity : -Infinity;
    return v;
  });
  process.stdout.write(JSON.stringify(values.map((value) => sst.check(value))));
});
"""

# Removed by clean() in both languages.
SEPARATORS = (
    "\t\n\x0b\x0c\r \u00a0\u1680"
    + "".join(chr(code) for code in range(0x2000, 0x200B))
    + "\u2028\u2029\u202f\u205f\u3000\ufeff.-_"
)
# Look like separators, but must stay.
NOT_SEPARATORS = ["\x85", "\x1c", "\x1d", "\x1e", "\x1f", "\u180e", "\u200b", "\u2060", "\u00ad", "/", ",", "\x00"]
# Digits and letters from outside ASCII, case-mapping traps, lone surrogates.
ODD = ["\u0665", "\uff15", "\U0001d7d3", "\u00df", "\u0131", "\u0130", "\ufb01", "\u017f", "\u00e9", "\ud800", "\udfff",
       "a", "z", "O", "o", "l", "I"]
DIGITS = "0123456789"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def textbook_luhn(digits):
    total = 0
    for position, char in enumerate(reversed(digits)):
        n = int(char)
        if position % 2:
            n *= 2
            n = n // 10 + n % 10
        total += n
    return total % 10 == 0


def complete(prefix):
    for digit in DIGITS:
        if textbook_luhn(prefix + digit):
            return prefix + digit
    raise AssertionError(prefix)


def vat_key(siren):
    return "%02d" % ((12 + 3 * (int(siren) % 97)) % 97)


def build_inputs(rng):
    def digits(n):
        return "".join(rng.choice(DIGITS) for _ in range(n))

    def sprinkle(text, chars, count):
        for _ in range(count):
            position = rng.randrange(len(text) + 1)
            text = text[:position] + rng.choice(chars) + text[position:]
        return text

    items = []
    strings = []

    def add(tag, value):
        items.append((tag, value))
        if tag == "str":
            strings.append(value)

    sirens = [complete(digits(8)) for _ in range(2000)]
    sirets = [complete(rng.choice(sirens) + digits(4)) for _ in range(2000)]
    for siren in sirens:
        add("str", siren)
    for _ in range(1000):
        add("str", digits(9))
    for siret in sirets:
        add("str", siret)
    for _ in range(1000):
        add("str", digits(14))
    for _ in range(1000):
        add("str", "356000000" + digits(5))
    for text in ["356000000", "35600000000048", "35600000049639", "35600000000001", "35600000000002"]:
        add("str", text)
    for _ in range(1500):
        siren = rng.choice(sirens)
        add("str", "FR" + vat_key(siren) + siren)
    for _ in range(1000):
        add("str", "FR" + digits(2) + rng.choice(sirens))
    for _ in range(1000):
        add("str", "FR" + digits(2) + "000" + digits(6))
    for _ in range(500):
        key = rng.choice(UPPER) + rng.choice(DIGITS + UPPER)
        if rng.random() < 0.5:
            key = key[::-1]
        add("str", "FR" + key + rng.choice(sirens + ["000004605", "542051180"]))
    for _ in range(500):
        siren = rng.choice(sirens)
        text = "FR" + vat_key(siren) + siren
        add("str", "".join(char.lower() if rng.random() < 0.5 else char for char in text))

    valid = list(strings)
    for _ in range(2000):
        add("str", sprinkle(rng.choice(valid), SEPARATORS, rng.randrange(1, 6)))
    for _ in range(1000):
        add("str", sprinkle(rng.choice(valid), NOT_SEPARATORS, 1))
    for _ in range(1000):
        text = rng.choice(valid)
        position = rng.randrange(len(text))
        add("str", text[:position] + rng.choice(ODD) + text[position + 1:])
    alphabet = list(DIGITS + "FRfrAZaz") + list(SEPARATORS) + NOT_SEPARATORS + ODD
    for _ in range(2000):
        add("str", "".join(rng.choice(alphabet) for _ in range(rng.randrange(0, 21))))

    for _ in range(400):
        add("int", int(rng.choice(sirens)))
    for _ in range(400):
        add("int", int(rng.choice(sirets)))
    for _ in range(200):
        add("int", rng.randrange(0, 2 ** 53))
    for value in [0, 1, 9, 2 ** 53 - 1, 2 ** 53, 2 ** 60, -1, -542051180, 542051180, 356000000, 35600000049639]:
        add("int", value)
    for _ in range(300):
        add("big", rng.choice([
            int(rng.choice(sirens)),
            int(rng.choice(sirets)),
            rng.randrange(0, 10 ** 30),
            -rng.randrange(1, 10 ** 20),
        ]))
    for value in [None, True, False, 1.5, -2.5, 0.1, 542051180.5, [], [542051180], ["542051180"], {}, {"siren": "542051180"}]:
        add("json", value)
    add("nan", float("nan"))
    add("inf", float("inf"))
    add("inf", float("-inf"))
    return items


def encode(tag, value):
    if tag == "big":
        return str(value)
    if tag == "nan":
        return None
    if tag == "inf":
        return 1 if value > 0 else -1
    return value


def dump(value):
    return json.dumps(value, ensure_ascii=True)


def run(command, data, env=None):
    try:
        return subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, check=False)
    except OSError as error:
        print("cannot run %s: %s" % (command[0], error))
        sys.exit(2)


def check_library(items):
    payload = dump([[tag, encode(tag, value)] for tag, value in items]).encode("utf-8")
    done = run([NODE, "-e", NODE_CHECK, os.path.join(JS_DIR, "index.js")], payload)
    if done.returncode != 0:
        print(done.stderr.decode("utf-8", "replace"))
        sys.exit(2)
    js_results = json.loads(done.stdout.decode("utf-8"))
    assert len(js_results) == len(items)
    counts = Counter()
    differences = []
    for (tag, value), js_result in zip(items, js_results):
        py_result = sst.check(value)
        counts[(py_result["kind"], py_result["valid"], py_result["reason"])] += 1
        if dump(py_result) != dump(js_result):
            differences.append((tag, value, py_result, js_result))
    return counts, differences


def check_command_lines(rng, items):
    lines = [value for tag, value in items
             if tag == "str" and "\n" not in value and not any(0xD800 <= ord(char) <= 0xDFFF for char in value)]
    rng.shuffle(lines)
    lines = lines[:600] + ["", " ", "\t", "\u00a0", "\u3000 ", "\ufeff", "\x0b\x0c", "\x1c", "\x85", "\u200b", "\u180e"]
    rng.shuffle(lines)
    text = "\ufeff" + "".join(line + rng.choice(["\n", "\r\n"]) for line in lines)
    data = text.encode("utf-8")
    env = dict(os.environ, PYTHONPATH=PY_SRC)
    py_done = run([sys.executable, "-m", "siren_siret_tva"], data, env)
    js_done = run([NODE, os.path.join(JS_DIR, "cli.js")], data)
    py_lines = [json.loads(line) for line in py_done.stdout.decode("utf-8").splitlines()]
    js_lines = [json.loads(line) for line in js_done.stdout.decode("utf-8").split("\n") if line]
    differences = []
    if py_done.returncode != js_done.returncode:
        differences.append(("exit status", py_done.returncode, js_done.returncode))
    if len(py_lines) != len(js_lines):
        differences.append(("line count", len(py_lines), len(js_lines)))
    for py_line, js_line in zip(py_lines, js_lines):
        if dump(py_line) != dump(js_line):
            differences.append(("line", py_line, js_line))
    return len(py_lines), differences


def main():
    rng = random.Random(20261202)
    items = build_inputs(rng)
    counts, differences = check_library(items)
    print("check(): %d inputs" % len(items))
    for (kind, valid, reason), count in sorted(counts.items(), key=lambda entry: (-entry[1], str(entry[0]))):
        print("  %6d  %-6s %-5s %s" % (count, kind, valid, reason))
    line_count, cli_differences = check_command_lines(rng, items)
    print("command lines: %d output lines compared" % line_count)
    for tag, value, py_result, js_result in differences[:10]:
        print("DIFFERENCE %s %s\n  python: %s\n  js:     %s" % (tag, dump(value) if tag != "nan" else "NaN", dump(py_result), dump(js_result)))
    for difference in cli_differences[:10]:
        print("DIFFERENCE command line: %s" % (dump(list(difference)),))
    total = len(differences) + len(cli_differences)
    print("differences: %d" % total)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
