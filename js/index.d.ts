export type Kind = 'siren' | 'siret' | 'vat';

export type Reason =
  | 'ok'
  | 'invalid_format'
  | 'invalid_siren'
  | 'invalid_siret'
  | 'vat_key_mismatch'
  | 'vat_key_unverifiable';

export interface CheckResult {
  /** 'siren', 'siret' or 'vat'; null when the input is none of them. */
  kind: Kind | null;
  /** true or false; null when the VAT key has a letter (only VIES can tell). */
  valid: boolean | null;
  reason: Reason;
  /** The cleaned input; null when the input is not a string or a non-negative integer. */
  normalized: string | null;
  /** The SIREN, when the number contains a valid one (null for Monaco numbers and VAT keys with a letter). */
  siren: string | null;
  /** The SIRET, when the input is a valid SIRET. */
  siret: string | null;
  /** The French VAT number; for a wrong VAT key, the number with the right key. */
  vat: string | null;
}

export declare const version: string;

export declare class InvalidNumberError extends Error {
  readonly reason: Exclude<Reason, 'ok'>;
  constructor(reason: Exclude<Reason, 'ok'>);
}

/** Removes spaces, dots, dashes and underscores; upper-cases ASCII letters. */
export declare function clean(value: string | number | bigint): string;

/** Detects a SIREN, a SIRET or a French VAT number and checks it. Never throws for a bad input. */
export declare function check(value: unknown): CheckResult;

export declare function isSiren(value: unknown): boolean;

export declare function isSiret(value: unknown): boolean;

/** null when the VAT key has a letter: only VIES can tell. */
export declare function isVat(value: unknown): boolean | null;

/** The French VAT number for a SIREN, a SIRET or a VAT number. Throws InvalidNumberError when there is none. */
export declare function vatNumber(value: unknown): string;
