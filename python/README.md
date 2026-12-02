# siren-siret-tva

Check French company numbers offline: SIREN, SIRET and French VAT numbers (TVA intracommunautaire). It verifies the format and the check digits, with no network call and no dependencies. The package is typed and runs on Python 3.9 or later.

```python
from siren_siret_tva import is_siren, is_siret, is_vat, vat_number

is_siren("542 051 180")        # True
is_siret("542 051 180 00066")  # True
is_vat("FR 59 542 051 180")    # True
vat_number("542051180")        # 'FR59542051180'
```

## What it checks

| Number | Shape | Check |
|---|---|---|
| SIREN | 9 digits | Luhn check digit |
| SIRET | 14 digits | Luhn on the 14 digits, and on the SIREN part. Apart from the head office, La Poste establishments (SIREN 356 000 000) follow their own rule: the sum of the 14 digits is a multiple of 5. |
| VAT number | `FR` + 2-character key + 9 digits | The SIREN passes Luhn and the key equals (12 + 3 × (SIREN mod 97)) mod 97, written with 2 digits. |

- Spaces, non-breaking spaces, dots, dashes and underscores are ignored, and lower case is accepted: `fr59-542.051_180` reads as `FR59542051180`.
- Monaco businesses have French VAT numbers whose 9 digits start with `000` and are not a SIREN. The key is checked and the Luhn check is skipped.
- Some VAT keys contain a letter. They cannot be computed from the digits, so these numbers are reported as unknown (`None`) and are left to VIES.

## Install

```sh
pip install siren-siret-tva
```

## API

Every function takes a `str` or an `int` (`bool` is refused). Pass numbers that start with 0 as strings: `4605` is not `"000004605"`. With pandas, read such columns as text (`dtype={"siren": str}`) so that the leading zeros are kept.

### `is_siren(value)`, `is_siret(value)`: `bool`

### `is_vat(value)`: `True`, `False` or `None`

`None` means the key contains a letter and only VIES can tell. Anything that is not shaped like a French VAT number gives `False`.

```python
is_vat("FR59542051180")  # True
is_vat("FR58542051180")  # False: wrong key
is_vat("FR1A542051180")  # None: key with a letter
```

### `vat_number(value)`: `str`

The VAT number for a SIREN, a SIRET or a VAT number. It raises `InvalidNumberError`, a subclass of `ValueError`, when there is none; `error.reason` says why.

```python
from siren_siret_tva import InvalidNumberError, vat_number

vat_number("54205118000066")  # 'FR59542051180'

try:
    vat_number("542051181")
except InvalidNumberError as error:
    print(error.reason)  # invalid_siren
    print(error)         # the SIREN check digit is wrong
```

### `check(value)`: `dict`

It never raises. Anything that is not a number of the right shape, including `None` or a float, gives `invalid_format`.

```python
>>> from siren_siret_tva import check
>>> check("FR58542051180")
{'kind': 'vat', 'valid': False, 'reason': 'vat_key_mismatch', 'normalized': 'FR58542051180', 'siren': '542051180', 'siret': None, 'vat': 'FR59542051180'}
```

| Key | Value |
|---|---|
| `kind` | `"siren"`, `"siret"`, `"vat"`, or `None` when the shape is none of them |
| `valid` | `True`, `False`, or `None` when the VAT key has a letter |
| `reason` | one of the codes below |
| `normalized` | the input without separators, in upper case; `None` when the input is not a string or an integer |
| `siren` | the SIREN, when the number contains a valid one (`None` for Monaco numbers and keys with a letter) |
| `siret` | the SIRET, when the input is a valid SIRET |
| `vat` | the VAT number with the right key, whenever it can be computed |

| `reason` | `valid` | Meaning |
|---|---|---|
| `ok` | `True` | The number passes. |
| `invalid_format` | `False` | Not 9 digits, 14 digits or `FR` + 2 characters + 9 digits. |
| `invalid_siren` | `False` | The SIREN, or the SIREN part of a SIRET or a VAT number, fails its check digit. |
| `invalid_siret` | `False` | The SIRET check digit is wrong. |
| `vat_key_mismatch` | `False` | The VAT key is wrong; `vat` holds the number with the right key. |
| `vat_key_unverifiable` | `None` | The key contains a letter: look the number up in VIES. |

### `clean(value)`: `str`

Removes the separators and upper-cases the letters. It raises `TypeError` for anything other than a string or an integer, and `ValueError` for a negative number.

### A column of a CSV file

```python
import csv

from siren_siret_tva import check

with open("companies.csv", newline="", encoding="utf-8") as source:
    for row in csv.DictReader(source):
        result = check(row["siren"])
        print(row["siren"], result["reason"], result["vat"])
```

## Command line

```console
$ siren-siret-tva 542051180 FR58542051180
{"input":"542051180","kind":"siren","valid":true,"reason":"ok","normalized":"542051180","siren":"542051180","siret":null,"vat":"FR59542051180"}
{"input":"FR58542051180","kind":"vat","valid":false,"reason":"vat_key_mismatch","normalized":"FR58542051180","siren":"542051180","siret":null,"vat":"FR59542051180"}
```

`python -m siren_siret_tva` does the same. It prints one JSON object per number (JSON Lines). Numbers can also come from a file, one per line; blank lines are skipped and Windows line endings are accepted:

```console
$ siren-siret-tva < numbers.txt > results.jsonl
```

| Exit status | Meaning |
|---|---|
| `0` | Every number is valid. |
| `1` | At least one number is not valid, or cannot be checked offline. |
| `2` | No number was given. |

## What a valid number does not tell you

Check digits only prove that a number is well formed. A valid number can belong to no company, to a closed company, or to a company that is not registered for VAT. These free browser tools go further:

- [SIREN to VAT converter](https://euroscrape.com/tools/siren-to-vat): the VAT number, with the company record from the official register.
- [Bulk SIREN check](https://euroscrape.com/tools/bulk-siren-check): up to 100 SIREN or SIRET numbers, each shown as active, ceased or under collective proceedings.
- [Bulk VAT checker](https://euroscrape.com/tools/bulk-vat-checker): up to 100 EU VAT numbers checked in VIES, with the registered name and address.

The same checks exist for JavaScript and TypeScript: `npm install siren-siret-tva`.

## En français

Contrôle hors ligne des numéros SIREN, SIRET et TVA intracommunautaire français : clé de Luhn, clé TVA, cas de La Poste et de Monaco. Le paquet n'a aucune dépendance et ne fait aucun appel réseau.

```python
from siren_siret_tva import vat_number

vat_number("542 051 180")  # 'FR59542051180'
```

`is_vat` renvoie `None` quand la clé contient une lettre : seul VIES peut alors répondre. Un numéro bien formé peut appartenir à une société fermée ou non immatriculée à la TVA. Pour aller plus loin, ces outils sont gratuits :

- [convertisseur SIREN vers TVA](https://euroscrape.com/fr/outils/siren-tva) ;
- [vérifier une liste de SIREN](https://euroscrape.com/fr/outils/verifier-siren) ;
- [vérifier des numéros de TVA](https://euroscrape.com/fr/outils/verifier-tva).

## License

MIT. Not affiliated with INSEE, DGFiP or the European Commission.
