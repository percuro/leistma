import { useState, type PointerEvent } from 'react';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import type { MoneyAccount, Wealth } from '../../lib/types';

interface TrendProps {
  wealth: Wealth;
  accounts: MoneyAccount[];
}

/** Everything together: the sum, how it went over a year, and what the line cannot know. */
export function Trend({ wealth, accounts }: TrendProps) {
  const w = useT().wealth;
  const format = useFormat();
  const [at, setAt] = useState<number | null>(null);
  const { months, joined, total_cents: total } = wealth;
  const last = months.length - 1;
  const monthName = (index: number) => (index === last ? w.now : format.month(months[index].day));
  // An account that joined later makes a jump: compared is only with the time since the last one did
  const latest = joined.reduce((day, account) => (account.day > day ? account.day : day), '');
  const base = months.findIndex((month) => month.day >= latest);
  let words = '';
  if (at !== null) words = at === last ? `${w.now}: ${format.euros(total)}` : w.monthEnd(monthName(at), format.euros(months[at].total_cents));
  else if (base >= 0 && base < last) {
    const change = Math.round(total / 100) - Math.round(months[base].total_cents / 100);
    const month = monthName(base);
    if (change === 0) words = w.same(month);
    else words = change > 0 ? w.more(format.euros(change * 100), month) : w.less(format.euros(-change * 100), month);
  }
  return (
    <section className="tile full wealth-sum" aria-label={w.total}>
      <div className="headline">
        <p className="fig"><b>{format.number(Math.round(total / 100))}</b><small>€</small></p>
        {words && <p className="sub">{words}</p>}
      </div>
      {last > 0 && <Line wealth={wealth} at={at} onPoint={setAt} name={monthName} />}
      <Notes wealth={wealth} accounts={accounts} />
      {last > 0 && (
        <details>
          <summary>{w.months}</summary>
          <dl className="facts">
            {months.map((month, index) => <div key={month.day}><dt>{monthName(index)}</dt><dd>{format.euros(month.total_cents)}</dd></div>).reverse()}
          </dl>
        </details>
      )}
    </section>
  );
}

interface LineProps {
  wealth: Wealth;
  at: number | null;
  onPoint: (index: number | null) => void;
  name: (index: number) => string;
}

function Line({ wealth: { months }, at, onPoint, name }: LineProps) {
  const w = useT().wealth;
  const format = useFormat();
  const last = months.length - 1;
  const values = months.map((month) => month.total_cents);
  const [low, high] = [Math.min(...values), Math.max(...values)];
  // Never a flat line at the edge, and a small change does not look like a cliff
  const room = Math.max((high - low) * 0.12, Math.abs(high) * 0.02, 100);
  const x = (index: number) => (index / last) * 96 + 2;
  const y = (value: number) => 100 - ((value - low + room) / (high - low + 2 * room)) * 100;
  const points = values.map((value, index) => `${x(index).toFixed(2)} ${y(value).toFixed(2)}`);
  const point = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const share = ((event.clientX - box.left) / box.width) * 100;
    onPoint(Math.min(last, Math.max(0, Math.round(((share - 2) / 96) * last))));
  };
  const shown = at ?? last;
  return (
    <>
      <svg className="trend" viewBox="0 0 100 100" preserveAspectRatio="none" role="img"
        aria-label={w.trend(name(0), format.euros(values[0]), name(last), format.euros(values[last]))}
        onPointerMove={point} onPointerDown={point} onPointerLeave={() => onPoint(null)}>
        {at !== null && <path className="cross" d={`M${x(at).toFixed(2)} 0V100`} />}
        <path className="line" d={`M${points.join('L')}`} />
        <path className="end" d={`M${points[shown]}h0`} />
      </svg>
      <div className="days" aria-hidden="true"><span>{name(0)}</span><span>{name(last)}</span></div>
    </>
  );
}

function Notes({ wealth: { joined, unknown }, accounts }: TrendProps) {
  const w = useT().wealth;
  const format = useFormat();
  const names = (ids: number[]) => format.list(ids.map((id) => accounts.find((account) => account.id === id)?.name ?? '').filter(Boolean));
  const byDay = new Map<string, number[]>();
  for (const { account_id: id, day } of joined) byDay.set(day, [...(byDay.get(day) ?? []), id]);
  if (joined.length + unknown.length === 0) return null;
  return (
    <div className="notes">
      {[...byDay].map(([day, ids]) => <p key={day} className="sub">{w.joined(names(ids), ids.length === 1, format.month(day))}</p>)}
      {unknown.length > 0 && <p className="sub">{w.unknown(names(unknown))}</p>}
    </div>
  );
}
