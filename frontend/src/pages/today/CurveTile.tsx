import { useState, type PointerEvent } from 'react';
import { CurveIcon } from '../../components/MoneyIcons';
import { Tile } from '../../components/Tile';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { isWorthSaying, roughly } from '../../lib/rounding';
import type { Outlook } from '../../lib/types';

/** The everyday accounts together, day by day: what is known, then what is expected. A finger reads off a day. */
export function CurveTile({ outlook, order }: { outlook: Outlook; order: number }) {
  const { today: d } = useT();
  const format = useFormat();
  const [at, setAt] = useState<number | null>(null);
  const { curve, low, today, daily_cents: daily } = outlook;
  const last = curve.length - 1;
  const [first, end] = [curve[0], curve[last]];
  const now = Math.max(curve.findIndex((point) => point.day === today), 0);
  const known = curve.findLastIndex((point) => point.known);
  const amounts = curve.map((point) => point.amount_cents);
  // From nothing upwards: how much is there is the height, not only the change
  const [bottom, top] = [Math.min(0, ...amounts), Math.max(0, ...amounts)];
  const span = (top - bottom || 100) * 1.08;
  const x = (index: number) => (index / last) * 100;
  const y = (cents: number) => 100 - ((cents - bottom) / span) * 100;
  const path = (from: number, to: number) => `M${curve.slice(from, to + 1).map((point, index) => `${x(from + index).toFixed(2)} ${y(point.amount_cents).toFixed(2)}`).join('L')}`;
  // At the first and the last day the dot stays whole
  const place = (index: number) => ({ left: `clamp(4.5px, ${x(index).toFixed(2)}%, calc(100% - 4.5px))`, top: `${y(amounts[index]).toFixed(2)}%` });
  const point = (event: PointerEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    setAt(Math.min(last, Math.max(0, Math.round(((event.clientX - box.left) / box.width) * last))));
  };
  const lowest = low && low.day !== today ? d.low(format.euros(roughly(low.amount_cents)), format.dayMonth(low.day)) : d.lowNow;
  const words = (index: number) => {
    const { day, amount_cents: cents, known: sure } = curve[index];
    return d.at(format.dayMonth(day), format.euros(sure ? cents : roughly(cents)), sure);
  };
  const expected = [outlook.contracts > 0 && d.expectedDue, outlook.until_payday && d.expectedPayday, isWorthSaying(daily) && d.expectedDaily(format.euros(daily))].filter((part) => part !== false);
  return (
    <Tile className="full" title={d.curve(outlook.accounts.filter((account) => account.amount_cents !== null).length, format.dayMonth(end.day))} icon={<CurveIcon />} order={order}>
      <div className="curve" role="img" aria-label={`${d.curveWords(format.dayMonth(first.day), format.dayMonth(end.day), words(Math.max(known, 0)))} ${lowest}`}
        onPointerMove={point} onPointerDown={point} onPointerLeave={() => setAt(null)}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          <path className="area" d={`${path(0, last)}L100 ${y(0).toFixed(2)}L0 ${y(0).toFixed(2)}Z`} />
          {bottom < 0 && <path className="cross" d={`M0 ${y(0).toFixed(2)}H100`} />}
          {at !== null && <path className="cross" d={`M${x(at).toFixed(2)} 0V100`} />}
          {known > 0 && <path className="known" d={path(0, known)} />}
          {known < last && <path className="coming" d={path(Math.max(known, 0), last)} />}
        </svg>
        {low && low.day !== today && at === null && <span className="dot" style={place(curve.findIndex(({ day }) => day === low.day))} />}
        <span className="dot on" style={place(at ?? now)} />
      </div>
      <div className="days" aria-hidden="true"><span>{format.dayMonth(first.day)}</span><span>{format.dayMonth(end.day)}</span></div>
      <div>
        <p className="readout">{at === null ? lowest : words(at)}</p>
        {expected.length > 0 && <p className="sub">{d.expected} {format.list(expected)}.</p>}
      </div>
    </Tile>
  );
}
