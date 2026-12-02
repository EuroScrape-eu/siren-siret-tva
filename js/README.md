# siren-siret-tva

Check French company numbers offline: SIREN, SIRET and French VAT numbers (TVA intracommunautaire). It verifies the format and the check digits, with no network call and no dependencies. TypeScript types are included, and it runs on Node.js 12 or later.

```js
const { isSiren, isSiret, isVat, vatNumber } = require('siren-siret-tva');

isSiren('542 051 180');       // true
isSiret('542 051 180 00066'); // true
isVat('FR 59 542 051 180');   // true
vatNumber('542051180');       // 'FR59542051180'
```

## What it checks

| Number | Shape | Check |
|---|---|---|
| SIREN | 9 digits | Luhn check digit |
| SIRET | 14 digits | Luhn on the 14 digits, and on the SIREN part. Apart from the head office, La Poste establishments (SIREN 356 000 000) follow their own rule: the sum of the 14 digits is a multiple of 5. |
| VAT number | `FR` + 2-character key + 9 digits | The SIREN passes Luhn and the key equals (12 + 3 × (SIREN mod 97)) mod 97, written with 2 digits. |

- Spaces, non-breaking spaces, dots, dashes and underscores are ignored, and lower case is accepted: `fr59-542.051_180` reads as `FR59542051180`.
- Monaco businesses have French VAT numbers whose 9 digits start with `000` and are not a SIREN. The key is checked and the Luhn check is skipped.
- Some VAT keys contain a letter. They cannot be computed from the digits, so these numbers are reported as unknown (`null`) and are left to VIES.

## Install

```sh
npm install siren-siret-tva
```

```js
// CommonJS
const { check, isSiren, isSiret, isVat, vatNumber } = require('siren-siret-tva');
// ES modules and TypeScript
import { check, isSiren, isSiret, isVat, vatNumber } from 'siren-siret-tva';
```

## API

Every function takes a string, a non-negative integer `number` or a `bigint`. Pass numbers that start with 0 as strings: `4605` is not `'000004605'`.

### `isSiren(value)`, `isSiret(value)`: boolean

### `isVat(value)`: `true`, `false` or `null`

`null` means the key contains a letter and only VIES can tell. Anything that is not shaped like a French VAT number gives `false`.

```js
isVat('FR59542051180'); // true
isVat('FR58542051180'); // false: wrong key
isVat('FR1A542051180'); // null: key with a letter
```

### `vatNumber(value)`: string

The VAT number for a SIREN, a SIRET or a VAT number. It throws an `InvalidNumberError` when there is none; `error.reason` says why.

```js
const { vatNumber, InvalidNumberError } = require('siren-siret-tva');

vatNumber('54205118000066'); // 'FR59542051180'

try {
  vatNumber('542051181');
} catch (error) {
  if (error instanceof InvalidNumberError) {
    console.log(error.reason);  // 'invalid_siren'
    console.log(error.message); // 'the SIREN check digit is wrong'
  }
}
```

### `check(value)`: object

It never throws. Anything that is not a number of the right shape, including `null` or an object, gives `invalid_format`.

```js
check('FR58542051180');
// {
//   kind: 'vat',
//   valid: false,
//   reason: 'vat_key_mismatch',
//   normalized: 'FR58542051180',
//   siren: '542051180',
//   siret: null,
//   vat: 'FR59542051180'
// }
```

| Field | Value |
|---|---|
| `kind` | `'siren'`, `'siret'`, `'vat'`, or `null` when the shape is none of them |
| `valid` | `true`, `false`, or `null` when the VAT key has a letter |
| `reason` | one of the codes below |
| `normalized` | the input without separators, in upper case; `null` when the input is not a string or an integer |
| `siren` | the SIREN, when the number contains a valid one (`null` for Monaco numbers and keys with a letter) |
| `siret` | the SIRET, when the input is a valid SIRET |
| `vat` | the VAT number with the right key, whenever it can be computed |

| `reason` | `valid` | Meaning |
|---|---|---|
| `ok` | `true` | The number passes. |
| `invalid_format` | `false` | Not 9 digits, 14 digits or `FR` + 2 characters + 9 digits. |
| `invalid_siren` | `false` | The SIREN, or the SIREN part of a SIRET or a VAT number, fails its check digit. |
| `invalid_siret` | `false` | The SIRET check digit is wrong. |
| `vat_key_mismatch` | `false` | The VAT key is wrong; `vat` holds the number with the right key. |
| `vat_key_unverifiable` | `null` | The key contains a letter: look the number up in VIES. |

### `clean(value)`: string

Removes the separators and upper-cases the letters. It throws a `TypeError` for anything other than a string or an integer, and a `RangeError` for a negative number.

## Command line

```console
$ npx siren-siret-tva 542051180 FR58542051180
{"input":"542051180","kind":"siren","valid":true,"reason":"ok","normalized":"542051180","siren":"542051180","siret":null,"vat":"FR59542051180"}
{"input":"FR58542051180","kind":"vat","valid":false,"reason":"vat_key_mismatch","normalized":"FR58542051180","siren":"542051180","siret":null,"vat":"FR59542051180"}
```

It prints one JSON object per number (JSON Lines). Numbers can also come from a file, one per line; blank lines are skipped and Windows line endings are accepted:

```console
$ npx siren-siret-tva < numbers.txt > results.jsonl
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

The same checks exist for Python: `pip install siren-siret-tva`.

## En français

Contrôle hors ligne des numéros SIREN, SIRET et TVA intracommunautaire français : clé de Luhn, clé TVA, cas de La Poste et de Monaco. Le paquet n'a aucune dépendance et ne fait aucun appel réseau.

```js
const { isSiren, isSiret, isVat, vatNumber } = require('siren-siret-tva');

vatNumber('542 051 180'); // 'FR59542051180'
```

`isVat` renvoie `null` quand la clé contient une lettre : seul VIES peut alors répondre. Un numéro bien formé peut appartenir à une société fermée ou non immatriculée à la TVA. Pour aller plus loin, ces outils sont gratuits :

- [convertisseur SIREN vers TVA](https://euroscrape.com/fr/outils/siren-tva) ;
- [vérifier une liste de SIREN](https://euroscrape.com/fr/outils/verifier-siren) ;
- [vérifier des numéros de TVA](https://euroscrape.com/fr/outils/verifier-tva).

## License

MIT. Not affiliated with INSEE, DGFiP or the European Commission.
