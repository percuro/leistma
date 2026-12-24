import { useState, type FormEvent } from 'react';
import { CategorySelect } from '../../components/CategoryChoice';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { monthStart } from '../../lib/dates';
import type { AccountsProps } from './account-names';
import { useFilter } from './useFilter';

/** Which account, category and month the list shows. */
export function FilterSheet({ accounts }: AccountsProps) {
  const { bookings: b, money: m } = useT();
  const format = useFormat();
  const { today } = useSession();
  const [filter, change] = useFilter();
  const [chosen, setChosen] = useState({ account: filter.account, category: filter.category, month: filter.month });
  const months = Array.from({ length: 36 }, (_, back) => monthStart(today, -back).slice(0, 7));
  // From a link: an older one stays a choice
  if (chosen.month && !months.includes(chosen.month)) months.push(chosen.month);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    change(chosen, { open: null });
  };
  return (
    <Sheet name={b.filter} title={b.filterTitle} onClose={() => change({}, { open: null })}>
      <form className="form" onSubmit={submit}>
        <label className="field">
          <span>{m.account}</span>
          <select value={chosen.account} onChange={(event) => setChosen({ ...chosen, account: event.target.value })}>
            <option value="">{b.allAccounts}</option>
            {accounts.map((account) => <option key={account.id} value={account.id}>{account.name}</option>)}
          </select>
        </label>
        <CategorySelect label={b.category} value={chosen.category} onChange={(category) => setChosen({ ...chosen, category })} first={b.allCategories} unsorted />
        <label className="field">
          <span>{b.month}</span>
          <select value={chosen.month} onChange={(event) => setChosen({ ...chosen, month: event.target.value })}>
            <option value="">{b.allMonths}</option>
            {months.map((month) => <option key={month} value={month}>{format.month(`${month}-01`)}</option>)}
          </select>
        </label>
        <button type="submit" className="button primary wide">{b.show}</button>
      </form>
    </Sheet>
  );
}
