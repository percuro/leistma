import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { AmountField } from '../../components/AmountField';
import { CategoryChips } from '../../components/CategoryChoice';
import { categoryIcon } from '../../components/category-icons';
import { useFeedback } from '../../components/feedback-context';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useCategories, useContracts, useMoneyChange } from '../../hooks/useMoney';
import { useSession } from '../../hooks/useSession';
import { useSortBookings } from '../../hooks/useSortBookings';
import { useI18n, useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import { payeeOf } from '../../lib/booking';
import { daysBetween, nextMonthly } from '../../lib/dates';
import { readCents, writeCents } from '../../lib/money';
import type { Booking } from '../../lib/types';
import { newDraft } from '../fixed/contract-draft';
import { NewContract } from '../fixed/ContractForm';
import { nameOf, type AccountsProps } from './account-names';
import { DirectionChoice, type Direction } from './DirectionChoice';
import { ShareForm, SharePart } from './ShareBooking';

interface BookingSheetProps extends AccountsProps {
  booking: Booking;
  /** More than one person lives here */
  shared: boolean;
  onChange: (booking: Booking) => void;
  onClose: () => void;
}

const patch = (id: number, values: Partial<Booking>) => apiFetch<Booking>(`/v1/bookings/${id}`, { method: 'PATCH', body: JSON.stringify(values) });

/** One booking: its category first, then a note, what the bank wrote, and the way to remove it. */
export function BookingSheet({ booking, accounts, shared, onChange, onClose }: BookingSheetProps) {
  const t = useT();
  const { bookings: b, money: m } = t;
  const format = useFormat();
  const { today } = useSession();
  const { lang } = useI18n();
  const [mode, setMode] = useState<'view' | 'edit' | 'contract' | 'share'>('view');
  const back = () => setMode('view');
  const payee = payeeOf(booking, m.noPayee);
  if (mode === 'contract') {
    const start = {
      ...newDraft(booking.account_id, nextMonthly(booking.booked_on, today)),
      direction: booking.amount_cents < 0 ? 'out' as const : 'in' as const, amount: writeCents(Math.abs(booking.amount_cents), lang), name: payeeOf(booking, '').slice(0, 80),
    };
    return (
      <Sheet name={payee} title={t.fixed.fromBooking} text={b.regularText} onClose={onClose}>
        <NewContract start={start} bookingId={booking.id} accounts={accounts} shared={shared} onDone={back} onCancel={back} />
      </Sheet>
    );
  }
  if (mode === 'share') {
    return (
      <Sheet name={payee} title={t.sharing.share} text={`${format.longYear(booking.booked_on)} · ${format.amount(Math.abs(booking.amount_cents))}`} onClose={onClose}>
        <ShareForm booking={booking} onCancel={back} onDone={(changed) => {
          onChange(changed);
          back();
        }} />
      </Sheet>
    );
  }
  return (
    <Sheet name={nameOf(accounts, booking.account_id)} title={payee} text={`${format.longYear(booking.booked_on)} · ${format.amount(booking.amount_cents)}`} onClose={onClose}>
      {mode === 'edit' ? (
        <EditBooking booking={booking} onDone={(changed) => {
          if (changed) onChange(changed);
          back();
        }} />
      ) : (
        <>
          <CategoryPart booking={booking} onChange={onChange} />
          <NotePart booking={booking} onChange={onChange} />
          <ContractPart booking={booking} onAdd={() => setMode('contract')} />
          <SharePart booking={booking} onShare={() => setMode('share')} onChange={onChange} />
          <Details booking={booking} />
          <RemovePart booking={booking} onClose={onClose}>
            {booking.by_hand && <button type="button" className="button" onClick={() => setMode('edit')}>{b.edit}</button>}
          </RemovePart>
        </>
      )}
    </Sheet>
  );
}

type PartProps = Pick<BookingSheetProps, 'booking' | 'onChange'>;

function CategoryPart({ booking, onChange }: PartProps) {
  const b = useT().bookings;
  const { toast } = useFeedback();
  const { categories } = useCategories();
  const [choosing, setChoosing] = useState(booking.category === null);
  const sort = useSortBookings(({ category }) => {
    onChange({ ...booking, category, category_source: 'manual' });
    setChoosing(false);
  });
  const again = useMoneyChange(() => patch(booking.id, { category: null }), (changed) => {
    onChange(changed);
    setChoosing(false);
    toast(b.sortedItself);
  });
  const busy = sort.isPending || again.isPending;
  const error = sort.error ?? again.error;
  return (
    <section className="form">
      <div className="row">
        <span className="row-icon">{categoryIcon(booking.category)}</span>
        <span className="main">
          <span className="title">{categories.nameOf(booking.category)}</span>
          {booking.category_source && <span className="meta">{b.sources[booking.category_source]}</span>}
        </span>
        {!choosing && <button type="button" className="button small" onClick={() => setChoosing(true)}>{b.change}</button>}
      </div>
      {choosing && (
        <>
          <CategoryChips cents={booking.amount_cents} value={booking.category} disabled={busy} onChoose={(category) => sort.mutate({ ids: [booking.id], category })} />
          {booking.category_source === 'manual' && (
            <button type="button" className="button quiet" disabled={busy} onClick={() => again.mutate()}>{b.sortItself}</button>
          )}
        </>
      )}
      {error && <p className="error m-0" role="alert">{errorText(error)}</p>}
    </section>
  );
}

function NotePart({ booking, onChange }: PartProps) {
  const t = useT();
  const { toast } = useFeedback();
  const [note, setNote] = useState(booking.note);
  const save = useMoneyChange(() => patch(booking.id, { note }), (changed) => {
    onChange(changed);
    toast(t.common.saved);
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };
  return (
    <form className="aside form" onSubmit={submit}>
      <label className="field">
        <span>{t.common.note}</span>
        <input value={note} maxLength={500} onChange={(event) => setNote(event.target.value)} />
      </label>
      {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
      {note.trim() !== booking.note && <button type="submit" className="button primary" disabled={save.isPending}>{t.common.save}</button>}
    </form>
  );
}

/** So far back a contract names its payments; what is older starts none any more. */
const RECENT = 400;

/** A booking that will come again becomes a contract; one that belongs to a contract leads there. */
function ContractPart({ booking, onAdd }: { booking: Booking; onAdd: () => void }) {
  const b = useT().bookings;
  const { today } = useSession();
  const { data } = useContracts();
  if (!data || daysBetween(booking.booked_on, today) > RECENT) return null;
  const contract = data.contracts.find((found) => found.payments.some((payment) => payment.booking_id === booking.id));
  if (contract) return <div className="aside"><Link className="button" to={`/fixed?open=contract-${contract.id}`} viewTransition>{b.toContract}</Link></div>;
  return <div className="aside"><button type="button" className="button" onClick={onAdd}>{b.regular}</button></div>;
}

function Details({ booking }: { booking: Booking }) {
  const b = useT().bookings;
  const format = useFormat();
  const { trade } = booking;
  const lines = [
    [b.purpose, booking.purpose],
    [b.iban, booking.counterparty_iban],
    [b.valueOn, booking.value_on && booking.value_on !== booking.booked_on && format.date(booking.value_on)],
    [b.type, booking.booking_type],
    [b.trade, trade && `${b.tradeShares(format.decimal(Number(trade.shares), 4), trade.name)} (${trade.isin})`],
  ].filter((line): line is [string, string] => !!line[1]);
  if (booking.by_hand) return <p className="sub">{b.typedIn}</p>;
  if (lines.length === 0) return null;
  return (
    <section className="aside">
      <h3>{b.details}</h3>
      <dl className="facts">
        {lines.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
      </dl>
    </section>
  );
}

function RemovePart({ booking, onClose, children }: { booking: Booking; onClose: () => void; children: React.ReactNode }) {
  const b = useT().bookings;
  const { confirm, toast } = useFeedback();
  const restore = useMoneyChange(() => apiFetch(`/v1/bookings/${booking.id}/restore`, { method: 'POST' }), () => toast(b.restored));
  const remove = useMoneyChange(() => apiFetch<{ restorable: boolean }>(`/v1/bookings/${booking.id}`, { method: 'DELETE' }), ({ restorable }) => {
    onClose();
    toast(b.removed, restorable ? [{ label: b.restore, onClick: () => restore.mutate(undefined, { onError: (error) => toast(errorText(error)) }) }] : undefined);
  });
  const ask = async () => {
    if (await confirm(booking.by_hand ? b.confirmRemoveTyped : b.confirmRemove, { confirmLabel: b.remove, danger: true })) remove.mutate();
  };
  return (
    <div className="aside">
      {remove.isError && <p className="error" role="alert">{errorText(remove.error)}</p>}
      <div className="button-row">
        {children}
        <button type="button" className="button danger" disabled={remove.isPending} onClick={() => void ask()}>{b.remove}</button>
      </div>
    </div>
  );
}

/** Only what was typed in: what the bank wrote stays as it is. */
function EditBooking({ booking, onDone }: { booking: Booking; onDone: (changed: Booking | null) => void }) {
  const t = useT();
  const { bookings: b, money: m } = t;
  const { lang } = useI18n();
  const { today } = useSession();
  const [direction, setDirection] = useState<Direction>(booking.amount_cents < 0 ? 'out' : 'in');
  const [amount, setAmount] = useState(writeCents(Math.abs(booking.amount_cents), lang));
  const [day, setDay] = useState(booking.booked_on);
  const [counterparty, setCounterparty] = useState(booking.counterparty);
  const [purpose, setPurpose] = useState(booking.purpose);
  const save = useMoneyChange((values: Partial<Booking>) => patch(booking.id, values), onDone);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const cents = readCents(amount);
    if (cents === null) return;
    save.mutate({ amount_cents: direction === 'out' ? -Math.abs(cents) : Math.abs(cents), booked_on: day, counterparty, purpose });
  };
  return (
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
        <input value={counterparty} maxLength={200} onChange={(event) => setCounterparty(event.target.value)} />
      </label>
      <label className="field">
        <span>{b.purpose}</span>
        <input value={purpose} maxLength={2000} onChange={(event) => setPurpose(event.target.value)} />
      </label>
      {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={save.isPending}>{t.common.save}</button>
        <button type="button" className="button quiet" onClick={() => onDone(null)}>{t.common.cancel}</button>
      </div>
    </form>
  );
}
