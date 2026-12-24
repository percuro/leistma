import { useState, type FormEvent } from 'react';
import { useFeedback } from '../../components/feedback-context';
import { Sheet } from '../../components/Sheet';
import { useMoneyChange } from '../../hooks/useMoney';
import { useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import type { AccountKind, MoneyAccount } from '../../lib/types';
import { AccountFields, type AccountValues } from './AccountFields';
import { hasBank, hasIban, KINDS, kindIcon } from './kinds';
import { standingCents, type StandingInput } from './standing';
import { StandingFields } from './StandingFields';

/** An account comes private; sharing is a step of its own, in the sheet that opens afterwards. */
export function NewAccount({ onCreated, onClose }: { onCreated: (id: number) => void; onClose: () => void }) {
  const t = useT();
  const { wealth: w, money: m } = t;
  const { toast } = useFeedback();
  const [kind, setKind] = useState<AccountKind>('giro');
  const [values, setValues] = useState<AccountValues>({ name: '', bank: 'dkb', iban: '' });
  const [standing, setStanding] = useState<StandingInput>({ text: '', minus: false });
  const create = useMoneyChange(
    () =>
      apiFetch<MoneyAccount>('/v1/accounts', {
        method: 'POST',
        body: JSON.stringify({
          name: values.name, kind, bank: hasBank(kind) ? values.bank : 'other', iban: (hasIban(kind) && values.iban.trim()) || null, balance_cents: standingCents(kind, standing),
        }),
      }),
    (account) => {
      toast(w.created);
      onCreated(account.id);
    },
  );
  const submit = (event: FormEvent) => {
    event.preventDefault();
    create.mutate();
  };
  return (
    <Sheet name={w.add} title={w.newTitle} text={w.newIntro} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <div className="notes">
          <div className="chips" role="group" aria-label={w.kind}>
            {KINDS.map((key) => (
              <button key={key} type="button" className="chip" aria-pressed={key === kind} onClick={() => {
                setKind(key);
                setStanding({ ...standing, minus: key === 'credit_card' });
              }}>{kindIcon(key)}{m.kinds[key]}</button>
            ))}
          </div>
          <p className="sub" role="status">{m.kindHints[kind]}</p>
        </div>
        <AccountFields kind={kind} value={values} onChange={setValues} />
        <StandingFields kind={kind} value={standing} onChange={setStanding} hint={w.optional} />
        {create.isError && <p className="error m-0" role="alert">{errorText(create.error)}</p>}
        <div className="button-row">
          <button type="submit" className="button primary" disabled={create.isPending}>{t.common.save}</button>
          <button type="button" className="button quiet" onClick={onClose}>{t.common.cancel}</button>
        </div>
      </form>
    </Sheet>
  );
}
