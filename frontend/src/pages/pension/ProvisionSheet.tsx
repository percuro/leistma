import { useState, type FormEvent } from 'react';
import { AmountField } from '../../components/AmountField';
import { useFeedback } from '../../components/feedback-context';
import { Options } from '../../components/Options';
import { ScaledField } from '../../components/ScaledField';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { removeEntry, usePensionChange, writeEntry } from '../../hooks/usePension';
import { useI18n, useT } from '../../i18n';
import { PERCENT, writeScaled } from '../../lib/numbers';
import type { Provision, ProvisionKind, ProvisionValues } from '../../lib/types';
import { hasBalance, isOfToday, newProvision, PROVISION_KINDS, provisionDraft, provisionValues, type ProvisionDraft } from './drafts';
import { EntryActions, FormEnd, WholeField } from './fields';

const MOST_INCREASE = 5 * PERCENT;

/** One contract for old age; without one, a new one. */
export function ProvisionSheet({ provision, onClose }: { provision?: Provision; onClose: () => void }) {
  const { pension: p, common } = useT();
  const { lang } = useI18n();
  const format = useFormat();
  const { toast } = useFeedback();
  const [edits, setEdits] = useState(false);
  const remove = usePensionChange(() => removeEntry('provisions', provision!.id), () => {
    onClose();
    toast(common.deleted);
  });
  if (!provision || edits) {
    const done = provision ? () => setEdits(false) : onClose;
    return (
      <Sheet name={provision?.name ?? p.addContract} title={provision ? p.contractTitle : p.newContractTitle} onClose={onClose}>
        <ProvisionForm id={provision?.id ?? null} start={provision ? provisionDraft(provision, lang) : newProvision} onDone={done} />
      </Sheet>
    );
  }
  const { amount_cents: amount } = provision;
  const facts = [
    [p.contractKind, p.kinds[provision.kind]],
    amount !== null && [p.amountFact, format.amount(amount)],
    provision.increase_bp > 0 && [p.increaseFact, p.pricesRate(writeScaled(provision.increase_bp, PERCENT, lang))],
    amount === null && [p.capitalFact, format.amount(provision.capital_cents)],
    amount === null && [p.monthlyFact, format.amount(provision.monthly_cents)],
    provision.stated_year && [p.statedYear, String(provision.stated_year)],
  ].filter((line): line is string[] => !!line);
  return (
    <Sheet name={provision.name} title={p.paysFrom(String(provision.from_age))} onClose={onClose}>
      <dl className="facts">{facts.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
      <EntryActions question={p.confirmRemoveContract(provision.name)} removeLabel={p.removeContract} change={remove} onEdit={() => setEdits(true)} onRemove={() => remove.mutate()} />
    </Sheet>
  );
}

function ProvisionForm({ id, start, onDone }: { id: number | null; start: ProvisionDraft; onDone: () => void }) {
  const { pension: p, common } = useT();
  const { toast } = useFeedback();
  const [draft, setDraft] = useState(start);
  const set = (values: Partial<ProvisionDraft>) => setDraft({ ...draft, ...values });
  const save = usePensionChange((values: ProvisionValues) => writeEntry('provisions', id, values), () => {
    toast(common.saved);
    onDone();
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const values = provisionValues(draft, p.kinds[draft.kind]);
    if (values) save.mutate(values);
  };
  const { kind } = draft;
  const byAmount = draft.by === 'amount' || !hasBalance(kind);
  const amountHint = () => {
    if (kind === 'other') return p.amountOther;
    return isOfToday(kind) ? p.amountToday : p.amountHint;
  };
  return (
    <form className="form" onSubmit={submit}>
      <label className="field">
        <span>{p.contractKind}</span>
        <select value={kind} onChange={(event) => set({ kind: event.target.value as ProvisionKind })}>
          {PROVISION_KINDS.map((one) => <option key={one} value={one}>{p.kinds[one]}</option>)}
        </select>
      </label>
      <label className="field">
        <span>{p.contractName}</span>
        <input value={draft.name} maxLength={80} placeholder={p.kinds[kind]} onChange={(event) => set({ name: event.target.value })} />
      </label>
      <WholeField label={p.fromAge} value={draft.from} min={50} max={75} required onChange={(from) => set({ from })} />
      {hasBalance(kind) && (
        <Options label={p.knowledge} name="provision-by" value={draft.by} onChange={(by) => set({ by })} options={[{ value: 'amount', title: p.byAmount }, { value: 'balance', title: p.byBalance }]} />
      )}
      {byAmount ? (
        <>
          <AmountField label={kind === 'other' ? p.amountNet : p.amount} value={draft.amount} onChange={(amount) => set({ amount })} hint={amountHint()} required />
          {!isOfToday(kind) && <ScaledField label={p.increase} value={draft.increase} scale={PERCENT} max={MOST_INCREASE} wrong={p.increaseWrong} hint={p.increaseHint} onChange={(increase) => set({ increase })} />}
        </>
      ) : (
        <>
          <AmountField label={p.capital} value={draft.capital} onChange={(capital) => set({ capital })} />
          <AmountField label={p.monthly} value={draft.monthly} onChange={(monthly) => set({ monthly })} hint={kind === 'riester' || kind === 'savings_plan' ? p.monthlyHint : undefined} />
        </>
      )}
      <WholeField label={p.statedYear} value={draft.stated} min={1950} max={2150} onChange={(stated) => set({ stated })} />
      <FormEnd change={save} onCancel={onDone} />
    </form>
  );
}
