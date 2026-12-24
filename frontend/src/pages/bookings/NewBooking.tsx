import { useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AmountField } from '../../components/AmountField';
import { CategorySelect } from '../../components/CategoryChoice';
import { useFeedback } from '../../components/feedback-context';
import { Sheet } from '../../components/Sheet';
import { useMoneyChange } from '../../hooks/useMoney';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import { readCents } from '../../lib/money';
import type { Booking } from '../../lib/types';
import type { AccountsProps } from './account-names';
import { AccountSelect } from './AccountSelect';
import { DirectionChoice, type Direction } from './DirectionChoice';

/** By hand: cash above all. The wallet is offered first, else the account the list shows. */
export function NewBooking({ accounts, onClose }: AccountsProps & { onClose: () => void }) {
  const t = useT();
  const { bookings: b, money: m } = t;
  const { toast } = useFeedback();
  const { today } = useSession();
  const [params] = useSearchParams();
  const active = accounts.filter((account) => !account.archived);
  const first = active.find((account) => account.id === Number(params.get('account'))) ?? active.find((account) => account.kind === 'cash') ?? active[0];
  const [account, setAccount] = useState(first?.id ?? 0);
  const [direction, setDirection] = useState<Direction>('out');
  const [amount, setAmount] = useState('');
  const [day, setDay] = useState(today);
  const [counterparty, setCounterparty] = useState('');
  const [category, setCategory] = useState('');
  const [note, setNote] = useState('');
  const add = useMoneyChange(
    (cents: number) =>
      apiFetch<Booking>('/v1/bookings', {
        method: 'POST',
        body: JSON.stringify({ account_id: account, booked_on: day, amount_cents: cents, counterparty, category: category || null, note }),
      }),
    () => {
      toast(b.added);
      onClose();
    },
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const cents = readCents(amount);
    if (cents === null) return;
    add.mutate(direction === 'out' ? -Math.abs(cents) : Math.abs(cents));
  };
  return (
    <Sheet name={b.byHand} title={b.newByHand} fields onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <DirectionChoice value={direction} onChange={setDirection} />
        <div className="grid-2">
          <AmountField label={m.amount} value={amount} onChange={setAmount} required />
          <label className="field">
            <span>{m.day}</span>
            <input type="date" value={day} max={today} onChange={(event) => setDay(event.target.value)} required />
          </label>
        </div>
        <label className="field">
          <span>{b.payee}</span>
          <input value={counterparty} maxLength={200} onChange={(event) => setCounterparty(event.target.value)} required />
        </label>
        <AccountSelect accounts={active} value={account} onChange={setAccount} />
        <CategorySelect label={b.category} value={category} onChange={setCategory} first={b.automatic} />
        <label className="field">
          <span>{t.common.note}</span>
          <input value={note} maxLength={500} onChange={(event) => setNote(event.target.value)} />
        </label>
        {add.isError && <p className="error m-0" role="alert">{errorText(add.error)}</p>}
        <div className="button-row">
          <button type="submit" className="button primary" disabled={add.isPending}>{t.common.save}</button>
          <button type="button" className="button quiet" onClick={onClose}>{t.common.cancel}</button>
        </div>
      </form>
    </Sheet>
  );
}
