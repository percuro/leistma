import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import type { Outlook } from '../../lib/types';
import { freeLines } from './free-lines';

/** The household's reckoning, and what is left of it until payday. A tap shows it to the cent. */
export function FreeCard({ outlook, onOpen }: { outlook: Outlook & { free: NonNullable<Outlook['free']> }; onOpen: () => void }) {
  const { today: d } = useT();
  const format = useFormat();
  const { free, until_payday: payday, days, until, known_on: known } = outlook;
  const missing = free.free_cents < 0;
  const word = missing ? d.missing(payday) : d.free(payday);
  const left = d.until(days, format.dayMonth(until));
  return (
    <section className="card feature sum" aria-label={word}>
      <div className="count">
        <dl>{freeLines(outlook, d, format).map(({ name, cents }) => <div key={name}><dt>{name}</dt><dd className="amt">{format.euros(cents)}</dd></div>)}</dl>
        <div className="stroke" />
      </div>
      <div className="left">
        <p className="word">{word}</p>
        <p className="fig"><b>{format.number(Math.abs(Math.round(free.free_cents / 100)))}</b><small>€</small></p>
        <p className="sub">{missing || days === 1 ? `${left}.` : `${left}, ${d.perDay(format.euros(free.per_day_cents))}.`}</p>
        <p className="sub">{missing ? d.shopping : d.living}{known && ` ${d.balanceOf(format.dayMonth(known))}`}</p>
        {outlook.contracts === 0 && <p className="sub">{d.noContracts}</p>}
      </div>
      <button type="button" className="cover" onClick={onOpen} aria-label={d.freeOpens} />
    </section>
  );
}
