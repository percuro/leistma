import { useId, useState } from 'react';
import { Link } from 'react-router-dom';
import { categoryIcon } from '../../components/category-icons';
import { ClockIcon } from '../../components/Icons';
import { SettingGroup, SettingRow } from '../../components/SettingRow';
import { useDayName } from '../../hooks/useDayName';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import type { Outlook } from '../../lib/types';

const FIRST = 6;

const contractPath = (id: number) => `/fixed?open=contract-${id}`;

/** Contracts that want a decision within the next weeks. */
export function Decisions({ outlook: { notices } }: { outlook: Outlook }) {
  const { today: d } = useT();
  const format = useFormat();
  if (notices.length === 0) return null;
  return (
    <SettingGroup title={d.decide}>
      {notices.map(({ kind, contract_id: id, name, day, otherwise }) => (
        <SettingRow key={`${kind}${id}`} icon={<ClockIcon />} title={name} to={contractPath(id)}
          value={kind === 'cancel' ? d.cancelBy(format.dayMonth(day), otherwise && format.longDate(otherwise)) : d.paidAfterEnd(format.dayMonth(day))} />
      ))}
    </SettingGroup>
  );
}

/** What is booked until payday, and the salary itself. */
export function ComingList({ outlook }: { outlook: Outlook }) {
  const { today: d, bookings: b } = useT();
  const format = useFormat();
  const dayName = useDayName();
  const id = useId();
  const [all, setAll] = useState(false);
  const { coming, today } = outlook;
  if (coming.length === 0) return null;
  const shown = all ? coming : coming.slice(0, FIRST);
  return (
    <section aria-labelledby={id}>
      <h2 className="label" id={id}>{d.coming(outlook.until_payday)}</h2>
      <ul className="group">
        {shown.map((item) => (
          <li key={`${item.contract_id}-${item.day}`}>
            <Link className="row" to={contractPath(item.contract_id)} viewTransition>
              <span className="row-icon">{categoryIcon(item.category)}</span>
              <span className="main">
                <span className="title">{item.name}</span>
                <span className="meta">{item.day <= today ? d.overdue(format.dayMonth(item.day)) : dayName(item.day)}</span>
              </span>
              <span className="amt">{format.euros(item.amount_cents)}</span>
            </Link>
          </li>
        ))}
        {coming.length > shown.length && <li><button type="button" className="row show-more" onClick={() => setAll(true)}>{b.showMore(coming.length - shown.length)}</button></li>}
      </ul>
    </section>
  );
}
