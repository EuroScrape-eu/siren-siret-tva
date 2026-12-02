"""Command line: python -m siren_siret_tva NUMBER [NUMBER ...]"""

import json
import re
import sys
from typing import Dict, List, Optional

from . import __version__, check

USAGE = """usage: siren-siret-tva NUMBER [NUMBER ...]
       siren-siret-tva < numbers.txt   (one number per line)

Checks French SIREN, SIRET and FR VAT numbers offline: format and check digits.
Prints one JSON object per number. Exit status: 0 when every number is valid,
1 otherwise, 2 for a usage error."""

# Blank lines are skipped. "Blank" uses the JavaScript whitespace set, so that
# both command lines read the same numbers from the same input.
_BLANK = re.compile(
    "[\t\n\x0b\x0c\r \u00a0\u1680\u2000-\u200a\u2028\u2029"
    "\u202f\u205f\u3000\ufeff]*"
)


def _read_stdin() -> List[str]:
    buffer = getattr(sys.stdin, "buffer", None)
    data = buffer.read().decode("utf-8", "replace") if buffer is not None else sys.stdin.read()
    lines = [line[:-1] if line.endswith("\r") else line for line in data.split("\n")]
    return [line for line in lines if not _BLANK.fullmatch(line)]


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if args and args[0] in ("-h", "--help"):
        print(USAGE)
        return 0
    if args and args[0] == "--version":
        print(__version__)
        return 0
    if not args:
        if sys.stdin is None or sys.stdin.isatty():
            print(USAGE, file=sys.stderr)
            return 2
        args = _read_stdin()
        if not args:
            print(USAGE, file=sys.stderr)
            return 2
    all_valid = True
    for arg in args:
        result: Dict[str, object] = {"input": arg}
        result.update(check(arg))
        if result["valid"] is not True:
            all_valid = False
        print(json.dumps(result, separators=(",", ":")))
    return 0 if all_valid else 1


if __name__ == "__main__":
    sys.exit(main())
