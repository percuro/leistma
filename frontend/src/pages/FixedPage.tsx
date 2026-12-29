import { Link } from 'react-router-dom';
import { ClockIcon, PlusIcon, RepeatIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { SettingRow } from '../components/SettingRow';
import { Sheet } from '../components/Sheet';
import { useFormat } from '../hooks/useFormat';
import { useAccounts, useContracts, useSplit } from '../hooks/useMoney';
import { useOpenSheet } from '../hooks/useOpenSheet';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import type { Contract, Contracts, MoneyAccount } from '../lib/types';
import { newDraft } from './fixed/contract-draft';
import { NewContract } from './fixed/ContractForm';
import { ContractGroup, ContractRows } from './fixed/ContractList';
import { ContractSheet } from './fixed/ContractSheet';
import { Reserves } from './fixed/Reserves';
import { SplitCard } from './fixed/SplitCard';
import { SplitSheet } from './fixed/SplitSheet';
import { SuggestionsSheet } from './fixed/SuggestionsSheet';

/** The dearest first, by the month: what weighs most is worth a look first. */
const byWeight = (a: Contract, b: Contract) => Math.abs(b.monthly_cents) - Math.abs(a.monthly_cents);

/** Everything that comes regularly or is planned: what it costs in a month, who carries it, and what wants a decision. */
export function FixedPage() {
  const t = useT();
  const f = t.fixed;
  const format = useFormat();
  const { today } = useSession();
  const [open, show] = useOpenSheet();
  const accounts = useAccounts();
  const contracts = useContracts();
  const split = useSplit();
  const waiting = queryState([accounts, contracts, split], !!accounts.data && !!contracts.data && !!split.data);
  const all = contracts.data?.contracts ?? [];
  const suggestions = contracts.data?.suggestions ?? [];
  const writable = (accounts.data?.accounts ?? []).filter((account) => !account.archived && account.reads_bookings);
  const shared = (accounts.data?.members.length ?? 0) > 1;
  const [what, id] = open?.split('-') ?? [];
  const chosen = what === 'contract' ? all.find((contract) => contract.id === Number(id)) : undefined;
  const close = () => show(null);
  const nothing = all.length === 0 && suggestions.length === 0;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>{t.nav.fixed}</h1>
          {contracts.data && all.some((contract) => contract.every_months > 0) && <p className="subtle">{summary(contracts.data)}</p>}
        </div>
        {!waiting && writable.length > 0 && <button type="button" className={nothing ? 'button primary' : 'button'} onClick={() => show('new')}><PlusIcon />{f.add}</button>}
      </div>
      {waiting ?? (
        <>
          {nothing && (
            <div className="group pad">
              <p>{f.empty}</p>
              <p className="sub">{f.emptyText}</p>
              {writable.length === 0 && <div><Link className="button primary" to="/wealth?open=new" viewTransition>{t.wealth.add}</Link></div>}
            </div>
          )}
          {suggestions.length > 0 && <ul className="group"><SettingRow icon={<RepeatIcon />} title={f.suggested(suggestions.length)} value={f.suggestedText} onOpen={() => show('suggestions')} /></ul>}
          {all.length > 0 && <Overview contracts={all} onOpen={(contract) => show(`contract-${contract.id}`)}>{shared && <SplitCard split={split.data!} onChange={() => show('split')} />}</Overview>}
        </>
      )}
      {open === 'new' && writable.length > 0 && (
        <Sheet name={f.newName} title={f.newTitle} fields onClose={close}>
          <NewContract start={newDraft(first(writable).id, today)} accounts={writable} shared={shared} paydayOpen={!all.some((contract) => contract.is_payday)} onDone={close} onCancel={close} />
        </Sheet>
      )}
      {open === 'suggestions' && !waiting && <SuggestionsSheet suggestions={suggestions} contracts={all} accounts={accounts.data!.accounts} onClose={close} />}
      {open === 'split' && !waiting && <SplitSheet split={split.data!} onClose={close} />}
      {chosen && <ContractSheet key={chosen.id} contract={chosen} accounts={writable} shared={shared} onClose={close} />}
    </>
  );

  function summary({ monthly_costs_cents: costs, monthly_income_cents: income }: Contracts) {
    return f.summary(format.euros(costs), income > 0 ? format.number(Math.round((100 * costs) / income)) : null);
  }
}

/** A salary account is where contracts usually are. */
const first = (accounts: MoneyAccount[]) => accounts.find((account) => account.kind === 'giro') ?? accounts[0];

function Overview({ contracts, onOpen, children }: { contracts: Contract[]; onOpen: (contract: Contract) => void; children: React.ReactNode }) {
  const { fixed: f, today: d } = useT();
  const format = useFormat();
  const current = contracts.filter((contract) => contract.state !== 'ended').sort(byWeight);
  const ended = contracts.filter((contract) => contract.state === 'ended');
  const of = (...kinds: Contract['kind'][]) => current.filter((contract) => contract.every_months > 0 && kinds.includes(contract.kind));
  const planned = current.filter((contract) => contract.every_months === 0).sort((a, b) => a.due_on.localeCompare(b.due_on));
  const notices = contracts.flatMap(({ id, name, notice, ends_on: ends, paid_after_end: paid }) => {
    if (paid) return [{ id, text: f.paidNotice(name, format.dayMonth(paid.day)) }];
    return notice?.soon && !ends ? [{ id, text: f.cancelNotice(name, format.dayMonth(notice.by), notice.otherwise && format.longDate(notice.otherwise)) }] : [];
  });
  return (
    <>
      {notices.length > 0 && <div className="notice info" role="group" aria-label={d.decide}><ClockIcon /><div>{notices.map(({ id, text }) => <p key={id}>{text}</p>)}</div></div>}
      <div className="settings">
        <div>
          {children}
          <Reserves contracts={contracts} onOpen={onOpen} />
          <ContractGroup title={f.income} contracts={of('income')} onOpen={onOpen} />
          <ContractGroup title={f.transfers} contracts={of('transfer')} onOpen={onOpen} />
          <ContractGroup title={f.planned} contracts={planned} onOpen={onOpen} />
        </div>
        <div>
          <ContractGroup title={f.contracts} contracts={of('expense')} onOpen={onOpen} />
          <ContractGroup title={f.saving} contracts={of('saving')} onOpen={onOpen} />
          {ended.length > 0 && <details className="aside"><summary>{f.ended(ended.length)}</summary><ul className="group"><ContractRows contracts={ended} onOpen={onOpen} /></ul></details>}
        </div>
      </div>
    </>
  );
}
