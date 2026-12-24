import { useState, type FormEvent } from 'react';
import { AmountField } from '../../components/AmountField';
import { useFeedback } from '../../components/feedback-context';
import { Options } from '../../components/Options';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useMoneyChange } from '../../hooks/useMoney';
import { useSession } from '../../hooks/useSession';
import { useI18n, useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import { readCents, writeCents } from '../../lib/money';
import type { Split, SplitMethod } from '../../lib/types';

const METHODS: SplitMethod[] = ['income', 'equal', 'fixed'];

interface SplitChange {
  shared: { method: SplitMethod; extra_cents: number; members: number[] };
  mine: { income_cents?: number | null; fixed_cents?: number | null } | null;
}

async function saveSplit({ shared, mine }: SplitChange) {
  // One's own amount first: a split nobody can work out yet is never shown in between
  if (mine) await apiFetch('/v1/split/me', { method: 'PATCH', body: JSON.stringify(mine) });
  return apiFetch<Split>('/v1/split', { method: 'PUT', body: JSON.stringify(shared) });
}

/** An empty field is "not said", anything else an amount; undefined: neither. */
function typed(text: string): number | null | undefined {
  if (!text.trim()) return null;
  const cents = readCents(text);
  return cents === null ? undefined : Math.abs(cents);
}

/** How the household shares its costs, and what one's own part is worked out from. */
export function SplitSheet({ split, onClose }: { split: Split; onClose: () => void }) {
  const t = useT();
  const { fixed: f } = t;
  const { lang } = useI18n();
  const format = useFormat();
  const { id: me } = useSession();
  const { toast } = useFeedback();
  const write = (cents: number | null) => (cents ? writeCents(cents, lang) : '');
  const [method, setMethod] = useState(split.method);
  const [extra, setExtra] = useState(write(split.extra_cents));
  const [members, setMembers] = useState(split.shares.filter((share) => share.takes_part).map((share) => share.user_id));
  const [income, setIncome] = useState(write(split.my_income_cents));
  const [fixed, setFixed] = useState(write(split.my_fixed_cents));
  const save = useMoneyChange(saveSplit, () => {
    toast(t.common.saved);
    onClose();
  });
  const takesPart = members.includes(me);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const [more, mine] = [typed(extra), typed(method === 'income' ? income : fixed)];
    if (more === undefined || mine === undefined) return;
    let own: SplitChange['mine'] = null;
    if (takesPart && method === 'income' && mine !== split.my_income_cents) own = { income_cents: mine };
    if (takesPart && method === 'fixed' && mine !== split.my_fixed_cents) own = { fixed_cents: mine };
    save.mutate({ shared: { method, extra_cents: more ?? 0, members }, mine: own });
  };
  const hint = split.income_hint_cents;
  const nameOf = (id: number) => split.shares.find((share) => share.user_id === id)?.name ?? '';
  return (
    <Sheet name={f.split} title={f.splitTitle} text={split.costs_cents > 0 ? f.splitText(format.euros(split.costs_cents)) : f.splitNone} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <Options label={f.splitTitle} name="split-method" quiet value={method} onChange={setMethod}
          options={METHODS.map((value) => ({ value, title: value === 'equal' && members.length !== 2 ? f.methodsMany : f.methods[value], text: f.methodTexts[value] }))} />
        {takesPart && method === 'income' && (
          <>
            <AmountField label={f.myIncome} value={income} onChange={setIncome} hint={f.incomePrivate} />
            {hint !== null && hint !== typed(income) && (
              <p className="button-row"><span className="sub">{f.incomeHint(format.euros(hint))}</span><button type="button" className="button small" onClick={() => setIncome(write(hint))}>{f.take}</button></p>
            )}
          </>
        )}
        {takesPart && method === 'fixed' && <AmountField label={f.myFixed} value={fixed} onChange={setFixed} />}
        <AmountField label={f.extra} value={extra} onChange={setExtra} hint={f.extraHint} />
        <fieldset className="plain">
          <legend>{f.members}</legend>
          {split.shares.map(({ user_id: id, name }) => (
            <label key={id} className="check">
              <input type="checkbox" checked={members.includes(id)} onChange={(event) => setMembers(event.target.checked ? [...members, id] : members.filter((other) => other !== id))} />
              <span>{name}</span>
            </label>
          ))}
        </fieldset>
        {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
        <button type="submit" className="button primary" disabled={save.isPending || members.length === 0}>{t.common.save}</button>
      </form>
      {split.costs_cents > 0 && (
        <>
          <section className="aside">
            <h3>{f.who}</h3>
            <dl className="facts">
              {split.shares.filter((share) => share.takes_part && share.share_cents !== null).map((share) => (
                <div key={share.user_id}>
                  <dt>{share.name}<span className="hint">{[share.pays_cents > 0 && f.alreadyPays(format.euros(share.pays_cents)), rest(share.rest_cents)].filter(Boolean).join('. ')}</span></dt>
                  <dd>{format.euros(share.share_cents!)}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section className="aside">
            <h3>{f.costs}</h3>
            <dl className="facts">
              {split.costs.map((cost) => (
                <div key={cost.contract_id}><dt>{cost.name}<span className="hint">{cost.paid_by === null ? f.paidJointly : f.paidBy(nameOf(cost.paid_by))}</span></dt><dd>{format.euros(cost.monthly_cents)}</dd></div>
              ))}
              {split.extra_cents > 0 && <div><dt>{f.extraName}</dt><dd>{format.euros(split.extra_cents)}</dd></div>}
            </dl>
          </section>
        </>
      )}
    </Sheet>
  );

  function rest(cents: number | null) {
    // Below a euro nobody owes anything
    if (cents === null || Math.abs(cents) < 100) return false;
    return cents > 0 ? f.rest(format.euros(cents)) : f.back(format.euros(-cents));
  }
}
