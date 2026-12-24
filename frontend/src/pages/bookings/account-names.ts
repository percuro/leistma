import type { MoneyAccount } from '../../lib/types';

export interface AccountsProps {
  /** Those whose bookings the person reads */
  accounts: MoneyAccount[];
}

export const nameOf = (accounts: MoneyAccount[], id: number) => accounts.find((account) => account.id === id)?.name ?? '';
