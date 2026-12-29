import type { Outlook } from '../../lib/types';

/** The three steps to the number: an account, its balance, and what goes off and comes in regularly. */
export const stepsDone = ({ accounts, free, contracts }: Outlook): boolean[] => [accounts.length > 0, free !== null, contracts > 0];
