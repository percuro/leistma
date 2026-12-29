import type { Format } from '../../lib/format';
import type { Messages } from '../../i18n';
import { daysBetween } from '../../lib/dates';
import type { Outlook } from '../../lib/types';

/** A balance this many days old still counts as today's, as on the server. */
const FRESH = 3;

/** After so many days what was spent since is more guess than reckoning: time for a new file or a look into the bank's app. */
const OLD = 14;

/** The everyday account whose balance is known least far, if that is long ago. */
export function oldBalance({ accounts, today }: Outlook): { account_id: number; known_on: string } | null {
  let oldest: { account_id: number; known_on: string } | null = null;
  for (const { account_id, known_on } of accounts) {
    if (known_on !== null && daysBetween(known_on, today) > OLD && (oldest === null || known_on < oldest.known_on)) oldest = { account_id, known_on };
  }
  return oldest;
}

/** The lines of the reckoning; what is nothing is left out, but never the balance itself. */
export function freeLines({ free, accounts, today, known_on: known }: Outlook, d: Messages['today'], format: Format): { name: string; cents: number }[] {
  if (!free) return [];
  const old = known !== null && daysBetween(known, today) > FRESH ? format.dayMonth(known) : null;
  const counted = accounts.filter((account) => account.amount_cents !== null).length;
  return [
    { name: d.onAccounts(counted, old), cents: free.on_accounts_cents },
    { name: d.since(old), cents: free.since_contracts_cents + free.since_spending_cents },
    { name: d.due, cents: free.due_cents },
    { name: d.income, cents: free.income_cents },
    { name: d.reserve, cents: free.reserve_cents },
    { name: d.buffer, cents: free.buffer_cents },
  ].filter(({ cents }, index) => index === 0 || cents !== 0);
}
