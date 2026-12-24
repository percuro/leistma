import { useT } from '../../i18n';
import type { MoneyAccount } from '../../lib/types';

interface AccountSelectProps {
  accounts: MoneyAccount[];
  value: number;
  onChange: (id: number) => void;
}

/** Which account; with only one there is nothing to choose. */
export function AccountSelect({ accounts, value, onChange }: AccountSelectProps) {
  const m = useT().money;
  if (accounts.length < 2) return null;
  return (
    <label className="field">
      <span>{m.account}</span>
      <select value={value} onChange={(event) => onChange(Number(event.target.value))}>
        {accounts.map((account) => <option key={account.id} value={account.id}>{account.name}</option>)}
      </select>
    </label>
  );
}
