import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useFeedback } from '../../components/feedback-context';
import { queryState } from '../../components/queryState';
import { useFormat } from '../../hooks/useFormat';
import { useMeta } from '../../hooks/useMeta';
import { useMoneyChange } from '../../hooks/useMoney';
import { useSharing } from '../../hooks/useSharing';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import { payeeOf } from '../../lib/booking';
import type { Booking, SharedBooking } from '../../lib/types';

const MAX_TITLE = 120;

/** Money spent can go to teilma, where the others see it; what is there already says so. */
export function SharePart({ booking, onShare, onChange }: { booking: Booking; onShare: () => void; onChange: (booking: Booking) => void }) {
  const s = useT().sharing;
  const format = useFormat();
  const on = !!useMeta().data?.teilma_url;
  const { shared } = booking;
  if (shared) {
    return (
      <section className="aside">
        <h3>{s.inTeilma}</h3>
        {!shared.mine && <p className="m-0">{s.byOther(shared.by, format.date(shared.sent_on))}</p>}
        {shared.mine && (shared.arrived ? <Arrived shared={shared} on={on} onShare={onShare} /> : <Unanswered booking={booking} on={on} onChange={onChange} />)}
      </section>
    );
  }
  if (!on || booking.amount_cents >= 0) return null;
  return <div className="aside"><button type="button" className="button" onClick={onShare}>{s.share}</button></div>;
}

function Arrived({ shared, on, onShare }: { shared: SharedBooking; on: boolean; onShare: () => void }) {
  const s = useT().sharing;
  const format = useFormat();
  const { currency, my_share_cents: mine } = shared;
  return (
    <>
      <p>
        {s.sent(shared.title ?? '', shared.group_name ?? '', format.date(shared.sent_on))}
        {currency !== null && mine !== null && ` ${s.myShare(format.money(mine, currency))}`}
      </p>
      <div className="button-row">
        {shared.url && <a className="button" href={`${shared.url}?via=provider`}>{s.show}</a>}
        {on && <button type="button" className="button quiet" onClick={onShare}>{s.again}</button>}
      </div>
    </>
  );
}

/** No answer came: sent once more, the same goes there, and teilma enters it only once. */
function Unanswered({ booking, on, onChange }: { booking: Booking; on: boolean; onChange: (booking: Booking) => void }) {
  const s = useT().sharing;
  const { toast } = useFeedback();
  const retry = useMoneyChange(() => apiFetch<Booking>(`/v1/bookings/${booking.id}/share/retry`, { method: 'POST' }), (changed) => {
    onChange(changed);
    toast(changed.shared?.arrived ? s.done(changed.shared.group_name ?? '') : s.stillNoAnswer);
  });
  return (
    <>
      <p>{s.noAnswer}</p>
      {retry.isError && <p className="error" role="alert">{errorText(retry.error)}</p>}
      {on && <button type="button" className="button primary" disabled={retry.isPending} onClick={() => retry.mutate()}>{s.sendAgain}</button>}
    </>
  );
}

/** What teilma gets, before it goes there: the words can be changed, the amount and the day are the booking's. */
export function ShareForm({ booking, onDone, onCancel }: { booking: Booking; onDone: (changed: Booking) => void; onCancel: () => void }) {
  const t = useT();
  const s = t.sharing;
  const { toast } = useFeedback();
  const groups = useSharing();
  const again = !!booking.shared;
  const [chosen, setChosen] = useState<number | null>(null);
  const [title, setTitle] = useState(() => payeeOf(booking, '').trim().slice(0, MAX_TITLE));
  const share = useMoneyChange(
    (group: number) => apiFetch<Booking>(`/v1/bookings/${booking.id}/share`, { method: 'POST', body: JSON.stringify({ group, title: title.trim(), again }) }),
    (changed) => {
      if (changed.shared?.arrived) toast(s.done(changed.shared.group_name ?? ''));
      onDone(changed);
    },
  );
  const waiting = queryState([groups], !!groups.data);
  if (waiting) return waiting;
  const usable = groups.data!.filter((group) => group.readable);
  if (usable.length === 0) {
    return (
      <>
        <p>{groups.data!.length > 0 ? s.enterAgain : s.noGroup}</p>
        <div className="button-row">
          <Link className="button primary" to="/profile?open=teilma" viewTransition>{s.toProfile}</Link>
          <button type="button" className="button quiet" onClick={onCancel}>{t.common.cancel}</button>
        </div>
      </>
    );
  }
  const group = usable.find(({ id }) => id === chosen) ?? usable[0];
  const submit = (event: FormEvent) => {
    event.preventDefault();
    share.mutate(group.id);
  };
  return (
    <form className="form" onSubmit={submit}>
      {again && <p className="notice warn m-0">{s.twice}</p>}
      <label className="field">
        <span>{s.group}</span>
        <select value={group.id} onChange={(event) => setChosen(Number(event.target.value))}>
          {usable.map(({ id, group_name }) => <option key={id} value={id}>{group_name}</option>)}
        </select>
      </label>
      <label className="field">
        <span>{s.words}</span>
        <input value={title} maxLength={MAX_TITLE} required onChange={(event) => setTitle(event.target.value)} />
      </label>
      <p className="subtle small m-0">{s.goesThere(group.payer_name)}</p>
      {share.isError && <p className="error m-0" role="alert">{errorText(share.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={share.isPending || !title.trim()}>{s.send}</button>
        <button type="button" className="button quiet" onClick={onCancel}>{t.common.cancel}</button>
      </div>
    </form>
  );
}
