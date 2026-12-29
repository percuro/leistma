import { useState, type FormEvent } from 'react';
import { useFeedback } from '../../components/feedback-context';
import { ClockIcon } from '../../components/Icons';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useCategories, useMoneyChange } from '../../hooks/useMoney';
import { useSession } from '../../hooks/useSession';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { Contract, MoneyAccount } from '../../lib/types';
import { nameOf } from '../bookings/account-names';
import { EditContract } from './ContractForm';

interface ContractSheetProps {
  contract: Contract;
  accounts: MoneyAccount[];
  shared: boolean;
  onClose: () => void;
}

/** One contract: what it costs, when it comes next, until when it can be cancelled, and its last payments. */
export function ContractSheet({ contract, accounts, shared, onClose }: ContractSheetProps) {
  const { fixed: f } = useT();
  const format = useFormat();
  const [mode, setMode] = useState<'view' | 'edit' | 'cancel'>('view');
  const back = () => setMode('view');
  if (mode === 'edit') {
    return (
      <Sheet name={contract.name} title={f.editTitle} onClose={onClose}>
        <EditContract contract={contract} accounts={accounts} shared={shared} onDone={back} />
      </Sheet>
    );
  }
  const amount = format.amount(Math.abs(contract.amount_cents));
  const title = contract.every_months === 0 ? f.onceTitle(amount, format.dayMonth(contract.due_on))
    : contract.every_months === 1 ? f.monthly(amount) : f.everyOnly(amount, f.every[contract.every_months]);
  return (
    <Sheet name={contract.name} title={mode === 'cancel' ? f.cancelledTitle : title} text={nameOf(accounts, contract.account_id)} onClose={onClose}>
      {mode === 'cancel' ? <CancelForm contract={contract} onDone={back} /> : (
        <>
          <Notices contract={contract} />
          <Facts contract={contract} shared={shared} />
          <Payments contract={contract} />
          <Actions contract={contract} onClose={onClose} onEdit={() => setMode('edit')} onCancelled={() => setMode('cancel')} />
        </>
      )}
    </Sheet>
  );
}

function Notices({ contract }: { contract: Contract }) {
  const { fixed: f, today: d } = useT();
  const format = useFormat();
  const { notice, new_price: price, paid_after_end: paid } = contract;
  const words = [
    contract.state === 'rests' && f.restsText,
    paid && d.paidAfterEnd(format.dayMonth(paid.day)),
    notice?.soon && !contract.ends_on && `${d.cancelBy(format.dayMonth(notice.by), notice.otherwise && format.longDate(notice.otherwise))}.`,
    price && f.newPriceText(format.dayMonth(price.on), format.amount(Math.abs(price.before_cents)), format.amount(Math.abs(price.after_cents))),
  ].filter((line): line is string => !!line);
  if (words.length === 0) return null;
  return <div className="notice info"><ClockIcon /><div>{words.map((line) => <p key={line}>{line}</p>)}</div></div>;
}

function Facts({ contract, shared }: { contract: Contract; shared: boolean }) {
  const { fixed: f, common } = useT();
  const format = useFormat();
  const { categories } = useCategories();
  const { notice, ends_on: ends } = contract;
  const once = contract.every_months === 0;
  const lines = [
    !once && [f.nextPayment, contract.next_on ? format.longDate(contract.next_on) : f.noNext],
    [f.category, categories.nameOf(contract.category)],
    contract.every_months > 1 && [f.amount, f.monthly(format.amount(Math.abs(contract.monthly_cents)))],
    contract.set_aside_cents > 0 && [f.setAside, format.amount(contract.set_aside_cents)],
    contract.is_payday && [f.payday, f.yes],
    shared && !once && contract.amount_cents < 0 && [f.joint, contract.is_joint ? f.yes : f.no],
    ends && [f.runsUntil, format.longDate(ends)],
    !ends && notice && [f.cancelBy, format.longDate(notice.by)],
    !ends && notice?.otherwise && [f.thenUntil, format.longDate(notice.otherwise)],
    contract.note && [common.note, contract.note],
  ].filter((line): line is string[] => !!line);
  return <dl className="facts">{lines.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>;
}

const A_YEAR = 12;

function Payments({ contract: { payments, every_months: every, state } }: { contract: Contract }) {
  const { fixed: f } = useT();
  const format = useFormat();
  const none = every > 0 ? f.noPayments : state === 'ended' ? f.onceOver : f.onceOpen;
  return (
    <section className="aside">
      <h3>{every > 0 ? f.lastPayments : f.payment}</h3>
      {payments.length === 0 ? <p className="sub">{none}</p> : (
        <dl className="facts">{payments.slice(0, A_YEAR).map((payment) => <div key={payment.booking_id}><dt>{format.longDate(payment.day)}</dt><dd>{format.amount(payment.amount_cents)}</dd></div>)}</dl>
      )}
    </section>
  );
}

interface ActionsProps {
  contract: Contract;
  onClose: () => void;
  onEdit: () => void;
  onCancelled: () => void;
}

function Actions({ contract, onClose, onEdit, onCancelled }: ActionsProps) {
  const { fixed: f, common } = useT();
  const { confirm, toast } = useFeedback();
  const path = `/v1/contracts/${contract.id}`;
  const goesOn = useMoneyChange(() => apiFetch<Contract>(path, { method: 'PATCH', body: JSON.stringify({ ends_on: null }) }), () => toast(common.saved));
  const remove = useMoneyChange(() => apiFetch<void>(path, { method: 'DELETE' }), () => {
    onClose();
    toast(f.removed);
  });
  const ask = async () => {
    if (await confirm(f.confirmRemove(contract.name), { confirmLabel: f.remove, danger: true })) remove.mutate();
  };
  const error = goesOn.error ?? remove.error;
  return (
    <div className="aside">
      {error && <p className="error" role="alert">{errorText(error)}</p>}
      <div className="button-row">
        <button type="button" className="button" onClick={onEdit}>{f.edit}</button>
        {contract.ends_on ? <button type="button" className="button" disabled={goesOn.isPending} onClick={() => goesOn.mutate()}>{f.notCancelled}</button> : (
          contract.amount_cents < 0 && contract.every_months > 0 && <button type="button" className="button" onClick={onCancelled}>{f.cancelled}</button>
        )}
        <button type="button" className="button danger" disabled={remove.isPending} onClick={() => void ask()}>{f.remove}</button>
      </div>
    </div>
  );
}

function CancelForm({ contract, onDone }: { contract: Contract; onDone: () => void }) {
  const { fixed: f, common } = useT();
  const { toast } = useFeedback();
  const { today } = useSession();
  const [day, setDay] = useState(contract.notice?.ends_on ?? contract.term_ends_on ?? today);
  const save = useMoneyChange(() => apiFetch<Contract>(`/v1/contracts/${contract.id}`, { method: 'PATCH', body: JSON.stringify({ ends_on: day }) }), () => {
    toast(f.cancelledSaved);
    onDone();
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };
  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>{f.cancelledField}</span>
        <input type="date" value={day} required onChange={(event) => setDay(event.target.value)} />
      </label>
      {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={save.isPending}>{common.save}</button>
        <button type="button" className="button quiet" onClick={onDone}>{common.cancel}</button>
      </div>
    </form>
  );
}
