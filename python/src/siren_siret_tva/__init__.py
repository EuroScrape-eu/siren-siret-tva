"""Offline checks for French company identifiers: SIREN, SIRET and FR VAT numbers.

Only the format and the check digits are verified. A number can pass and still
belong to no company, to a closed company, or to a company that is not
registered for VAT in VIES.
"""

import operator
import re
from typing import Optional, TypedDict, Union

__all__ = [
    "CheckResult",
    "InvalidNumberError",
    "check",
    "clean",
    "is_siren",
    "is_siret",
    "is_vat",
    "vat_number",
]

__version__ = "0.1.0"

# The characters of the JavaScript \s class, plus dots, dashes and underscores.
# Spelled out so that Python and JavaScript remove exactly the same characters.
_SEPARATORS = re.compile(
    "[\t\n\x0b\x0c\r \u00a0\u1680\u2000-\u200a\u2028\u2029"
    "\u202f\u205f\u3000\ufeff.\\-_]"
)
_LOWER = "abcdefghijklmnopqrstuvwxyz"
_TO_UPPER = str.maketrans(_LOWER, _LOWER.upper())
_SIREN = re.compile("[0-9]{9}")
_SIRET = re.compile("[0-9]{14}")
_VAT = re.compile("FR([0-9A-Z]{2})([0-9]{9})")
_TWO_DIGITS = re.compile("[0-9]{2}")

_LA_POSTE_SIREN = "356000000"
_LA_POSTE_HEAD_OFFICE = "35600000000048"

_MESSAGES = {
    "invalid_format": (
        "not a SIREN (9 digits), a SIRET (14 digits) or a French VAT number "
        "(FR, a 2-character key, 9 digits)"
    ),
    "invalid_siren": "the SIREN check digit is wrong",
    "invalid_siret": "the SIRET check digit is wrong",
    "vat_key_mismatch": "the VAT key does not match the SIREN",
    "vat_key_unverifiable": (
        "the VAT key contains a letter and cannot be checked offline; "
        "look the number up in VIES"
    ),
}


class InvalidNumberError(ValueError):
    """Raised by vat_number(). The reason attribute holds the reason code."""

    def __init__(self, reason: str) -> None:
        super().__init__(_MESSAGES.get(reason, reason))
        self.reason = reason


class CheckResult(TypedDict):
    kind: Optional[str]
    valid: Optional[bool]
    reason: str
    normalized: Optional[str]
    siren: Optional[str]
    siret: Optional[str]
    vat: Optional[str]


def clean(value: Union[str, int]) -> str:
    """Return the number without spaces, dots, dashes or underscores.

    ASCII letters are upper-cased. Integers become their decimal digits; leading
    zeros cannot survive that, so pass strings when you have them. Raises
    TypeError for other types and ValueError for negative integers.
    """
    if isinstance(value, str):
        text = value
    elif isinstance(value, bool):
        raise TypeError("expected a string or a non-negative integer, got bool")
    else:
        try:
            number = operator.index(value)
        except TypeError:
            raise TypeError(
                "expected a string or a non-negative integer, got "
                + type(value).__name__
            ) from None
        if number < 0:
            raise ValueError("a negative number is not an identifier")
        text = str(number)
    return _SEPARATORS.sub("", text).translate(_TO_UPPER)


def _luhn(digits: str) -> bool:
    total = 0
    for position, char in enumerate(reversed(digits)):
        value = ord(char) - 48
        if position % 2:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _vat_key(nine_digits: str) -> str:
    return "%02d" % ((12 + 3 * (int(nine_digits) % 97)) % 97)


def _siret_reason(number: str) -> Optional[str]:
    """None for a valid SIRET (14 ASCII digits), otherwise the reason code."""
    siren = number[:9]
    if not _luhn(siren):
        return "invalid_siren"
    if siren == _LA_POSTE_SIREN and number != _LA_POSTE_HEAD_OFFICE:
        # La Poste establishments: the 14 digits add up to a multiple of 5.
        valid = sum(ord(char) - 48 for char in number) % 5 == 0
    else:
        valid = _luhn(number)
    return None if valid else "invalid_siret"


def _result(
    kind: Optional[str],
    valid: Optional[bool],
    reason: str,
    normalized: Optional[str],
    siren: Optional[str] = None,
    siret: Optional[str] = None,
    vat: Optional[str] = None,
) -> CheckResult:
    return {
        "kind": kind,
        "valid": valid,
        "reason": reason,
        "normalized": normalized,
        "siren": siren,
        "siret": siret,
        "vat": vat,
    }


def check(value: object) -> CheckResult:
    """Detect a SIREN, a SIRET or a French VAT number and check it.

    Returns a dict: kind ("siren", "siret", "vat" or None), valid (True, False,
    or None when the VAT key has a letter and only VIES can tell), reason,
    normalized, siren, siret and vat. Never raises.
    """
    try:
        number = clean(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return _result(None, False, "invalid_format", None)

    if _SIREN.fullmatch(number):
        if not _luhn(number):
            return _result("siren", False, "invalid_siren", number)
        vat = "FR" + _vat_key(number) + number
        return _result("siren", True, "ok", number, siren=number, vat=vat)

    if _SIRET.fullmatch(number):
        reason = _siret_reason(number)
        if reason == "invalid_siren":
            return _result("siret", False, reason, number)
        siren = number[:9]
        vat = "FR" + _vat_key(siren) + siren
        if reason is not None:
            return _result("siret", False, reason, number, siren=siren, vat=vat)
        return _result("siret", True, "ok", number, siren=siren, siret=number, vat=vat)

    match = _VAT.fullmatch(number)
    if match is not None:
        key, digits = match.groups()
        if not _TWO_DIGITS.fullmatch(key):
            return _result("vat", None, "vat_key_unverifiable", number)
        # Monaco companies have French VAT numbers whose 9 digits start with 000
        # and are not a SIREN: only the key can be checked.
        monaco = digits.startswith("000")
        if not monaco and not _luhn(digits):
            return _result("vat", False, "invalid_siren", number)
        siren = None if monaco else digits
        expected = "FR" + _vat_key(digits) + digits
        if number != expected:
            return _result("vat", False, "vat_key_mismatch", number, siren=siren, vat=expected)
        return _result("vat", True, "ok", number, siren=siren, vat=number)

    return _result(None, False, "invalid_format", number)


def is_siren(value: object) -> bool:
    """True for a 9-digit SIREN whose check digit is right."""
    result = check(value)
    return result["kind"] == "siren" and result["valid"] is True


def is_siret(value: object) -> bool:
    """True for a 14-digit SIRET whose check digits are right (La Poste included)."""
    result = check(value)
    return result["kind"] == "siret" and result["valid"] is True


def is_vat(value: object) -> Optional[bool]:
    """True or False for a French VAT number; None when its key has a letter."""
    result = check(value)
    if result["kind"] != "vat":
        return False
    return result["valid"]


def vat_number(value: object) -> str:
    """The French VAT number of a SIREN or a SIRET (a valid VAT number comes back as is).

    Raises InvalidNumberError, whose reason attribute holds the reason code.
    """
    result = check(value)
    if result["valid"] is True and result["vat"] is not None:
        return result["vat"]
    raise InvalidNumberError(result["reason"])
