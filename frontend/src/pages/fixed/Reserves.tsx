import type { CSSProperties } from 'react';
import { categoryIcon } from '../../components/category-icons';
import { SettingGroup } from '../../components/SettingRow';
import { useFormat } from '../../hooks/useFormat';
import { useT } from '../../i18n';
import type { Contract } from '../../lib/types';

const saved = (contract: Contract) =>
  contract.every_months > 1 && contract.amount_cents < 0 && contract.reserve !== 'none' && contract.state === 'runs' && contract.next_on !== null;

/** What has been put aside by now for the costs that do not come every month. */
export function Reserves({ contracts, onOpen }: { contracts: Contract[]; onOpen: (contract: Contract) => void }) {
  const { fixed: f } = useT();
  const format = useFormat();
  const found = contracts.filter(saved).sort((a, b) => a.next_on!.localeCompare(b.next_on!));
  if (found.length === 0) return null;
  return (
    <SettingGroup title={f.reserves}>
      {found.map((contract) => {
        const goal = -contract.amount_cents;
        const part = contract.set_aside_cents;
        return (
          <li key={contract.id}>
            <button type="button" className="row wrap" onClick={() => onOpen(contract)}>
              <span className="row-icon">{categoryIcon(contract.category)}</span>
              <span className="main">
                <span className="title">{contract.name}</span>
                <span className="meta">{f.reserveNext(format.dayMonth(contract.next_on!), contract.reserve === 'elsewhere')}</span>
              </span>
              <span className="amt">{format.euros(part)}</span>
              <span className="panel">
                <span className="level" aria-hidden="true"><i style={{ '--value': `${Math.min(100, (part / goal) * 100)}%` } as CSSProperties} /></span>
                <span className="sub">{part < goal ? f.reserveOf(format.euros(goal)) : f.reserveDone}</span>
              </span>
            </button>
          </li>
        );
      })}
    </SettingGroup>
  );
}
