import { EyeIcon, SunsetIcon } from '../components/MoneyIcons';
import { LockIcon, PlusIcon, UsersIcon } from '../components/Icons';
import { queryState } from '../components/queryState';
import { SettingGroup, SettingRow } from '../components/SettingRow';
import { useFormat } from '../hooks/useFormat';
import { useAccounts, useWealth } from '../hooks/useMoney';
import { useOpenSheet } from '../hooks/useOpenSheet';
import { useSession } from '../hooks/useSession';
import { useT } from '../i18n';
import type { AccountKind, MoneyAccount, Visibility } from '../lib/types';
import { AccountSheet } from './wealth/AccountSheet';
import { EditAccount } from './wealth/EditAccount';
import { hasBank, kindIcon } from './wealth/kinds';
import { NewAccount } from './wealth/NewAccount';
import { Trend } from './wealth/Trend';

const GROUPS: Record<'everyday' | 'savings' | 'depot' | 'things', AccountKind[]> = {
  everyday: ['giro', 'credit_card', 'cash'], savings: ['savings'], depot: ['depot'], things: ['asset', 'loan'],
};
const SEEN: Record<Visibility, React.ReactNode> = { shared: <UsersIcon />, balance: <EyeIcon />, private: <LockIcon /> };

/** What there is: all accounts the person sees, together and one by one. */
export function WealthPage() {
  const t = useT();
  const w = t.wealth;
  const [open, show] = useOpenSheet();
  const accounts = useAccounts();
  const wealth = useWealth();
  const waiting = queryState([accounts, wealth], !!accounts.data && !!wealth.data);
  const all = accounts.data?.accounts ?? [];
  const members = accounts.data?.members ?? [];
  const ownerOf = (account: MoneyAccount) => (account.mine ? null : (members.find((member) => member.id === account.owner_id)?.name ?? ''));
  const active = all.filter((account) => !account.archived);
  const archived = all.filter((account) => account.archived);
  const [what, id] = open?.split('-') ?? [];
  const chosen = id ? all.find((account) => account.id === Number(id)) : undefined;
  const close = () => show(null);
  const rows = (found: MoneyAccount[]) => found.map((account) => <AccountRow key={account.id} account={account} owner={ownerOf(account)} onOpen={() => show(`account-${account.id}`)} />);
  return (
    <>
      <div className="page-head">
        <h1>{t.nav.wealth}</h1>
        {!waiting && <button type="button" className={all.length > 0 ? 'button' : 'button primary'} onClick={() => show('new')}><PlusIcon />{w.add}</button>}
      </div>
      {waiting ?? (all.length === 0 ? (
        <div className="group pad"><p>{w.empty}</p><p className="sub">{w.emptyText}</p></div>
      ) : (
        <>
          {wealth.data!.months.length > 0 && <Trend wealth={wealth.data!} accounts={all} />}
          <div className="settings">
            {(Object.keys(GROUPS) as (keyof typeof GROUPS)[]).map((group) => {
              const found = active.filter((account) => GROUPS[group].includes(account.kind));
              if (found.length === 0) return null;
              const title = group === 'everyday' && found.every((account) => account.kind === 'giro') ? w.groups.giro : w.groups[group];
              return <div key={group}><SettingGroup title={title}>{rows(found)}</SettingGroup></div>;
            })}
          </div>
          {archived.length > 0 && <details className="aside"><summary>{w.groups.archived}</summary><ul className="group">{rows(archived)}</ul></details>}
        </>
      ))}
      {!waiting && <ul className="group"><SettingRow icon={<SunsetIcon />} title={t.nav.pension} value={t.pension.start} to="/pension" /></ul>}
      {!waiting && members.length > 1 && <p className="sub">{w.hiddenOnes}</p>}
      {open === 'new' && <NewAccount onCreated={(created) => show(`account-${created}`)} onClose={close} />}
      {what === 'account' && chosen && <AccountSheet key={chosen.id} account={chosen} owner={ownerOf(chosen)} onEdit={() => show(`edit-${chosen.id}`)} onClose={close} />}
      {what === 'edit' && chosen?.mine && <EditAccount key={chosen.id} account={chosen} members={members} onDone={() => show(`account-${chosen.id}`)} onClose={close} />}
    </>
  );
}

function AccountRow({ account, owner, onOpen }: { account: MoneyAccount; owner: string | null; onOpen: () => void }) {
  const { wealth: w, money: m } = useT();
  const format = useFormat();
  const { today } = useSession();
  const { standing } = account;
  const meta = [
    hasBank(account.kind) && account.bank !== 'other' ? m.banks[account.bank] : m.kinds[account.kind],
    owner && w.of(owner),
    standing && standing.known_on < today && w.asOf(format.dayMonth(standing.known_on)),
  ].filter(Boolean).join(' · ');
  return (
    <li>
      <button type="button" className="row" onClick={onOpen}>
        <span className="row-icon">{kindIcon(account.kind)}</span>
        <span className="main">
          <span className="title">{account.name}</span>
          <span className="meta">{meta}</span>
          {account.gaps > 0 && <span className="badge warn">{w.missing}</span>}
        </span>
        <span className="tail-col">
          <span className="amt">{standing ? format.euros(standing.amount_cents) : w.noBalance}</span>
          <span className="seen">{SEEN[account.visibility]}{m.visibility[account.visibility]}</span>
        </span>
      </button>
    </li>
  );
}
