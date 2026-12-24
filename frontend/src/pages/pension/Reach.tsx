import type { CSSProperties, ReactNode } from 'react';
import { BookIcon, ChartIcon, ShieldIcon, UsersIcon } from '../../components/Icons';
import { CurveIcon, SunsetIcon } from '../../components/MoneyIcons';
import { seriesStyle, type Series } from '../../components/series';
import { useFormat } from '../../hooks/useFormat';
import { useI18n, useT } from '../../i18n';
import { writeScaled } from '../../lib/numbers';
import { isWorthSaying } from '../../lib/rounding';
import type { Pension, PensionAge } from '../../lib/types';
import { Line } from './Line';
import { highestOf, usePensionWords } from './words';

type Part = 'statutory' | 'company' | 'subsidised' | 'own';

/** Always in this order, from the ground up, each with its colour whatever else there is. */
const PARTS: { part: Part; series: Series; icon: ReactNode }[] = [
  { part: 'statutory', series: 1, icon: <BookIcon /> },
  { part: 'company', series: 2, icon: <UsersIcon /> },
  { part: 'subsidised', series: 3, icon: <ShieldIcon /> },
  { part: 'own', series: 4, icon: <ChartIcon /> },
];

const PLOT_REM = 13;
/** Room above the line of need for its label */
const ABOVE = 1.18;

interface ReachProps {
  pension: Pension;
  chosen: PensionAge;
  onChoose: (age: number) => void;
  /** Only for oneself: where to say what is needed */
  onNeed?: () => void;
}

/** Is it enough? One column for each age at which work could end, and the line of what is needed. */
export function Reach({ pension, chosen, onChoose, onNeed }: ReachProps) {
  const p = useT().pension;
  const format = useFormat();
  const words = usePensionWords();
  const { need_cents: need } = chosen;
  const top = Math.max(...pension.ages.map(highestOf), (need ?? 0) * ABOVE, 1);
  const rem = (cents: number) => (cents * PLOT_REM) / top;
  const lasts = pension.assumptions && String(pension.assumptions.last_age);
  return (
    <section className="tile full reach-tile">
      <div className="tile-head"><SunsetIcon /><span>{p.start}</span></div>
      <div aria-live="polite">
        <p className="answer">{words.answer(chosen)}</p>
        <p className="sub">
          {need === null ? p.netOnly : p.net(words.between(chosen.low_cents, chosen.high_cents))}{' '}
          {need !== null && (need < (pension.need_cents ?? need) ? p.withRelief : p.withNeed)(format.euros(need))}
        </p>
      </div>
      {need === null && onNeed && <div className="button-row"><button type="button" className="button" onClick={onNeed}>{p.addNeed}</button></div>}
      <div className="reach" style={{ '--unit': `${rem(1)}rem`, '--at': `${rem(need ?? 0)}rem` } as CSSProperties}>
        <ul className="columns" aria-label={p.ages}>
          {pension.ages.map((at) => {
            const spoken = p.ageWords(String(at.age), words.between(at.low_cents, at.high_cents));
            const more = at.high_cents - at.low_cents;
            return (
              <li key={at.age} title={spoken}>
                <div className="stack">
                  {PARTS.filter(({ part }) => at.parts[`${part}_cents`] > 0).map(({ part, series }) => <i key={part} style={{ '--v': at.parts[`${part}_cents`], ...seriesStyle(series) } as CSSProperties} />)}
                  {more > 0 && <i className="maybe" style={{ '--v': more } as CSSProperties} />}
                </div>
                <div className="axis"><button type="button" aria-label={spoken} aria-pressed={at.age === chosen.age} onClick={() => onChoose(at.age)}>{at.age}</button></div>
              </li>
            );
          })}
        </ul>
        {need !== null && <div className="need" aria-hidden="true"><span>{p.needShort}<br />{format.euros(need)}</span></div>}
      </div>
      {lasts && <p className="sub">{p.allNet(lasts)}</p>}
    </section>
  );
}

/** Where the money comes from at the chosen age; the legend of the columns as well. */
export function Sources({ pension, chosen }: { pension: Pension; chosen: PensionAge }) {
  const p = useT().pension;
  const { lang } = useI18n();
  const words = usePensionWords();
  const lasts = String(pension.assumptions?.last_age ?? '');
  const more = chosen.high_cents - chosen.low_cents;
  const meta: Record<Part, string> = {
    statutory: statutory(),
    company: p.companyText,
    subsidised: p.subsidisedText,
    own: chosen.savings_cents ? p.savedThen(words.about(chosen.savings_cents), lasts) : p.companyText,
  };
  return (
    <ul className="group" aria-label={p.sources(String(chosen.age))}>
      {PARTS.filter(({ part }) => isWorthSaying(chosen.parts[`${part}_cents`])).map(({ part, series, icon }) => (
        <Line key={part} icon={icon} title={p.parts[part]} value={meta[part]} mark={{ className: 'series-mark', style: seriesStyle(series) }}
          badge={<span className="amt">{words.about(chosen.parts[`${part}_cents`])}</span>} />
      ))}
      {isWorthSaying(more) && <Line icon={<CurveIcon />} title={p.goodCase} value={p.goodCaseText} mark={{ className: 'series-mark other' }} badge={<span className="amt">+{words.about(more)}</span>} />}
    </ul>
  );

  function statutory() {
    const { pension_age_months: starts, pension_change: change, age } = chosen;
    const at = p.atAge(Math.floor(starts / 12), starts % 12);
    const percent = writeScaled(Math.abs(change), 10, lang);
    const text = change === 0 ? p.plain(at) : (change < 0 ? p.lower : p.higher)(at, percent);
    // Work ends before it starts: the amount is less than the letter says, because the years before count as well
    return starts > age * 12 ? `${text}, ${p.spread}` : text;
  }
}
