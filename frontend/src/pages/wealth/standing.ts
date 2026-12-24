import { readCents } from '../../lib/money';
import type { AccountKind } from '../../lib/types';

/** How much there is, as a form asks for it: a loan is a debt by itself, for others a check says so. */
export interface StandingInput {
  text: string;
  minus: boolean;
}

export const canBeOverdrawn = (kind: AccountKind) => kind === 'giro' || kind === 'credit_card';

/** Null for an empty or wrong amount. */
export function standingCents(kind: AccountKind, { text, minus }: StandingInput): number | null {
  const cents = readCents(text);
  if (cents === null || cents === 0) return cents;
  return kind === 'loan' || (minus && canBeOverdrawn(kind)) ? -Math.abs(cents) : cents;
}
