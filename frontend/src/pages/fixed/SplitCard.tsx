import { useId, type CSSProperties } from 'react';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import { percents } from '../../lib/rounding';
import type { Split } from '../../lib/types';

// Each person keeps the colour, whoever takes part
const COLOURS = ['var(--mark-1)', 'var(--mark-2)', 'var(--series-3)', 'var(--series-4)'];

/** Who carries how much of the household's costs. */
export function SplitCard({ split, onChange }: { split: Split; onChange: () => void }) {
  const { fixed: f } = useT();
  const format = useFormat();
  const id = useId();
  const nothing = split.costs_cents === 0;
  const shown = split.shares.map((share, index) => ({ ...share, colour: COLOURS[index % COLOURS.length] })).filter((share) => share.takes_part);
  const waiting = shown.filter((share) => !share.complete).map((share) => share.name);
  const parts = shown.filter((share) => !!share.share_cents);
  const whole = percents(parts.map((share) => share.share_cents!));
  return (
    <section aria-labelledby={id}>
      <div className="label-row"><h2 className="label" id={id}>{f.split}</h2><button type="button" className="button small quiet" onClick={onChange}>{f.splitChange}</button></div>
      <div className="group pad">
        {nothing && <p className="sub">{f.splitNone}</p>}
        {!nothing && waiting.length > 0 && <p>{f.incomplete(format.list(waiting), split.method)}</p>}
        {!nothing && parts.length > 0 && (
          <>
            <div className="shares" aria-hidden="true">{parts.map((share) => <i key={share.user_id} style={{ '--v': share.share_cents, '--c': share.colour } as CSSProperties} />)}</div>
            <ul className="shares-words">
              {parts.map((share, index) => (
                <li key={share.user_id} style={{ '--c': share.colour } as CSSProperties}>
                  <b>{share.name} {format.euros(share.share_cents!)}</b>
                  <span className="sub">{f.share(format.number(whole[index]))}</span>
                </li>
              ))}
            </ul>
          </>
        )}
        {!nothing && <p className="sub">{f.methodWords[split.method]}{split.left_cents ? ` ${split.left_cents < 0 ? f.lacking(format.euros(-split.left_cents)) : f.left(format.euros(split.left_cents))}` : ''}</p>}
      </div>
    </section>
  );
}
