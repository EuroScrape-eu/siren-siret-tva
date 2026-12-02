'use strict';

/*
 * Offline checks for French company identifiers: SIREN, SIRET and FR VAT numbers.
 *
 * Only the format and the check digits are verified. A number can pass and still
 * belong to no company, to a closed company, or to a company that is not
 * registered for VAT in VIES.
 */

const version = '0.1.0';

// The characters of the \s class, plus dots, dashes and underscores. Spelled out
// so that JavaScript and Python remove exactly the same characters.
const SEPARATORS = /[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff.\-_]/g;
const LOWER = /[a-z]+/g;
const SIREN = /^[0-9]{9}$/;
const SIRET = /^[0-9]{14}$/;
const VAT = /^FR([0-9A-Z]{2})([0-9]{9})$/;
const TWO_DIGITS = /^[0-9]{2}$/;

const LA_POSTE_SIREN = '356000000';
const LA_POSTE_HEAD_OFFICE = '35600000000048';

const MESSAGES = {
  invalid_format:
    'not a SIREN (9 digits), a SIRET (14 digits) or a French VAT number ' +
    '(FR, a 2-character key, 9 digits)',
  invalid_siren: 'the SIREN check digit is wrong',
  invalid_siret: 'the SIRET check digit is wrong',
  vat_key_mismatch: 'the VAT key does not match the SIREN',
  vat_key_unverifiable:
    'the VAT key contains a letter and cannot be checked offline; ' +
    'look the number up in VIES',
};

/** Thrown by vatNumber(). The reason property holds the reason code. */
class InvalidNumberError extends Error {
  constructor(reason) {
    super(Object.prototype.hasOwnProperty.call(MESSAGES, reason) ? MESSAGES[reason] : String(reason));
    this.name = 'InvalidNumberError';
    this.reason = reason;
  }
}

function typeName(value) {
  return value === null ? 'null' : typeof value;
}

/**
 * The number without spaces, dots, dashes or underscores; ASCII letters are
 * upper-cased. Integers become their decimal digits; leading zeros cannot
 * survive that, so pass strings when you have them. Throws TypeError for other
 * types and RangeError for negative numbers.
 */
function clean(value) {
  let text;
  if (typeof value === 'string') {
    text = value;
  } else if (typeof value === 'number') {
    if (!Number.isInteger(value)) {
      throw new TypeError('expected a string or a non-negative integer, got a non-integer number');
    }
    if (value < 0) {
      throw new RangeError('a negative number is not an identifier');
    }
    text = BigInt(value).toString();
  } else if (typeof value === 'bigint') {
    if (value < BigInt(0)) {
      throw new RangeError('a negative number is not an identifier');
    }
    text = value.toString();
  } else {
    throw new TypeError('expected a string or a non-negative integer, got ' + typeName(value));
  }
  return text.replace(SEPARATORS, '').replace(LOWER, (letters) => letters.toUpperCase());
}

function luhn(digits) {
  let total = 0;
  for (let index = digits.length - 1, position = 0; index >= 0; index -= 1, position += 1) {
    let value = digits.charCodeAt(index) - 48;
    if (position % 2 === 1) {
      value *= 2;
      if (value > 9) {
        value -= 9;
      }
    }
    total += value;
  }
  return total % 10 === 0;
}

function vatKey(nineDigits) {
  const key = (12 + 3 * (Number(nineDigits) % 97)) % 97;
  return key < 10 ? '0' + key : String(key);
}

/** null for a valid SIRET (14 ASCII digits), otherwise the reason code. */
function siretReason(number) {
  const siren = number.slice(0, 9);
  if (!luhn(siren)) {
    return 'invalid_siren';
  }
  let valid;
  if (siren === LA_POSTE_SIREN && number !== LA_POSTE_HEAD_OFFICE) {
    // La Poste establishments: the 14 digits add up to a multiple of 5.
    let sum = 0;
    for (let index = 0; index < number.length; index += 1) {
      sum += number.charCodeAt(index) - 48;
    }
    valid = sum % 5 === 0;
  } else {
    valid = luhn(number);
  }
  return valid ? null : 'invalid_siret';
}

function result(kind, valid, reason, normalized, siren = null, siret = null, vat = null) {
  return { kind, valid, reason, normalized, siren, siret, vat };
}

/**
 * Detect a SIREN, a SIRET or a French VAT number and check it. Never throws for
 * a bad input: the reason says what is wrong.
 */
function check(value) {
  let number;
  try {
    number = clean(value);
  } catch (error) {
    if (error instanceof TypeError || error instanceof RangeError) {
      return result(null, false, 'invalid_format', null);
    }
    throw error;
  }

  if (SIREN.test(number)) {
    if (!luhn(number)) {
      return result('siren', false, 'invalid_siren', number);
    }
    return result('siren', true, 'ok', number, number, null, 'FR' + vatKey(number) + number);
  }

  if (SIRET.test(number)) {
    const reason = siretReason(number);
    if (reason === 'invalid_siren') {
      return result('siret', false, reason, number);
    }
    const siren = number.slice(0, 9);
    const vat = 'FR' + vatKey(siren) + siren;
    if (reason !== null) {
      return result('siret', false, reason, number, siren, null, vat);
    }
    return result('siret', true, 'ok', number, siren, number, vat);
  }

  const match = VAT.exec(number);
  if (match !== null) {
    const key = match[1];
    const digits = match[2];
    if (!TWO_DIGITS.test(key)) {
      return result('vat', null, 'vat_key_unverifiable', number);
    }
    // Monaco companies have French VAT numbers whose 9 digits start with 000
    // and are not a SIREN: only the key can be checked.
    const monaco = digits.startsWith('000');
    if (!monaco && !luhn(digits)) {
      return result('vat', false, 'invalid_siren', number);
    }
    const siren = monaco ? null : digits;
    const expected = 'FR' + vatKey(digits) + digits;
    if (number !== expected) {
      return result('vat', false, 'vat_key_mismatch', number, siren, null, expected);
    }
    return result('vat', true, 'ok', number, siren, null, number);
  }

  return result(null, false, 'invalid_format', number);
}

/** true for a 9-digit SIREN whose check digit is right. */
function isSiren(value) {
  const checked = check(value);
  return checked.kind === 'siren' && checked.valid === true;
}

/** true for a 14-digit SIRET whose check digits are right (La Poste included). */
function isSiret(value) {
  const checked = check(value);
  return checked.kind === 'siret' && checked.valid === true;
}

/** true or false for a French VAT number; null when its key has a letter. */
function isVat(value) {
  const checked = check(value);
  return checked.kind === 'vat' ? checked.valid : false;
}

/**
 * The French VAT number of a SIREN or a SIRET (a valid VAT number comes back as
 * is). Throws InvalidNumberError, whose reason property holds the reason code.
 */
function vatNumber(value) {
  const checked = check(value);
  if (checked.valid === true && checked.vat !== null) {
    return checked.vat;
  }
  throw new InvalidNumberError(checked.reason);
}

module.exports = { version, InvalidNumberError, clean, isSiren, isSiret, isVat, vatNumber, check };
