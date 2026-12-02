# siren-siret-tva

Offline checks for French company numbers: SIREN, SIRET and French VAT numbers (TVA intracommunautaire). Two packages with the same rules and the same answers, no dependencies and no network calls.

| Folder | Package | Install |
|---|---|---|
| [`js/`](js) | [npm](https://www.npmjs.com/package/siren-siret-tva): JavaScript, TypeScript types, command line | `npm install siren-siret-tva` |
| [`python/`](python) | [PyPI](https://pypi.org/project/siren-siret-tva/): Python 3.9 or later, typed, command line | `pip install siren-siret-tva` |

Each folder has its own README with the full API.

## What it checks

- SIREN: 9 digits and the Luhn check digit.
- SIRET: 14 digits, with the Luhn check on the SIRET and on its SIREN part. La Poste establishments follow their own rule.
- VAT number: `FR`, a 2-character key and 9 digits, with the key computed from the SIREN. Monaco numbers and keys with a letter are handled.

A valid number is only well formed. To see whether the company exists and is still active, or whether a VAT number is registered in VIES, use the free tools at [euroscrape.com/tools/siren-to-vat](https://euroscrape.com/tools/siren-to-vat) and [euroscrape.com/tools/bulk-vat-checker](https://euroscrape.com/tools/bulk-vat-checker).

## Tests

```sh
cd js && node --test test/index.test.js && node test/smoke.js && cd ..
cd python && PYTHONPATH=src python -m unittest discover -s tests && cd ..
python tools/parity.py
```

`tools/parity.py` gives the same 18,831 generated inputs to both packages, then compares the two command lines, and fails on the first difference. It needs Python 3.9 or later and Node.

## Release

1. Set the same version in `js/package.json` and `python/src/siren_siret_tva/__init__.py`.
2. Push a `vX.Y.Z` tag. The workflow runs the tests on Python 3.9 to 3.14 and Node 12 to 24, builds the Python package, tests the built wheel and publishes it to PyPI through trusted publishing.
3. Publish the npm package from `js/` with `npm publish --access public`.

## License

MIT
