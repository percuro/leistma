import { categoryIcon } from '../../components/category-icons';
import { SettingGroup } from '../../components/SettingRow';
import { useFormat } from '../../hooks/useFormat';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import type { Contract } from '../../lib/types';

interface ContractRowsProps {
  contracts: Contract[];
  onOpen: (contract: Contract) => void;
}

/** Contracts with what each costs in a month; how often and when stands below the name. What comes once has its whole amount. */
export function ContractRows({ contracts, onOpen }: ContractRowsProps) {
  return contracts.map((contract) => <ContractRow key={contract.id} contract={contract} onOpen={() => onOpen(contract)} />);
}

export function ContractGroup({ title, ...rows }: ContractRowsProps & { title: string }) {
  if (rows.contracts.length === 0) return null;
  return <SettingGroup title={title}><ContractRows {...rows} /></SettingGroup>;
}

function ContractRow({ contract, onOpen }: { contract: Contract; onOpen: () => void }) {
  const { fixed: f, today: d } = useT();
  const format = useFormat();
  const { today } = useSession();
  const { every_months: every, next_on: next, ends_on: ends, state } = contract;
  if (every === 0) {
    const [paid] = contract.payments;
    const day = format.dayMonth(paid?.day ?? contract.due_on);
    const when = paid ? f.paidOn(day) : state === 'ended' ? f.notFound(day) : contract.due_on < today ? d.overdue(day) : f.on(day);
    return <Row contract={contract} meta={when} cents={contract.amount_cents} onOpen={onOpen} />;
  }
  const whole = format.euros(Math.abs(contract.amount_cents));
  let meta = every === 1 ? '' : f.everyOnly(whole, f.every[every]);
  if (ends) meta = state === 'ended' ? f.endedOn(format.dayMonth(ends)) : f.endsOn(format.dayMonth(ends));
  else if (next) meta = every === 1 ? f.next(format.dayMonth(next)) : f.everyNext(whole, f.every[every], format.dayMonth(next));
  // Costs and savings read as amounts, not as minus signs in every row
  const monthly = contract.kind === 'expense' || contract.kind === 'saving' ? -contract.monthly_cents : contract.monthly_cents;
  return <Row contract={contract} meta={meta} cents={monthly} onOpen={onOpen} />;
}

function Row({ contract, meta, cents, onOpen }: { contract: Contract; meta: string; cents: number; onOpen: () => void }) {
  const { fixed: f } = useT();
  const format = useFormat();
  return (
    <li>
      <button type="button" className="row" onClick={onOpen}>
        <span className="row-icon">{categoryIcon(contract.category)}</span>
        <span className="main">
          <span className="title">{contract.name}</span>
          {meta && <span className="meta">{meta}</span>}
          {contract.state === 'rests' && <span className="badge">{f.rests}</span>}
          {contract.new_price && <span className="badge accent">{f.newPrice}</span>}
        </span>
        <span className="amt">{format.euros(cents)}</span>
      </button>
    </li>
  );
}
