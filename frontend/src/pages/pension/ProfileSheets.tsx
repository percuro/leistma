import { useState, type FormEvent } from 'react';
import { AmountField } from '../../components/AmountField';
import { useFeedback } from '../../components/feedback-context';
import { Options } from '../../components/Options';
import { ScaledField } from '../../components/ScaledField';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useAccounts } from '../../hooks/useMoney';
import { changeProfile, usePensionChange, type ProfileChange } from '../../hooks/usePension';
import { useSession } from '../../hooks/useSession';
import { useI18n, useT } from '../../i18n';
import { errorText } from '../../lib/api';
import { PERCENT, readScaled, writeScaled } from '../../lib/numbers';
import type { Insurance, Pension, PensionProfile, PensionRates } from '../../lib/types';
import { changesOf, orNull, readYears, written } from './drafts';
import { FormEnd, WholeField } from './fields';

interface ProfileSheetProps {
  profile: PensionProfile;
  onClose: () => void;
}

/** Saves what is different and closes the sheet. */
function useSaved(onClose: () => void) {
  const { common } = useT();
  const { toast } = useFeedback();
  return usePensionChange(changeProfile, () => {
    onClose();
    toast(common.saved);
  });
}

const whole = (text: string) => (text ? Number(text) : null);
const typed = (value: number | null) => (value === null ? '' : String(value));

/** What a month will need, and until when somebody would like to work. */
export function NeedSheet({ profile, onClose }: ProfileSheetProps) {
  const p = useT().pension;
  const { lang } = useI18n();
  const format = useFormat();
  const [need, setNeed] = useState(written(profile.need_cents, lang));
  const [wish, setWish] = useState(typed(profile.wish_age));
  const save = useSaved(onClose);
  const hint = profile.need_hint_cents;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const cents = orNull(need);
    if (cents !== undefined) save.mutate(changesOf({ need_cents: profile.need_cents, wish_age: profile.wish_age }, { need_cents: cents, wish_age: whole(wish) }));
  };
  return (
    <Sheet name={p.need} title={p.needTitle} text={p.needText} fields onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <AmountField label={p.needField} value={need} onChange={setNeed} />
        {hint !== null && hint !== orNull(need) && (
          <p className="button-row"><span className="sub">{p.needHint(format.euros(hint))}</span><button type="button" className="button small" onClick={() => setNeed(written(hint, lang))}>{p.take}</button></p>
        )}
        <WholeField label={p.wishField} value={wish} min={50} max={75} hint={p.wishHint} onChange={setWish} />
        <FormEnd change={save} onCancel={onClose} />
      </form>
    </Sheet>
  );
}

const INSURANCES: Insurance[] = ['pensioner', 'voluntary', 'private'];
const CHURCH_TAXES = [0, 8, 9] as const;

/** What the law asks about a person: age, insurance, children, church. */
export function YouSheet({ profile, onClose }: ProfileSheetProps) {
  const p = useT().pension;
  const { lang } = useI18n();
  const { today } = useSession();
  const [draft, setDraft] = useState({
    born: profile.born_on ?? '', since: typed(profile.insured_since), insurance: profile.insurance, premium: written(profile.premium_cents, lang),
    children: profile.children.join(', '), allowance: profile.gets_child_allowance, church: profile.church_tax,
  });
  const set = (values: Partial<typeof draft>) => setDraft({ ...draft, ...values });
  const save = useSaved(onClose);
  const children = readYears(draft.children);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const premium = draft.insurance === 'private' ? orNull(draft.premium) : profile.premium_cents;
    if (premium === undefined || !children) return;
    const { born_on, insured_since, insurance, premium_cents, children: before, gets_child_allowance, church_tax } = profile;
    save.mutate(changesOf<ProfileChange>(
      { born_on, insured_since, insurance, premium_cents, children: before, gets_child_allowance, church_tax },
      { born_on: draft.born || null, insured_since: whole(draft.since), insurance: draft.insurance, premium_cents: premium, children, gets_child_allowance: draft.allowance && children.length > 0, church_tax: draft.church },
    ));
  };
  return (
    <Sheet name={p.you} title={p.youTitle} fields onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <label className="field">
          <span>{p.birthday}</span>
          <input type="date" value={draft.born} max={today} required autoComplete="bday" onChange={(event) => set({ born: event.target.value })} />
        </label>
        <WholeField label={p.insuredSince} value={draft.since} min={1950} max={Number(today.slice(0, 4))} hint={p.insuredSinceHint} onChange={(since) => set({ since })} />
        <Options label={p.insurance} name="insurance" value={draft.insurance} onChange={(insurance) => set({ insurance })}
          options={INSURANCES.map((value) => ({ value, title: p.insurances[value], text: p.insuranceHints[value] }))} />
        {draft.insurance === 'private' && <AmountField label={p.premium} value={draft.premium} onChange={(premium) => set({ premium })} required />}
        <label className="field">
          <span>{p.children}</span>
          <input ref={(input) => input?.setCustomValidity(children ? '' : p.childrenWrong)} value={draft.children} inputMode="text" autoComplete="off" onChange={(event) => set({ children: event.target.value })} />
          <span className="hint">{p.childrenHint}</span>
        </label>
        {!!children?.length && (
          <label className="check">
            <input type="checkbox" checked={draft.allowance} onChange={(event) => set({ allowance: event.target.checked })} />
            <span>{p.allowance}<span className="hint">{p.allowanceHint}</span></span>
          </label>
        )}
        <label className="field">
          <span>{p.church}</span>
          <select value={draft.church} onChange={(event) => set({ church: Number(event.target.value) as PensionProfile['church_tax'] })}>
            {CHURCH_TAXES.map((percent) => <option key={percent} value={percent}>{p.churches[percent]}</option>)}
          </select>
        </label>
        <FormEnd change={save} onCancel={onClose} />
      </form>
    </Sheet>
  );
}

/** Which of one's own accounts are meant for old age, and what is added every month. */
export function SavingsSheet({ profile, onClose }: ProfileSheetProps) {
  const p = useT().pension;
  const { lang } = useI18n();
  const format = useFormat();
  const accounts = useAccounts();
  const [chosen, setChosen] = useState(profile.accounts);
  const [saving, setSaving] = useState(written(profile.saving_cents, lang));
  const save = useSaved(onClose);
  const own = (accounts.data?.accounts ?? []).filter((account) => account.mine && account.kind !== 'loan' && (!account.archived || chosen.includes(account.id)));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const cents = orNull(saving);
    if (cents === undefined) return;
    const sorted = (ids: number[]) => [...ids].sort((a, b) => a - b);
    save.mutate(changesOf({ accounts: sorted(profile.accounts), saving_cents: profile.saving_cents }, { accounts: sorted(chosen), saving_cents: cents ?? 0 }));
  };
  return (
    <Sheet name={p.savings} title={p.savingsTitle} text={p.savingsText} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        {accounts.data && own.length === 0 && <p className="sub m-0">{p.savingsNoAccounts}</p>}
        {own.length > 0 && (
          <fieldset className="plain">
            <legend className="sr-only">{p.savingsAccounts}</legend>
            {own.map(({ id, name, standing }) => (
              <label key={id} className="check">
                <input type="checkbox" checked={chosen.includes(id)} onChange={(event) => setChosen(event.target.checked ? [...chosen, id] : chosen.filter((other) => other !== id))} />
                <span>{name}<span className="hint">{standing ? format.euros(standing.amount_cents) : p.withoutBalance}</span></span>
              </label>
            ))}
          </fieldset>
        )}
        <AmountField label={p.saving} value={saving} onChange={setSaving} hint={p.savingHint} />
        <FormEnd change={save} onCancel={onClose} />
      </form>
    </Sheet>
  );
}

const RATES: (keyof PensionRates)[] = ['prices_bp', 'return_low_bp', 'return_high_bp', 'adjustment_low_bp', 'adjustment_high_bp'];
const HIGHEST_RATE = 15 * PERCENT;

/** The numbers nobody knows, open to change, and the laws behind the rest. */
export function AssumptionsSheet({ pension, onClose }: { pension: Pension; onClose: () => void }) {
  const p = useT().pension;
  const { lang } = useI18n();
  const before = pension.assumptions!;
  const [rates, setRates] = useState(() => Object.fromEntries(RATES.map((rate) => [rate, writeScaled(before[rate], PERCENT, lang)])) as Record<keyof PensionRates, string>);
  const [last, setLast] = useState(String(before.last_age));
  const save = useSaved(onClose);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const after = Object.fromEntries(RATES.map((rate) => [rate, readScaled(rates[rate], PERCENT)]));
    if (Object.values(after).includes(null)) return;
    save.mutate(changesOf<ProfileChange>({ ...Object.fromEntries(RATES.map((rate) => [rate, before[rate]])), last_age: before.last_age }, { ...after, last_age: Number(last) }));
  };
  const reset = () => save.mutate({ ...Object.fromEntries(RATES.map((rate) => [rate, null])), last_age: null });
  return (
    <Sheet name={p.assumptions} title={p.assumptionsTitle} text={p.assumptionsText} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        <p className="hint m-0">{p.ratesHint}</p>
        {RATES.map((rate) => (
          <ScaledField key={rate} label={p.rates[rate]} value={rates[rate]} scale={PERCENT} max={HIGHEST_RATE} wrong={p.percent} required onChange={(text) => setRates({ ...rates, [rate]: text })} />
        ))}
        <WholeField label={p.lastAge} value={last} min={85} max={105} required hint={p.lastAgeHint} onChange={setLast} />
        <FormEnd change={save} onCancel={onClose} />
      </form>
      {before.changed && <div className="aside"><button type="button" className="button wide" disabled={save.isPending} onClick={reset}>{p.defaults}</button></div>}
      <details className="aside">
        <summary>{p.law(String(pension.rules.year))}</summary>
        <ul className="sources">{pension.rules.sources.map(({ cite, url }) => <li key={cite}><a href={url} target="_blank" rel="noreferrer">{cite}</a></li>)}</ul>
      </details>
    </Sheet>
  );
}

/** Applies at once; what is not saved falls back to what it was. */
export function ShareSheet({ profile, onClose }: ProfileSheetProps) {
  const p = useT().pension;
  const { common } = useT();
  const { toast } = useFeedback();
  const change = usePensionChange((shared: boolean) => changeProfile({ is_shared: shared }), () => toast(common.saved));
  const value = (change.isPending ? change.variables : profile.is_shared) ? 'all' : 'only';
  return (
    <Sheet name={p.who} title={p.shareTitle} onClose={onClose}>
      <Options label={p.shareTitle} name="share" quiet value={value} onChange={(next) => change.mutate(next === 'all')}
        options={(['only', 'all'] as const).map((option) => ({ value: option, title: p.shareOptions[option][0], text: p.shareOptions[option][1] }))} />
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </Sheet>
  );
}
