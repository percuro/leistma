import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { AmountField } from '../../components/AmountField';
import { useFeedback } from '../../components/feedback-context';
import { Sheet } from '../../components/Sheet';
import { useFormat } from '../../hooks/useFormat';
import { useMoneyChange } from '../../hooks/useMoney';
import { useI18n, useT } from '../../i18n';
import { apiFetch, errorText } from '../../lib/api';
import { readCents, writeCents } from '../../lib/money';
import { isWorthSaying } from '../../lib/rounding';
import type { MoneyAccount, Outlook, OutlookSettings, Visibility } from '../../lib/types';
import { AccountChecks } from './AccountChecks';
import { freeLines } from './free-lines';

interface SheetProps {
  outlook: Outlook;
  accounts: MoneyAccount[];
  onClose: () => void;
}

function useSettingsChange(onClose: () => void) {
  const t = useT();
  const { toast } = useFeedback();
  return useMoneyChange((values: Partial<OutlookSettings>) => apiFetch<Outlook>('/v1/outlook/settings', { method: 'PATCH', body: JSON.stringify(values) }), () => {
    toast(t.common.saved);
    onClose();
  });
}

/** The reckoning to the cent, and what goes into it. */
export function FreeSheet({ outlook, accounts, onClose }: SheetProps) {
  const t = useT();
  const { today: d } = t;
  const { lang } = useI18n();
  const format = useFormat();
  const { free, settings } = outlook;
  const [chosen, setChosen] = useState(settings.everyday_accounts);
  const [buffer, setBuffer] = useState(settings.buffer_cents ? writeCents(settings.buffer_cents, lang) : '');
  const save = useSettingsChange(onClose);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const cents = buffer.trim() ? readCents(buffer) : 0;
    if (cents === null) return;
    save.mutate({ everyday_accounts: chosen, buffer_cents: Math.abs(cents) });
  };
  const hint = (account: MoneyAccount) => (account.standing ? d.standingOn(format.amount(account.standing.amount_cents), format.dayMonth(account.standing.known_on)) : d.unknownStanding);
  let title = d.noStanding;
  if (free) title = free.free_cents < 0 ? d.missingTitle(format.euros(-free.free_cents)) : d.freeTitle(format.euros(free.free_cents));
  return (
    <Sheet name={d.free(outlook.until_payday)} title={title} text={free ? d.freeText(format.dayMonth(outlook.until)) : d.noStandingText} onClose={onClose}>
      {free && (
        <dl className="facts">
          {freeLines(outlook, d, format).map(({ name, cents }) => <div key={name}><dt>{name}</dt><dd>{format.amount(cents)}</dd></div>)}
          <div className="total"><dt>{d.freeResult}</dt><dd>{format.amount(free.free_cents)}</dd></div>
        </dl>
      )}
      {isWorthSaying(outlook.daily_cents) && <p className="sub">{d.daily}: {format.euros(outlook.daily_cents)}</p>}
      <form className="aside form" onSubmit={submit}>
        <AccountChecks legend={d.everyday} accounts={accounts.filter((account) => !account.archived && account.reads_bookings && account.has_bookings)}
          chosen={chosen} hint={hint} onChange={setChosen} />
        <AmountField label={d.bufferField} value={buffer} onChange={setBuffer} hint={d.bufferHint} />
        {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
        <button type="submit" className="button primary" disabled={save.isPending || chosen.length === 0}>{t.common.save}</button>
      </form>
    </Sheet>
  );
}

/** Nothing to live from: what is owed or cannot be sold tomorrow. */
const NO_RESERVE = ['loan', 'credit_card', 'asset'];
const GOALS = Array.from({ length: 24 }, (_, index) => index + 1);

/** What lies there for bad days, what a month costs, and the goal. */
export function EmergencySheet({ outlook, accounts, onClose }: SheetProps) {
  const t = useT();
  const { today: d } = t;
  const format = useFormat();
  const { emergency, settings } = outlook;
  const { amount_cents: amount, reserved_cents: reserved, need_cents: need } = emergency;
  const [chosen, setChosen] = useState(settings.emergency_accounts);
  const [goal, setGoal] = useState(settings.emergency_months);
  const save = useSettingsChange(onClose);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate({ emergency_accounts: chosen, emergency_months: goal });
  };
  const hint = (account: MoneyAccount) => (account.standing ? d.standingOn(format.amount(account.standing.amount_cents), format.dayMonth(account.standing.known_on)) : d.unknownStanding);
  let title = d.noEmergency;
  if (amount !== null) {
    const months = need ? Math.floor((amount / need) * 10) / 10 : null;
    title = months === null ? d.emergencyAmountTitle(format.euros(amount)) : d.emergencyTitle(format.decimal(months, 1), months === 1);
  }
  return (
    <Sheet name={d.emergency} title={title} text={d.emergencyText} onClose={onClose}>
      {amount !== null && (
        <dl className="facts">
          <div><dt>{d.onThese}</dt><dd>{format.euros(amount + reserved)}</dd></div>
          {reserved > 0 && <div><dt>{d.ofThatReserved}</dt><dd>{format.euros(-reserved)}</dd></div>}
          {need !== null && <div><dt>{d.need}<span className="hint">{d.needHint}</span></dt><dd>{format.euros(need)}</dd></div>}
        </dl>
      )}
      {amount !== null && need === null && <p className="sub">{d.monthsLater}</p>}
      <form className="aside form" onSubmit={submit}>
        <AccountChecks legend={d.whichEmergency} accounts={accounts.filter((account) => chosen.includes(account.id) || (!account.archived && !NO_RESERVE.includes(account.kind)))}
          chosen={chosen} hint={hint} onChange={setChosen} />
        <label className="field">
          <span>{d.goalField}</span>
          <select value={goal} onChange={(event) => setGoal(Number(event.target.value))}>
            {GOALS.map((months) => <option key={months} value={months}>{d.goalOption(months)}</option>)}
          </select>
        </label>
        {save.isError && <p className="error m-0" role="alert">{errorText(save.error)}</p>}
        <button type="submit" className="button primary" disabled={save.isPending}>{t.common.save}</button>
      </form>
    </Sheet>
  );
}

const VISIBILITIES: Visibility[] = ['private', 'balance', 'shared'];

/** For somebody new in a household: what the others get to see, before the first account is there. */
export function SeenSheet({ onClose }: { onClose: () => void }) {
  const { today: d, wealth: w } = useT();
  return (
    <Sheet name={d.seen} title={d.seenShort} text={d.seenText} onClose={onClose}>
      <dl className="facts seen-by">
        {VISIBILITIES.map((visibility) => <div key={visibility}><dt>{w.whoOptions[visibility][0]}</dt><dd>{w.whoOptions[visibility][1]}</dd></div>)}
      </dl>
      <p className="sub">{d.seenSplit}</p>
      <Link className="button" to="/fixed?open=split" viewTransition>{d.seenSplitAction}</Link>
    </Sheet>
  );
}
