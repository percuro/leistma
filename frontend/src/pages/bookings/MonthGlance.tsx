import { useId, useState, type CSSProperties } from 'react';
import { categoryIcon } from '../../components/category-icons';
import { ChevronLeftIcon, ChevronRightIcon } from '../../components/Icons';
import { queryState } from '../../components/queryState';
import { useFormat } from '../../hooks/useFormat';
import { useCategories, useMonth } from '../../hooks/useMoney';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { daysBetween } from '../../lib/dates';

const FIRST = 5;

/** What a month went for, beside what is usual. It grades nothing: more than usual is only longer. */
export function MonthGlance({ onChoose }: { onChoose: (category: string, month: string) => void }) {
  const { bookings: b } = useT();
  const format = useFormat();
  const id = useId();
  const { today } = useSession();
  const { categories } = useCategories();
  const now = today.slice(0, 7);
  const [month, setMonth] = useState(now);
  const [all, setAll] = useState(false);
  const query = useMonth(month);
  const data = query.data;
  if (data && data.months.length === 0) return null;
  const running = month === now;
  const start = `${month}-01`;
  const known = data?.known_on;
  let title = format.month(start);
  if (running) title = known && known >= start && daysBetween(known, today) > 3 ? format.range(start, known) : b.monthUntilNow(format.monthName(start));
  // Months without a booking in between are left out, as in the list
  const others = data?.months ?? [];
  const earlier = others.find((other) => other < month);
  const later = others.findLast((other) => other > month) ?? (month < now ? now : undefined);
  const go = (to: string) => {
    setMonth(to);
    setAll(false);
  };
  const spent = data?.spent ?? [];
  const shown = all ? spent : spent.slice(0, FIRST);
  const top = Math.max(1, ...spent.map((line) => Math.max(line.amount_cents, line.usual_cents ?? 0)));
  const part = (cents: number) => `${Math.max(0, Math.min(100, (cents / top) * 100))}%`;
  return (
    <section aria-labelledby={id}>
      <div className="label-row">
        <h2 className="label" id={id} aria-live="polite">{title}</h2>
        <span className="steps">
          <button type="button" className="icon-button" disabled={!earlier} aria-label={b.monthBefore} onClick={() => earlier && go(earlier)}><ChevronLeftIcon /></button>
          <button type="button" className="icon-button" disabled={!later} aria-label={b.monthAfter} onClick={() => later && go(later)}><ChevronRightIcon /></button>
        </span>
      </div>
      {queryState([query], !!data) ?? (spent.length === 0 ? <p className="subtle">{b.monthNone}</p> : (
        <>
          <ul className="group">
            {shown.map(({ category, amount_cents: cents, usual_cents: usual }) => (
              <li key={category ?? 'none'}>
                <button type="button" className="row wrap" onClick={() => onChoose(category ?? 'none', month)}>
                  <span className="row-icon">{categoryIcon(category)}</span>
                  <span className="main">
                    <span className="title">{categories.nameOf(category)}</span>
                    {usual !== null && <span className="meta">{b.usual(format.euros(usual), running)}</span>}
                  </span>
                  <span className="amt">{format.euros(cents)}</span>
                  <span className="panel">
                    <span className="level" aria-hidden="true">
                      <i style={{ '--value': part(cents) } as CSSProperties} />
                      {usual !== null && <span className="usual" style={{ left: part(usual) }} />}
                    </span>
                  </span>
                </button>
              </li>
            ))}
            {spent.length > shown.length && <li><button type="button" className="row show-more" onClick={() => setAll(true)}>{b.showMore(spent.length - shown.length)}</button></li>}
          </ul>
          <p className="sub">{b.monthSum(format.euros(data!.spent_cents), data!.saved_cents > 0 ? format.euros(data!.saved_cents) : null)}</p>
        </>
      ))}
    </section>
  );
}
