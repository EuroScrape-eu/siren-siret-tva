"""Tests for siren_siret_tva. Run: python -m unittest discover -s tests -v"""

import contextlib
import io
import json
import os
import random
import subprocess
import sys
import unittest

import siren_siret_tva as sst
from siren_siret_tva.__main__ import main

KEYS = ["kind", "valid", "reason", "normalized", "siren", "siret", "vat"]


def textbook_luhn(digits):
    """Independent Luhn check, written differently from the module's."""
    checksum = 0
    double = False
    for char in digits[::-1]:
        n = int(char)
        if double:
            n = n * 2
            n = n // 10 + n % 10
        checksum += n
        double = not double
    return checksum % 10 == 0


def complete(prefix):
    """Append the Luhn check digit to a string of digits."""
    for digit in "0123456789":
        if textbook_luhn(prefix + digit):
            return prefix + digit
    raise AssertionError("no check digit")


def key(siren):
    return "%02d" % ((12 + 3 * (int(siren) % 97)) % 97)


class CleanTest(unittest.TestCase):
    def test_separators(self):
        for text in (
            "542 051 180",
            "542.051.180",
            "542-051-180",
            "542_051_180",
            "542\u00a0051\u00a0180",
            "542\u202f051\u202f180",
            "\t542051180\r\n",
            "\ufeff542051180",
            " 542 . 051 - 180 _ ",
        ):
            self.assertEqual(sst.clean(text), "542051180", ascii(text))

    def test_upper_case_ascii_only(self):
        self.assertEqual(sst.clean("fr 59 542 051 180"), "FR59542051180")
        self.assertEqual(sst.clean("Fr1a542051180"), "FR1A542051180")
        # Only ASCII letters change: no SS for sharp s, no I for dotless i.
        self.assertEqual(sst.clean("\u00df"), "\u00df")
        self.assertEqual(sst.clean("\u0131"), "\u0131")

    def test_other_characters_stay(self):
        for text in ("542\u200b051180", "542\x85051180", "542/051/180", "542,051,180"):
            self.assertEqual(sst.clean(text), text.replace(" ", ""))
            self.assertEqual(sst.check(text)["reason"], "invalid_format", ascii(text))
        # Full-width and Arabic-Indic digits are not ASCII digits.
        self.assertFalse(sst.is_siren("\uff15" + "42051180"))
        self.assertFalse(sst.is_siren("\u0665" + "42051180"))

    def test_integers(self):
        self.assertEqual(sst.clean(542051180), "542051180")
        self.assertEqual(sst.clean(0), "0")

        class Index:
            def __index__(self):
                return 542051180

        self.assertEqual(sst.clean(Index()), "542051180")
        self.assertTrue(sst.is_siren(Index()))

    def test_bad_types(self):
        for value in (None, 1.5, 542051180.0, b"542051180", True, False, [542051180], {}):
            with self.assertRaises(TypeError, msg=repr(value)):
                sst.clean(value)
        with self.assertRaises(ValueError):
            sst.clean(-1)


class SirenTest(unittest.TestCase):
    def test_valid(self):
        for siren, vat in (
            ("542051180", "FR59542051180"),
            ("552081317", "FR03552081317"),
            ("356000000", "FR39356000000"),
        ):
            self.assertTrue(sst.is_siren(siren))
            self.assertEqual(sst.vat_number(siren), vat)
            self.assertEqual(
                sst.check(siren),
                {
                    "kind": "siren",
                    "valid": True,
                    "reason": "ok",
                    "normalized": siren,
                    "siren": siren,
                    "siret": None,
                    "vat": vat,
                },
            )

    def test_invalid(self):
        self.assertFalse(sst.is_siren("542051181"))
        self.assertEqual(
            sst.check("542051181"),
            {
                "kind": "siren",
                "valid": False,
                "reason": "invalid_siren",
                "normalized": "542051181",
                "siren": None,
                "siret": None,
                "vat": None,
            },
        )

    def test_wrong_lengths(self):
        for text in ("", "54205118", "5420511800", "5420511800006", "542051180000660"):
            result = sst.check(text)
            self.assertEqual(result["kind"], None, text)
            self.assertEqual(result["reason"], "invalid_format", text)
            self.assertFalse(sst.is_siren(text))
            self.assertFalse(sst.is_siret(text))

    def test_random_numbers(self):
        rng = random.Random(20261202)
        for _ in range(2000):
            siren = complete("%08d" % rng.randrange(10 ** 8))
            self.assertTrue(sst.is_siren(siren), siren)
            self.assertEqual(sst.vat_number(siren), "FR" + key(siren) + siren)
            # Luhn catches every single-digit error.
            position = rng.randrange(9)
            wrong = str((int(siren[position]) + rng.randrange(1, 10)) % 10)
            mutated = siren[:position] + wrong + siren[position + 1:]
            self.assertFalse(sst.is_siren(mutated), mutated)

    def test_key_is_zero_padded(self):
        # A SIREN whose key is 00: its value modulo 97 is 93.
        number = next(
            n for n in range(100000000, 100100000)
            if n % 97 == 93 and textbook_luhn(str(n))
        )
        self.assertEqual(sst.vat_number(str(number)), "FR00%d" % number)


class SiretTest(unittest.TestCase):
    def test_valid(self):
        result = sst.check("542 051 180 00066")
        self.assertEqual(
            result,
            {
                "kind": "siret",
                "valid": True,
                "reason": "ok",
                "normalized": "54205118000066",
                "siren": "542051180",
                "siret": "54205118000066",
                "vat": "FR59542051180",
            },
        )
        self.assertTrue(sst.is_siret("54205118000066"))
        self.assertEqual(sst.vat_number("54205118000066"), "FR59542051180")

    def test_wrong_check_digit(self):
        result = sst.check("54205118000067")
        self.assertEqual(result["valid"], False)
        self.assertEqual(result["reason"], "invalid_siret")
        # The SIREN part is right, so it is still given.
        self.assertEqual(result["siren"], "542051180")
        self.assertEqual(result["vat"], "FR59542051180")
        self.assertIsNone(result["siret"])
        self.assertFalse(sst.is_siret("54205118000067"))

    def test_wrong_siren_part(self):
        result = sst.check("54205118100066")
        self.assertEqual(result["reason"], "invalid_siren")
        self.assertIsNone(result["siren"])
        self.assertIsNone(result["vat"])

    def test_la_poste(self):
        for siret in (
            "35600000049639",
            "35600000052798",
            "35600000067814",
            "35600000066793",
            "35600000000001",
        ):
            self.assertTrue(sst.is_siret(siret), siret)
        # The rule is needed: this establishment fails the usual check.
        self.assertFalse(textbook_luhn("35600000049639"))
        self.assertFalse(sst.is_siret("35600000000002"))
        self.assertFalse(sst.is_siret("35600000049638"))

    def test_la_poste_head_office(self):
        # The head office follows the usual rule, not the sum of digits.
        self.assertTrue(textbook_luhn("35600000000048"))
        self.assertNotEqual(sum(map(int, "35600000000048")) % 5, 0)
        self.assertTrue(sst.is_siret("35600000000048"))

    def test_random_numbers(self):
        rng = random.Random(14)
        for _ in range(2000):
            siren = complete("%08d" % rng.randrange(10 ** 8))
            if siren == "356000000":
                continue
            siret = complete(siren + "%04d" % rng.randrange(10 ** 4))
            self.assertTrue(sst.is_siret(siret), siret)
            position = rng.randrange(9, 14)
            wrong = str((int(siret[position]) + rng.randrange(1, 10)) % 10)
            mutated = siret[:position] + wrong + siret[position + 1:]
            self.assertEqual(sst.check(mutated)["reason"], "invalid_siret", mutated)


class VatTest(unittest.TestCase):
    def test_valid(self):
        for text in ("FR59542051180", "fr59542051180", "FR 59 542 051 180", "FR-59-542.051.180"):
            self.assertIs(sst.is_vat(text), True, text)
            self.assertEqual(sst.vat_number(text), "FR59542051180")
        self.assertEqual(
            sst.check("FR59542051180"),
            {
                "kind": "vat",
                "valid": True,
                "reason": "ok",
                "normalized": "FR59542051180",
                "siren": "542051180",
                "siret": None,
                "vat": "FR59542051180",
            },
        )

    def test_key_mismatch(self):
        result = sst.check("FR58542051180")
        self.assertEqual(result["valid"], False)
        self.assertEqual(result["reason"], "vat_key_mismatch")
        self.assertEqual(result["siren"], "542051180")
        self.assertEqual(result["vat"], "FR59542051180")
        self.assertIs(sst.is_vat("FR58542051180"), False)

    def test_bad_siren(self):
        result = sst.check("FR59542051181")
        self.assertEqual(result["reason"], "invalid_siren")
        self.assertIsNone(result["siren"])
        self.assertIsNone(result["vat"])

    def test_monaco(self):
        result = sst.check("FR53000004605")
        self.assertEqual(result["valid"], True)
        self.assertIsNone(result["siren"])
        self.assertEqual(result["vat"], "FR53000004605")
        mismatch = sst.check("FR54000004605")
        self.assertEqual(mismatch["reason"], "vat_key_mismatch")
        self.assertIsNone(mismatch["siren"])
        self.assertEqual(mismatch["vat"], "FR53000004605")

    def test_letter_key(self):
        for text in ("FR1A542051180", "FRAB542051180", "FRZ9542051180"):
            result = sst.check(text)
            self.assertEqual(result["kind"], "vat")
            self.assertIsNone(result["valid"])
            self.assertEqual(result["reason"], "vat_key_unverifiable")
            self.assertIsNone(result["siren"])
            self.assertIsNone(result["vat"])
            self.assertIsNone(sst.is_vat(text))

    def test_not_vat(self):
        for text in ("542051180", "DE123456789", "FR5954205118", "FR595420511800", "FR!9542051180"):
            self.assertIs(sst.is_vat(text), False, text)

    def test_every_wrong_key(self):
        for digits in ("542051180", "000004605"):
            right = key(digits)
            for k in range(100):
                text = "FR%02d%s" % (k, digits)
                expected = "valid" if "%02d" % k == right else "mismatch"
                result = sst.check(text)
                if expected == "valid":
                    self.assertTrue(result["valid"], text)
                else:
                    self.assertEqual(result["reason"], "vat_key_mismatch", text)


class ApiTest(unittest.TestCase):
    def test_result_keys_in_order(self):
        for value in ("542051180", "54205118000066", "FR59542051180", "FR1A542051180", "x", None):
            self.assertEqual(list(sst.check(value)), KEYS, repr(value))

    def test_check_never_raises(self):
        for value in (None, 1.5, -1, True, b"542051180", object(), [], "", "\ud800", "\U0001d7d3" * 9):
            result = sst.check(value)
            self.assertEqual(result["valid"], False, repr(value))
            self.assertEqual(result["reason"], "invalid_format", repr(value))

    def test_unsupported_type_has_no_normalized_value(self):
        for value in (None, 1.5, -1, True):
            self.assertIsNone(sst.check(value)["normalized"])

    def test_vat_number_errors(self):
        cases = (
            ("542051181", "invalid_siren"),
            ("54205118000067", "invalid_siret"),
            ("FR58542051180", "vat_key_mismatch"),
            ("FR1A542051180", "vat_key_unverifiable"),
            ("hello", "invalid_format"),
            (None, "invalid_format"),
        )
        for value, reason in cases:
            with self.assertRaises(sst.InvalidNumberError) as caught:
                sst.vat_number(value)
            self.assertEqual(caught.exception.reason, reason)
            self.assertIsInstance(caught.exception, ValueError)
            self.assertTrue(str(caught.exception))

    def test_vat_number_monaco_and_vat(self):
        self.assertEqual(sst.vat_number("FR53000004605"), "FR53000004605")
        self.assertEqual(sst.vat_number(542051180), "FR59542051180")

    def test_exports(self):
        self.assertEqual(sst.__version__, "0.1.0")
        for name in sst.__all__:
            self.assertTrue(hasattr(sst, name), name)


def run_main(args, stdin=None):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def test_arguments(self):
        code, out, _ = run_main(["542051180", "54205118000066", "FR59542051180"])
        self.assertEqual(code, 0)
        lines = [json.loads(line) for line in out.splitlines()]
        self.assertEqual(len(lines), 3)
        self.assertEqual(list(lines[0]), ["input"] + KEYS)
        self.assertEqual(lines[0]["input"], "542051180")
        self.assertEqual(lines[1]["vat"], "FR59542051180")

    def test_exit_status(self):
        self.assertEqual(run_main(["542051180", "542051181"])[0], 1)
        self.assertEqual(run_main(["FR1A542051180"])[0], 1)

    def test_help_and_version(self):
        code, out, _ = run_main(["--version"])
        self.assertEqual((code, out.strip()), (0, "0.1.0"))
        code, out, _ = run_main(["-h"])
        self.assertEqual(code, 0)
        self.assertIn("usage:", out)


class ProcessTest(unittest.TestCase):
    """The installed command line, through python -m."""

    def run_cli(self, args, stdin):
        env = dict(os.environ)
        env["PYTHONPATH"] = os.path.dirname(os.path.dirname(os.path.abspath(sst.__file__)))
        return subprocess.run(
            [sys.executable, "-m", "siren_siret_tva"] + args,
            input=stdin.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            check=False,
        )

    def test_stdin(self):
        done = self.run_cli([], "542051180\r\n\n  \n\u00a0\nFR59542051180\n")
        self.assertEqual(done.returncode, 0, done.stderr)
        lines = [json.loads(line) for line in done.stdout.decode().splitlines()]
        self.assertEqual([line["input"] for line in lines], ["542051180", "FR59542051180"])

    def test_empty_stdin_is_a_usage_error(self):
        done = self.run_cli([], "\n \n")
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"usage:", done.stderr)
        self.assertEqual(done.stdout, b"")

    def test_invalid_number(self):
        done = self.run_cli(["542051181"], "")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(json.loads(done.stdout)["reason"], "invalid_siren")


if __name__ == "__main__":
    unittest.main()
