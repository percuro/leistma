import type { MoneyAccount } from '../../lib/types';

interface AccountChecksProps {
  legend: string;
  accounts: MoneyAccount[];
  chosen: number[];
  /** Below the name: the balance, or why there is none */
  hint: (account: MoneyAccount) => string;
  onChange: (ids: number[]) => void;
}

/** Which accounts count for a sum. */
export function AccountChecks({ legend, accounts, chosen, hint, onChange }: AccountChecksProps) {
  return (
    <fieldset className="plain">
      <legend>{legend}</legend>
      {accounts.map((account) => (
        <label key={account.id} className="check">
          <input type="checkbox" checked={chosen.includes(account.id)}
            onChange={(event) => onChange(event.target.checked ? [...chosen, account.id] : chosen.filter((id) => id !== account.id))} />
          <span>{account.name}<span className="hint">{hint(account)}</span></span>
        </label>
      ))}
    </fieldset>
  );
}
