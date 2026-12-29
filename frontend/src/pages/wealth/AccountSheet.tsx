import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Amount } from '../../components/Amount';
import { useFeedback } from '../../components/feedback-context';
import { TrashIcon } from '../../components/Icons';
import { Options } from '../../components/Options';
import { queryState } from '../../components/queryState';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useAccountDetail, useMoneyChange } from '../../hooks/useMoney';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { Balance, Gap, Holding, MoneyAccount, MoneyAccountDetail, Visibility } from '../../lib/types';
import { standingCents, type StandingInput } from './standing';
import { StandingFields } from './StandingFields';

interface AccountSheetProps {
  account: MoneyAccount;
  /** Of somebody else: their name */
  owner: string | null;
  onEdit: () => void;
  onClose: () => void;
}

/** One account: who sees it, how much there was when, and the ways to its bookings. */
export function AccountSheet({ account, owner, onEdit, onClose }: AccountSheetProps) {
  const { wealth: w, money: m, bookings: b } = useT();
  const format = useFormat();
  const detail = useAccountDetail(account.id, account.reads_bookings);
  const { standing } = account;
  const text = standing ? `${format.amount(standing.amount_cents)} · ${w.asOf(format.dayMonth(standing.known_on))}` : w.noBalance;
  return (
    <Sheet name={m.kinds[account.kind]} title={account.name} text={text} onClose={onClose}>
      {owner && <p className="m-0">{w.ownerOf(owner)} {!account.reads_bookings && w.onlyBalance}</p>}
      {account.reads_bookings && account.has_bookings && !account.archived && (
        <div className="button-row">
          <Link className="button" to={`/bookings?account=${account.id}`} viewTransition>{w.toBookings}</Link>
          <Link className="button" to={`/bookings?open=file&account=${account.id}`} viewTransition>{b.readFile}</Link>
        </div>
      )}
      {account.mine && <WhoSees account={account} />}
      {account.reads_bookings && (queryState([detail], !!detail.data) ?? (
        <>
          <Gaps gaps={detail.data!.gaps} />
          <Balances account={account} balances={detail.data!.balances} />
          <Holdings holdings={detail.data!.holdings} />
        </>
      ))}
      {account.mine && <div className="aside"><button type="button" className="button wide" onClick={onEdit}>{w.edit}</button></div>}
    </Sheet>
  );
}

const VISIBILITIES: Visibility[] = ['shared', 'balance', 'private'];

/** Applies at once; what is not saved falls back to what it was. */
function WhoSees({ account }: { account: MoneyAccount }) {
  const w = useT().wealth;
  const change = useMoneyChange((visibility: Visibility) => apiFetch<MoneyAccount>(`/v1/accounts/${account.id}`, { method: 'PATCH', body: JSON.stringify({ visibility }) }));
  const value = change.isError ? account.visibility : (change.variables ?? account.visibility);
  return (
    <section className="aside">
      <Options label={w.who} name="visibility" value={value} onChange={(visibility) => change.mutate(visibility)}
        options={VISIBILITIES.map((visibility) => ({ value: visibility, title: w.whoOptions[visibility][0], text: w.whoOptions[visibility][1] }))} />
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </section>
  );
}

function Gaps({ gaps }: { gaps: Gap[] }) {
  const b = useT().bookings;
  const format = useFormat();
  return gaps.map((gap) => (
    <div key={gap.after} className="notice warn">
      <p className="m-0">{b.gap(format.dayMonth(gap.after), format.dayMonth(gap.until), format.amount(Math.abs(gap.missing_cents)), gap.missing_cents > 0)}</p>
    </div>
  ));
}

const SHOWN = 4;

function Balances({ account, balances }: { account: MoneyAccount; balances: Balance[] }) {
  const w = useT().wealth;
  const format = useFormat();
  const { confirm } = useFeedback();
  const remove = useMoneyChange((id: number) => apiFetch<MoneyAccountDetail>(`/v1/accounts/${account.id}/balances/${id}`, { method: 'DELETE' }));
  const ask = async (balance: Balance) => {
    if (await confirm(w.confirmRemoveBalance(format.date(balance.day)), { danger: true })) remove.mutate(balance.id);
  };
  const row = (balance: Balance) => (
    <li key={balance.id} className="row">
      <span className="main">
        <span className="title">{format.date(balance.day)}</span>
        <span className="meta">{balance.source === 'file' ? w.fromFile : w.typedIn}</span>
      </span>
      <Amount cents={balance.amount_cents} />
      {balance.source === 'manual' && (
        <button type="button" className="icon-button" aria-label={w.removeBalance(format.date(balance.day))} disabled={remove.isPending} onClick={() => void ask(balance)}><TrashIcon /></button>
      )}
    </li>
  );
  return (
    <section className="aside form">
      <h3>{w.balances}</h3>
      {balances.length === 0 ? <p className="sub">{w.noBalances}</p> : <ul className="list">{balances.slice(0, SHOWN).map(row)}</ul>}
      {balances.length > SHOWN && <details><summary>{w.allBalances}</summary><ul className="list">{balances.slice(SHOWN).map(row)}</ul></details>}
      {remove.isError && <p className="error m-0" role="alert">{errorText(remove.error)}</p>}
      <NewBalance account={account} />
    </section>
  );
}

function NewBalance({ account }: { account: MoneyAccount }) {
  const t = useT();
  const { today } = useSession();
  const { toast } = useFeedback();
  const start = { text: '', minus: (account.standing?.amount_cents ?? 0) < 0 };
  // Without any balance this is why the account was opened
  const [open, setOpen] = useState(!account.standing);
  const [day, setDay] = useState(today);
  const [standing, setStanding] = useState<StandingInput>(start);
  const add = useMoneyChange(
    (cents: number) => apiFetch<MoneyAccountDetail>(`/v1/accounts/${account.id}/balances`, { method: 'POST', body: JSON.stringify({ day, amount_cents: cents }) }),
    () => {
      toast(t.common.saved);
      setOpen(false);
      setStanding(start);
    },
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const cents = standingCents(account.kind, standing);
    if (cents !== null) add.mutate(cents);
  };
  if (!open) return <button type="button" className="button" onClick={() => setOpen(true)}>{t.wealth.addBalance}</button>;
  return (
    <form className="form" onSubmit={submit}>
      <StandingFields kind={account.kind} value={standing} onChange={setStanding} required />
      <label className="field">
        <span>{t.money.day}</span>
        <input type="date" value={day} max={today} required onChange={(event) => setDay(event.target.value)} />
      </label>
      {add.isError && <p className="error m-0" role="alert">{errorText(add.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={add.isPending}>{t.common.save}</button>
        <button type="button" className="button quiet" onClick={() => setOpen(false)}>{t.common.cancel}</button>
      </div>
    </form>
  );
}

function Holdings({ holdings }: { holdings: Holding[] }) {
  const w = useT().wealth;
  const format = useFormat();
  if (holdings.length === 0) return null;
  return (
    <section className="aside">
      <h3>{w.holdings}</h3>
      <ul className="list">
        {holdings.map((holding) => (
          <li key={holding.isin} className="row">
            <span className="main">
              <span className="title">{holding.name || holding.isin}</span>
              <span className="meta">{w.shares(format.decimal(Number(holding.shares), 4))}</span>
            </span>
            <span className="meta">{w.paid(format.euros(holding.paid_cents))}</span>
          </li>
        ))}
      </ul>
      <p className="hint">{w.holdingsHint}</p>
    </section>
  );
}
