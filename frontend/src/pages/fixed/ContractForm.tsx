import { useState, type FormEvent } from 'react';
import { AmountField } from '../../components/AmountField';
import { CategorySelect } from '../../components/CategoryChoice';
import { useFeedback } from '../../components/feedback-context';
import { MoreFields } from '../../components/MoreFields';
import { useCategories, useMoneyChange } from '../../hooks/useMoney';
import { useI18n, useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { Contract, ContractValues, Every, MoneyAccount, NoticeUnit, Reserve } from '../../lib/types';
import { AccountSelect } from '../bookings/AccountSelect';
import { DirectionChoice } from '../bookings/DirectionChoice';
import { changesOf, differs, draftOf, isJoint, valuesOf, type ContractDraft } from './contract-draft';

// What comes once stands last: it is the exception
const EVERY: Every[] = [1, 2, 3, 6, 12, 0];
const RESERVES: Reserve[] = ['account', 'elsewhere', 'none'];
const RENEWS = [0, 1, 3, 6, 12, 24];

interface NewContractProps {
  /** Filled in already: from a booking, or empty */
  start: ContractDraft;
  /** The booking the contract is made from */
  bookingId?: number;
  accounts: MoneyAccount[];
  /** More than one person lives here */
  shared: boolean;
  /** leistma does not know a payday yet: the first income is taken for it, and the box says so */
  paydayOpen?: boolean;
  onDone: () => void;
  onCancel: () => void;
}

export function NewContract({ start, bookingId, accounts, shared, paydayOpen, onDone, onCancel }: NewContractProps) {
  const f = useT().fixed;
  const { toast } = useFeedback();
  const [draft, setDraft] = useState(start);
  const add = useMoneyChange((values: Partial<ContractValues>) => apiFetch<Contract>('/v1/contracts', { method: 'POST', body: JSON.stringify({ ...values, booking_id: bookingId }) }), () => {
    toast(f.added);
    onDone();
  });
  return <Form draft={draft} onChange={setDraft} accounts={accounts} shared={shared} paydayOpen={paydayOpen} busy={add.isPending} error={add.error} onSave={() => add.mutate(valuesOf(draft) ?? {})} onCancel={onCancel} />;
}

interface EditContractProps extends Pick<NewContractProps, 'accounts' | 'shared' | 'onDone'> {
  contract: Contract;
}

export function EditContract({ contract, accounts, shared, onDone }: EditContractProps) {
  const t = useT();
  const { lang } = useI18n();
  const { toast } = useFeedback();
  const [before] = useState(() => draftOf(contract, lang));
  const [draft, setDraft] = useState(before);
  const save = useMoneyChange((values: Partial<ContractValues>) => apiFetch<Contract>(`/v1/contracts/${contract.id}`, { method: 'PATCH', body: JSON.stringify(values) }), () => {
    toast(t.common.saved);
    onDone();
  });
  return <Form draft={draft} onChange={setDraft} accounts={accounts} shared={shared} follows={contract.payments.length > 0} busy={save.isPending} error={save.error}
    onSave={() => save.mutate(changesOf(before, draft) ?? {})} onCancel={onDone} />;
}

interface FormProps {
  draft: ContractDraft;
  onChange: (draft: ContractDraft) => void;
  accounts: MoneyAccount[];
  shared: boolean;
  paydayOpen?: boolean;
  /** The amount comes from the payments */
  follows?: boolean;
  busy: boolean;
  error: Error | null;
  onSave: () => void;
  onCancel: () => void;
}

function Form({ draft, onChange, accounts, shared, paydayOpen, follows, busy, error, onSave, onCancel }: FormProps) {
  const t = useT();
  const { fixed: f, money: m } = t;
  const { categories } = useCategories();
  const set = (values: Partial<ContractDraft>) => onChange({ ...draft, ...values });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (valuesOf(draft)) onSave();
  };
  const incoming = draft.direction === 'in';
  const once = draft.every === 0;
  const costs = !incoming && !once;
  const renews = RENEWS.includes(draft.renews) ? RENEWS : [...RENEWS, draft.renews].sort((a, b) => a - b);
  // The server takes a salary for payday by itself; the box shows what will be
  const payday = draft.payday ?? (draft.category === 'salary' && categories.all.length > 0);
  const holds = [
    draft.category ? categories.nameOf(draft.category) : f.holds.category,
    costs && draft.every > 1 && f.holds.reserve[draft.reserve],
    costs && shared && (isJoint(draft, accounts) ? f.holds.joint : f.holds.own),
    costs && (draft.termEnds || draft.notice ? f.holds.term : f.holds.noTerm),
  ].filter(Boolean).join(' · ');
  return (
    <form className="form" onSubmit={submit}>
      <DirectionChoice value={draft.direction} onChange={(direction) => set({ direction, payday: paydayOpen ? direction === 'in' || null : draft.payday })} />
      <label className="field">
        <span>{t.common.name}</span>
        <input value={draft.name} maxLength={80} placeholder={once ? f.onceNameHint : f.nameHint} required onChange={(event) => set({ name: event.target.value })} />
      </label>
      <AmountField label={m.amount} value={draft.amount} onChange={(amount) => set({ amount })} hint={follows ? f.followsPayments : undefined} required />
      <div className="grid-2">
        <label className="field">
          <span>{f.everyField}</span>
          <select value={draft.every} onChange={(event) => set({ every: Number(event.target.value) as Every })}>
            {EVERY.map((months) => <option key={months} value={months}>{f.every[months]}</option>)}
          </select>
        </label>
        <label className="field">
          <span>{once ? f.onceField : f.dueField}</span>
          <input type="date" value={draft.due} required onChange={(event) => set({ due: event.target.value })} />
        </label>
      </div>
      {once && <p className="hint m-0">{f.onceHint}</p>}
      <AccountSelect accounts={accounts} value={draft.account} onChange={(account) => set({ account })} />
      {incoming && !once && (
        <label className="check">
          <input type="checkbox" checked={payday} onChange={(event) => set({ payday: event.target.checked })} />
          <span>{f.paydayField}<span className="hint">{f.paydayHint}</span></span>
        </label>
      )}
      <MoreFields title={t.common.more} holds={holds} open={differs(draft, accounts)}>
        <CategorySelect label={f.category} value={draft.category} onChange={(category) => set({ category })} first={t.bookings.automatic} />
        {costs && draft.every > 1 && (
          <label className="field">
            <span>{f.reserveField}</span>
            <select value={draft.reserve} onChange={(event) => set({ reserve: event.target.value as Reserve })}>
              {RESERVES.map((reserve) => <option key={reserve} value={reserve}>{f.reserveOptions[reserve]}</option>)}
            </select>
          </label>
        )}
        {costs && shared && (
          <label className="check">
            <input type="checkbox" checked={isJoint(draft, accounts)} onChange={(event) => set({ joint: event.target.checked })} />
            <span>{f.jointField}<span className="hint">{f.jointHint}</span></span>
          </label>
        )}
        {costs && (
          <fieldset className="form plain">
            <legend>{f.term}</legend>
            <p className="hint m-0">{f.termHint}</p>
            <label className="field">
              <span>{f.termField}</span>
              <input type="date" value={draft.termEnds} onChange={(event) => set({ termEnds: event.target.value })} />
            </label>
            <div className="grid-2">
              <label className="field">
                <span>{f.noticeField}</span>
                <input type="number" inputMode="numeric" min={1} max={36} value={draft.notice} onChange={(event) => set({ notice: event.target.value })} />
              </label>
              <label className="field">
                <span>{f.noticeUnit}</span>
                <select value={draft.noticeUnit} onChange={(event) => set({ noticeUnit: event.target.value as NoticeUnit })}>
                  {(['months', 'weeks'] as const).map((unit) => <option key={unit} value={unit}>{f.noticeUnits[unit]}</option>)}
                </select>
              </label>
            </div>
            <label className="field">
              <span>{f.renewsField}</span>
              <select value={draft.renews} onChange={(event) => set({ renews: Number(event.target.value) })}>
                {renews.map((months) => <option key={months} value={months}>{f.renews(months)}</option>)}
              </select>
            </label>
          </fieldset>
        )}
        <label className="field">
          <span>{t.common.note}</span>
          <input value={draft.note} maxLength={500} onChange={(event) => set({ note: event.target.value })} />
        </label>
      </MoreFields>
      {error && <p className="error m-0" role="alert">{errorText(error)}</p>}
      <div className="button-row">
        <button type="submit" className="button primary" disabled={busy}>{t.common.save}</button>
        <button type="button" className="button quiet" onClick={onCancel}>{t.common.cancel}</button>
      </div>
    </form>
  );
}
