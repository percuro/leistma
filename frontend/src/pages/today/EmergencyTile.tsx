import type { CSSProperties } from 'react';
import { ShieldIcon } from '../../components/Icons';
import { Tile } from '../../components/Tile';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import type { Outlook } from '../../lib/types';

/** How long the savings would last, beside the goal. */
export function EmergencyTile({ outlook: { emergency }, order, onOpen }: { outlook: Outlook; order: number; onOpen: () => void }) {
  const { today: d } = useT();
  const format = useFormat();
  const { amount_cents: amount, need_cents: need, target_months: target } = emergency;
  const months = amount !== null && need ? Math.floor((amount / need) * 10) / 10 : null;
  return (
    <Tile title={d.emergency} icon={<ShieldIcon />} order={order} onOpen={onOpen} opens={d.emergencyOpens}>
      {amount === null && <div><p className="txt">{d.noEmergency}</p><p className="sub">{d.noEmergencyText}</p></div>}
      {amount !== null && months === null && <div><p className="fig"><b>{format.number(Math.round(amount / 100))}</b><small>€</small></p><p className="sub">{d.monthsLater}</p></div>}
      {months !== null && (
        <>
          <div><p className="fig"><b>{format.decimal(months, 1)}</b><small>{d.months(months === 1)}</small></p><p className="sub">{d.goal(target)}</p></div>
          <div className="level" aria-hidden="true"><i style={{ '--value': `${Math.min(100, (months / target) * 100)}%` } as CSSProperties} /></div>
        </>
      )}
    </Tile>
  );
}
